<?php

namespace Tests\Feature;

use App\Enums\Role;
use App\Enums\TicketCategory;
use App\Enums\TicketStatus;
use App\Models\JobRun;
use App\Models\OutboxMessage;
use App\Models\Ticket;
use App\Models\User;
use App\Services\JobRunner;
use App\Services\Notifications\NotificationGateway;
use App\Services\Notifications\SendResult;
use App\Services\RetryPolicy;
use App\Services\TicketRouter;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Http;
use Laravel\Sanctum\Sanctum;
use Tests\TestCase;

/**
 * Week 16: automation (SLA monitor, notification outbox, summary), health
 * signals, and the supervisor operations API. Ids OPS-xx are traced in
 * docs/monitoring-runbook.md and the Week 16 report.
 */
class Week16OperationsTest extends TestCase
{
    use RefreshDatabase;

    private function agent(TicketCategory $spec, bool $active = true): User
    {
        return User::factory()->create(['role' => Role::Agent, 'specialization' => $spec, 'is_active' => $active]);
    }

    private function supervisor(): User
    {
        return User::factory()->create(['role' => Role::Supervisor]);
    }

    private function openTicket(?User $requester = null, string $category = 'network'): Ticket
    {
        return app(TicketRouter::class)->open($requester ?? User::factory()->create(), [
            'category' => $category,
            'subject' => 'Printer offline',
            'description' => 'The shared printer in the faculty room is offline.',
        ]);
    }

    /** Gateway double: answers with the given results in order (last one repeats). */
    private function fakeGateway(SendResult ...$results): void
    {
        $this->app->instance(NotificationGateway::class, new class($results) implements NotificationGateway
        {
            public int $calls = 0;

            public function __construct(private array $results) {}

            public function send(OutboxMessage $message): SendResult
            {
                return $this->results[min($this->calls++, count($this->results) - 1)];
            }
        });
        $this->app->instance(RetryPolicy::class, new RetryPolicy(3, 1000, 4000, fn ($a, $b) => 0));
    }

    /** OPS-01: a ticket state change queues its notification in the same transaction. */
    public function test_ops01_creating_and_assigning_a_ticket_queues_minimised_notifications(): void
    {
        $agent = $this->agent(TicketCategory::Network);
        $ticket = $this->openTicket();

        $this->assertSame(['ticket.received', 'ticket.assigned'], OutboxMessage::orderBy('id')->pluck('event')->all());
        $assigned = OutboxMessage::where('event', 'ticket.assigned')->first();
        $this->assertSame($agent->id, $assigned->recipient_id);
        $this->assertStringContainsString($ticket->reference, $assigned->body);
        // Data minimisation: the description never leaves the system in a notification.
        $this->assertStringNotContainsString('printer', strtolower($assigned->body));
    }

    /** OPS-02: one transient failure is retried with backoff and then delivered (recovered). */
    public function test_ops02_transient_failure_is_retried_then_sent(): void
    {
        $this->agent(TicketCategory::Network);
        $this->fakeGateway(new SendResult('transient', 503, 'http_503'), new SendResult('transient', 503, 'http_503'), new SendResult(null, 200));
        $this->openTicket();
        $jobs = app(JobRunner::class);

        $first = $jobs->run('dispatch-notifications', 'test');
        $this->assertSame(2, $first->stats['retried']);
        $this->assertSame(OutboxMessage::RETRYING, OutboxMessage::first()->status);

        $this->travel(5)->seconds();
        $second = $jobs->run('dispatch-notifications', 'test');
        $this->assertSame(2, $second->stats['sent']);
        $this->assertSame(2, OutboxMessage::where('status', OutboxMessage::SENT)->where('attempts', 2)->count());
    }

    /** OPS-03: a permanent rejection is not retried; it goes to dead letter for a human. */
    public function test_ops03_permanent_failure_is_dead_lettered_without_retry(): void
    {
        $this->agent(TicketCategory::Network);
        $this->fakeGateway(new SendResult('permanent', 422, 'http_422'));
        $this->openTicket();

        $run = app(JobRunner::class)->run('dispatch-notifications', 'test');

        $this->assertSame(2, $run->stats['dead_lettered']);
        $m = OutboxMessage::first();
        $this->assertSame([OutboxMessage::DEAD_LETTER, 1, 'permanent_rejection'], [$m->status, $m->attempts, $m->dead_letter_reason]);
    }

    /** OPS-04: transient failures stop after max_attempts (bounded retries). */
    public function test_ops04_retries_are_bounded(): void
    {
        $this->fakeGateway(new SendResult('transient', null, 'connection_failed'));
        $this->openTicket();
        $jobs = app(JobRunner::class);

        for ($i = 0; $i < 6; $i++) {
            $jobs->run('dispatch-notifications', 'test');
            $this->travel(10)->seconds();
        }

        $m = OutboxMessage::first();
        $this->assertSame(OutboxMessage::DEAD_LETTER, $m->status);
        $this->assertSame(3, $m->attempts);
        $this->assertSame('retries_exhausted', $m->dead_letter_reason);
    }

    /** OPS-05: a message stuck in "sending" past its lease is recovered and resent. */
    public function test_ops05_interrupted_send_is_recovered_after_lease(): void
    {
        $this->agent(TicketCategory::Network);
        $this->fakeGateway(new SendResult(null, 200));
        $this->openTicket();
        OutboxMessage::query()->update(['status' => OutboxMessage::SENDING, 'next_attempt_at' => now()->addMinutes(2)]);

        $this->assertSame(0, app(JobRunner::class)->run('dispatch-notifications', 'test')->stats['processed']);
        $this->travel(3)->minutes();
        $run = app(JobRunner::class)->run('dispatch-notifications', 'test');

        $this->assertSame(2, $run->stats['recovered']);
        $this->assertSame(2, OutboxMessage::where('status', OutboxMessage::SENT)->count());
    }

    /** OPS-06: SLA warning at 75%, breach escalates to supervisor; each alert only once. */
    public function test_ops06_sla_warning_then_breach_escalation_is_raised_once(): void
    {
        $this->agent(TicketCategory::Network);
        $sup = $this->supervisor();
        $ticket = $this->openTicket(); // network, normal: 8 h SLA
        $jobs = app(JobRunner::class);

        $this->travel(390)->minutes(); // 6.5 h of 8 h = 81%
        $this->assertSame(1, $jobs->run('sla-scan', 'test')->stats['warnings']);
        $this->assertSame(0, $jobs->run('sla-scan', 'test')->stats['warnings']);

        $this->travel(2)->hours();
        $this->assertSame(1, $jobs->run('sla-scan', 'test')->stats['breaches']);
        $this->assertSame(0, $jobs->run('sla-scan', 'test')->stats['breaches']);

        $this->assertNotNull($ticket->fresh()->sla_breached_at);
        $this->assertTrue(OutboxMessage::where('event', 'sla.breach')->where('recipient_id', $sup->id)->exists());
        $this->assertSame(['sla_warning', 'sla_breached'], $ticket->events()->whereIn('action', ['sla_warning', 'sla_breached'])->pluck('action')->all());
    }

    /** OPS-07: tickets of a deactivated agent are reassigned to an available agent. */
    public function test_ops07_ticket_of_deactivated_agent_is_reassigned(): void
    {
        $first = $this->agent(TicketCategory::Hardware);
        $ticket = $this->openTicket(category: 'hardware');
        $this->assertSame($first->id, $ticket->assigned_agent_id);
        $backup = $this->agent(TicketCategory::Hardware);
        $first->update(['is_active' => false]);

        $stats = app(JobRunner::class)->run('sla-scan', 'test')->stats;

        $this->assertSame(1, $stats['reassigned']);
        $this->assertSame($backup->id, $ticket->fresh()->assigned_agent_id);
        $this->assertTrue(OutboxMessage::where('event', 'ticket.reassigned')->where('recipient_id', $backup->id)->exists());
    }

    /** OPS-08: with no backup agent the ticket returns to the open queue for triage. */
    public function test_ops08_no_backup_agent_sends_ticket_to_triage(): void
    {
        $only = $this->agent(TicketCategory::Account);
        $sup = $this->supervisor();
        $ticket = $this->openTicket(category: 'account');
        $only->update(['is_active' => false]);

        $this->assertSame(1, app(JobRunner::class)->run('sla-scan', 'test')->stats['needs_triage']);
        $fresh = $ticket->fresh();
        $this->assertSame([TicketStatus::Open, null], [$fresh->status, $fresh->assigned_agent_id]);
        $this->assertTrue(OutboxMessage::where('event', 'ticket.needs_triage')->where('recipient_id', $sup->id)->exists());
    }

    /** OPS-09: overlapping runs of the same job are skipped, not run twice. */
    public function test_ops09_overlapping_job_run_is_skipped(): void
    {
        $lock = Cache::lock('helpdesk-job:sla-scan', 600);
        $lock->get();

        $this->assertNull(app(JobRunner::class)->run('sla-scan', 'test'));
        $lock->release();
        $this->assertNotNull(app(JobRunner::class)->run('sla-scan', 'test'));
    }

    /** OPS-10: the daily summary has counts only and notifies supervisors. */
    public function test_ops10_daily_summary_counts_and_notifies_supervisors(): void
    {
        $sup = $this->supervisor();
        $this->openTicket();
        $this->openTicket();

        $run = app(JobRunner::class)->run('daily-summary', 'test');
        Sanctum::actingAs($sup);
        $this->getJson('/api/v1/ops/summary')->assertOk()
            ->assertJsonPath('data.data.totals.all', 2)
            ->assertJsonPath('data.data.totals.open', 2)
            ->assertJsonMissingPath('data.data.tickets');
        $this->assertTrue(OutboxMessage::where('event', 'summary.daily')->where('recipient_id', $sup->id)->exists());
        $this->assertSame('ok', $run->status);
    }

    /** OPS-11: liveness never touches dependencies; readiness reports release and checks. */
    public function test_ops11_liveness_and_readiness_are_separate(): void
    {
        $this->getJson('/api/v1/health/live')->assertOk()->assertExactJson(['status' => 'alive']);
        $this->getJson('/api/v1/health')->assertOk()
            ->assertJsonPath('status', 'ok')
            ->assertJsonPath('checks.database', 'ok')
            ->assertJsonPath('checks.cache', 'ok')
            ->assertJsonPath('checks.scheduler', 'stale')
            ->assertJsonStructure(['release', 'warnings', 'duration_ms']);

        JobRun::create(['job' => 'sla-scan', 'trigger' => 'test', 'status' => 'ok', 'started_at' => now(), 'finished_at' => now()]);
        $this->getJson('/api/v1/health')->assertJsonPath('checks.scheduler', 'ok')->assertJsonPath('warnings', []);
    }

    /** OPS-13: every API response carries Server-Timing; ops endpoints are supervisor-only. */
    public function test_ops13_ops_api_is_supervisor_only_and_timed(): void
    {
        Sanctum::actingAs(User::factory()->create(['role' => Role::Agent]));
        $this->getJson('/api/v1/ops/metrics')->assertForbidden();
        $this->postJson('/api/v1/ops/jobs/sla-scan')->assertForbidden();

        Sanctum::actingAs($this->supervisor());
        $this->getJson('/api/v1/ops/metrics')->assertOk()
            ->assertHeader('Server-Timing')
            ->assertJsonStructure(['http' => ['count', 'p50_ms', 'p95_ms', 'p99_ms', 'server_error_rate', 'routes'], 'tickets', 'notifications', 'alerts']);
        $this->postJson('/api/v1/ops/jobs/unknown')->assertNotFound();
        $this->postJson('/api/v1/ops/jobs/sla-scan')->assertOk()->assertJsonPath('data.status', 'ok');
        $this->getJson('/api/v1/ops/jobs')->assertOk()->assertJsonPath('data.0.job', 'sla-scan');
    }

    /** OPS-14: a supervisor can retry or dismiss a dead letter; other states give 409. */
    public function test_ops14_supervisor_handles_dead_letters_manually(): void
    {
        $this->agent(TicketCategory::Network);
        $this->fakeGateway(new SendResult('permanent', 422, 'http_422'));
        $this->openTicket();
        app(JobRunner::class)->run('dispatch-notifications', 'test');
        [$a, $b] = OutboxMessage::orderBy('id')->get()->all();

        Sanctum::actingAs($this->supervisor());
        $this->getJson('/api/v1/ops/notifications?status=dead_letter')->assertOk()->assertJsonCount(2, 'data');
        $this->getJson('/api/v1/ops/notifications?status=bogus')->assertUnprocessable();

        $this->postJson("/api/v1/ops/notifications/{$a->id}/retry")->assertOk()
            ->assertJsonPath('data.status', 'pending')->assertJsonPath('data.attempts', 0);
        $this->postJson("/api/v1/ops/notifications/{$a->id}/retry")->assertStatus(409);

        $this->postJson("/api/v1/ops/notifications/{$b->id}/dismiss", ['note' => 'x'])->assertUnprocessable();
        $this->postJson("/api/v1/ops/notifications/{$b->id}/dismiss", ['note' => 'Requester left the university'])
            ->assertOk()->assertJsonPath('data.status', 'dismissed');
    }

    /** PERF-05: a backlog of overdue tickets is alerted in bounded portions, nothing is lost. */
    public function test_perf05_alerts_are_capped_per_run_and_completed_later(): void
    {
        config(['helpdesk.sla.max_alerts_per_run' => 3]);
        $this->agent(TicketCategory::Network);
        for ($i = 0; $i < 5; $i++) {
            $this->openTicket();
        }
        $this->travel(9)->hours(); // all five are breached
        $jobs = app(JobRunner::class);

        $first = $jobs->run('sla-scan', 'test')->stats;
        $this->assertSame([3, 2], [$first['breaches'], $first['deferred']]);
        $second = $jobs->run('sla-scan', 'test')->stats;
        $this->assertSame([2, 0], [$second['breaches'], $second['deferred']]);
        $this->assertSame(5, Ticket::whereNotNull('sla_breached_at')->count());
    }

    /** PERF-03: one dispatcher run drains every due message, not just one batch of 25. */
    public function test_perf03_dispatcher_drains_backlog_in_one_run(): void
    {
        $this->fakeGateway(new SendResult(null, 200));
        $user = User::factory()->create();
        for ($i = 0; $i < 60; $i++) {
            app(\App\Services\NotificationOutbox::class)->enqueue('ticket.received', $user, null, "backlog-{$i}");
        }

        $stats = app(JobRunner::class)->run('dispatch-notifications', 'test')->stats;

        $this->assertSame(60, $stats['sent']);
        $this->assertGreaterThanOrEqual(3, $stats['batches']);
        $this->assertSame(0, OutboxMessage::whereIn('status', OutboxMessage::DUE)->count());
    }

    /** PERF-02: SQLite connections wait for a lock (busy timeout) and use WAL instead of failing at once. */
    public function test_perf02_sqlite_is_configured_to_wait_for_locks(): void
    {
        $this->assertSame(5000, config('database.connections.sqlite.busy_timeout'));
        $this->assertSame('wal', config('database.connections.sqlite.journal_mode'));
        $this->assertSame('IMMEDIATE', config('database.connections.sqlite.transaction_mode'));
    }

    /** OPS-15: the HTTP driver classifies relay answers (5xx/timeout transient, 4xx permanent). */
    public function test_ops15_http_gateway_classifies_relay_responses(): void
    {
        config(['helpdesk.notifications.gateway_url' => 'https://relay.example.test/send']);
        $m = new OutboxMessage(['idempotency_key' => 'k', 'subject' => 's', 'body' => 'b']);
        $gateway = new \App\Services\Notifications\HttpNotificationGateway;

        Http::fake(['*' => Http::sequence()->push([], 503)->push([], 422)->push([], 202)]);
        $this->assertSame('transient', $gateway->send($m)->failure);
        $this->assertSame('permanent', $gateway->send($m)->failure);
        $this->assertTrue($gateway->send($m)->ok());
        Http::assertSent(fn ($r) => $r->hasHeader('Idempotency-Key', 'k'));
    }
}
