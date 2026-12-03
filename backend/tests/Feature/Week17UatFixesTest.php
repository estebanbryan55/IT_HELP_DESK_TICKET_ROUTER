<?php

namespace Tests\Feature;

use App\Enums\Role;
use App\Enums\TicketStatus;
use App\Models\Ticket;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Laravel\Sanctum\Sanctum;
use Tests\TestCase;

/**
 * Week 17: regression tests for the approved UAT fixes (docs/uat-findings.md).
 */
class Week17UatFixesTest extends TestCase
{
    use RefreshDatabase;

    /** UAT-F01: the list reports paging metadata so the client can load older tickets. */
    public function test_uat_f01_list_returns_paging_metadata(): void
    {
        Ticket::factory()->count(25)->create();
        Sanctum::actingAs(User::factory()->create(['role' => Role::Supervisor]));

        $this->getJson('/api/v1/tickets')->assertOk()
            ->assertJsonCount(20, 'data')
            ->assertJsonPath('meta.total', 25)
            ->assertJsonPath('meta.last_page', 2);
        $this->getJson('/api/v1/tickets?page=2')->assertOk()->assertJsonCount(5, 'data');
    }

    /** UAT-F02: search by reference prefix or subject text. */
    public function test_uat_f02_supervisor_finds_ticket_by_reference_or_subject(): void
    {
        Ticket::factory()->count(30)->create();
        $old = Ticket::factory()->create(['reference' => 'HD-2026-000003', 'subject' => 'Printer jam in Registrar']);
        Sanctum::actingAs(User::factory()->create(['role' => Role::Supervisor]));

        $this->getJson('/api/v1/tickets?q=hd-2026-000003')->assertOk()
            ->assertJsonCount(1, 'data')->assertJsonPath('data.0.id', $old->id);
        $this->getJson('/api/v1/tickets?q=registrar')->assertOk()
            ->assertJsonPath('data.0.id', $old->id);
    }

    /** UAT-F02: search stays inside the caller's scope (no access widening). */
    public function test_uat_f02_requester_search_never_returns_other_peoples_tickets(): void
    {
        Ticket::factory()->create(['subject' => 'Printer jam in Registrar']);
        $me = User::factory()->create();
        Ticket::factory()->create(['requester_id' => $me->id, 'subject' => 'Printer offline']);
        Sanctum::actingAs($me);

        $this->getJson('/api/v1/tickets?q=printer')->assertOk()
            ->assertJsonCount(1, 'data')->assertJsonPath('data.0.subject', 'Printer offline');
    }

    /** UAT-F02: wildcard characters are matched literally; too-long input is rejected. */
    public function test_uat_f02_search_escapes_wildcards_and_validates_length(): void
    {
        Ticket::factory()->create(['subject' => 'Normal ticket']);
        Sanctum::actingAs(User::factory()->create(['role' => Role::Supervisor]));

        $this->getJson('/api/v1/tickets?q=%25')->assertOk()->assertJsonCount(0, 'data');
        $this->getJson('/api/v1/tickets?q=_')->assertOk()->assertJsonCount(0, 'data');
        $this->getJson('/api/v1/tickets?q='.str_repeat('a', 61))->assertUnprocessable()->assertJsonValidationErrors('q');
    }

    /** UAT-F03 / CR-05: escalation is exposed as a flag; internal SLA notes are hidden from requesters. */
    public function test_uat_f03_escalated_flag_and_internal_notes(): void
    {
        $requester = User::factory()->create();
        $ticket = Ticket::factory()->create(['requester_id' => $requester->id, 'status' => TicketStatus::Assigned, 'sla_breached_at' => now()]);
        $ticket->events()->create(['action' => 'sla_breached', 'note' => 'escalated to supervisor']);

        Sanctum::actingAs($requester);
        $this->getJson("/api/v1/tickets/{$ticket->id}")->assertOk()
            ->assertJsonPath('data.escalated', true)
            ->assertJsonPath('data.events.0.note', null);

        Sanctum::actingAs(User::factory()->create(['role' => Role::Supervisor]));
        $this->getJson("/api/v1/tickets/{$ticket->id}")->assertJsonPath('data.events.0.note', 'escalated to supervisor');
    }
}
