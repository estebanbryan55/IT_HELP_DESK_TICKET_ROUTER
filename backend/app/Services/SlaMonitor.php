<?php

namespace App\Services;

use App\Enums\Role;
use App\Enums\TicketStatus;
use App\Models\Ticket;
use App\Models\User;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/**
 * Week 16 scheduled job (every 5 minutes): SLA-style aging alerts,
 * escalation of breached tickets, and reassignment away from agents who were
 * deactivated. Each alert is raised once per ticket (sla_warned_at /
 * sla_breached_at), so reruns are safe.
 */
class SlaMonitor
{
    public function __construct(
        private readonly TicketRouter $router,
        private readonly NotificationOutbox $outbox,
    ) {}

    /** @return array{scanned: int, warnings: int, breaches: int, reassigned: int, needs_triage: int, deferred: int} */
    public function scan(): array
    {
        $stats = ['scanned' => 0, 'warnings' => 0, 'breaches' => 0, 'reassigned' => 0, 'needs_triage' => 0, 'deferred' => 0];
        $ratioLimit = (float) config('helpdesk.sla.warning_ratio');
        $supervisors = User::where('role', Role::Supervisor)->where('is_active', true)->orderBy('id')->get();

        $pauseUs = (int) config('helpdesk.sla.yield_ms') * 1000;
        $this->alertBudget = (int) config('helpdesk.sla.max_alerts_per_run');

        // Week 16 PERF-04: one short transaction per chunk, then a short pause, so request
        // writers (token last_used_at, rate-limit counters, new tickets) get the database
        // lock between chunks instead of queueing behind a long scan.
        // PERF-05: chunks of 25 and at most max_alerts_per_run new alerts per run, so a
        // backlog of overdue tickets (first run after a deploy) cannot become one long write
        // burst; the rest are raised by the next runs, 5 minutes apart.
        Ticket::open()->with('agent')->orderBy('id')->chunkById(25, function ($tickets) use (&$stats, $ratioLimit, $supervisors, $pauseUs) {
            DB::transaction(function () use ($tickets, &$stats, $ratioLimit, $supervisors) {
                foreach ($tickets as $ticket) {
                    $stats['scanned']++;
                    $this->reassignIfAgentUnavailable($ticket, $stats, $supervisors);
                    $this->checkAge($ticket, $stats, $ratioLimit, $supervisors);
                }
            });
            if ($pauseUs > 0) {
                usleep($pauseUs);
            }
        });

        if ($stats['deferred'] > 0) {
            Log::warning('sla.alert_cap_reached', ['raised' => $stats['warnings'] + $stats['breaches'], 'deferred' => $stats['deferred']]);
        }

        return $stats;
    }

    private int $alertBudget = PHP_INT_MAX;

    /** True while this run may still raise a new alert; otherwise counts the ticket as deferred. */
    private function mayAlert(array &$stats): bool
    {
        if ($this->alertBudget > 0) {
            $this->alertBudget--;

            return true;
        }
        $stats['deferred']++;

        return false;
    }

    private function reassignIfAgentUnavailable(Ticket $ticket, array &$stats, $supervisors): void
    {
        $agent = $ticket->agent;
        if ($agent === null || $agent->is_active) {
            return;
        }

        $next = $this->router->pickAgent($ticket->category, $agent->id);
        if ($next !== null) {
            $this->router->assign($ticket, $next, null, "auto-reassigned: agent #{$agent->id} unavailable", 'ticket.reassigned');
            $stats['reassigned']++;

            return;
        }

        // No other agent: back to the open queue for a supervisor to triage.
        $ticket->forceFill(['assigned_agent_id' => null, 'status' => TicketStatus::Open])->save();
        $ticket->events()->create(['action' => 'needs_triage', 'note' => "agent #{$agent->id} unavailable and no backup agent"]);
        foreach ($supervisors as $s) {
            $this->outbox->enqueue('ticket.needs_triage', $s, $ticket, (string) now()->timestamp);
        }
        $stats['needs_triage']++;
    }

    private function checkAge(Ticket $ticket, array &$stats, float $ratioLimit, $supervisors): void
    {
        if ($ticket->sla_due_at === null || $ticket->sla_breached_at !== null) {
            return;
        }
        $window = max(1, $ticket->sla_due_at->getTimestamp() - $ticket->created_at->getTimestamp());
        $ratio = (now()->getTimestamp() - $ticket->created_at->getTimestamp()) / $window;
        $owner = $ticket->assigned_agent_id ? User::find($ticket->assigned_agent_id) : null;

        // Only a ticket that would get a NEW alert uses the per-run budget.
        $needsAlert = $ratio >= 1.0 || ($ratio >= $ratioLimit && $ticket->sla_warned_at === null);
        if ($needsAlert && ! $this->mayAlert($stats)) {
            return;
        }

        if ($ratio >= 1.0) {
            $ticket->forceFill(['sla_breached_at' => now(), 'sla_warned_at' => $ticket->sla_warned_at ?? now()])->save();
            $ticket->events()->create(['action' => 'sla_breached', 'note' => 'escalated to supervisor']);
            foreach (collect([$owner, ...$supervisors])->filter()->unique('id') as $r) {
                $this->outbox->enqueue('sla.breach', $r, $ticket);
            }
            Log::warning('sla.breached', ['ticket' => $ticket->reference, 'ratio' => round($ratio, 2)]);
            $stats['breaches']++;
        } elseif ($ratio >= $ratioLimit && $ticket->sla_warned_at === null) {
            $percent = (int) round($ratio * 100).'%';
            $ticket->forceFill(['sla_warned_at' => now()])->save();
            $ticket->events()->create(['action' => 'sla_warning', 'note' => "{$percent} of SLA used"]);
            foreach ($owner ? [$owner] : $supervisors as $r) {
                $this->outbox->enqueue('sla.warning', $r, $ticket, vars: ['ratio' => $percent]);
            }
            Log::info('sla.warning', ['ticket' => $ticket->reference, 'ratio' => round($ratio, 2)]);
            $stats['warnings']++;
        }
    }
}
