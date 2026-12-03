<?php

namespace Tests\Feature;

use App\Enums\TicketStatus;
use App\Models\OutboxMessage;
use App\Models\Ticket;
use Illuminate\Foundation\Testing\DatabaseMigrations;
use Tests\TestCase;

/**
 * Week 18: the demo starting state is reproducible and the reset is lab-only.
 */
class Week18DemoResetTest extends TestCase
{
    // The command runs migrate:fresh itself, which cannot run inside RefreshDatabase's transaction.
    use DatabaseMigrations;

    public function test_demo_reset_builds_the_documented_starting_state(): void
    {
        $this->artisan('helpdesk:demo-reset')->assertSuccessful();

        $this->assertGreaterThan(20, Ticket::count(), 'lists must need more than one page');
        $this->assertNotNull(Ticket::find(1)->sla_breached_at, 'Wi-Fi ticket escalated');
        $this->assertSame(TicketStatus::Resolved, Ticket::where('subject', 'Printer jam in Registrar')->first()->status);
        $this->assertSame(1, OutboxMessage::where('status', OutboxMessage::DEAD_LETTER)->count());
        $this->assertSame(0, OutboxMessage::whereIn('status', OutboxMessage::DUE)->count(), 'everything else delivered');
    }

    public function test_demo_reset_is_repeatable(): void
    {
        $this->artisan('helpdesk:demo-reset')->assertSuccessful();
        $first = Ticket::count();
        $this->artisan('helpdesk:demo-reset')->assertSuccessful();

        $this->assertSame($first, Ticket::count());
    }

    public function test_demo_reset_refuses_production(): void
    {
        $this->app['env'] = 'production';

        $this->artisan('helpdesk:demo-reset')->assertFailed();
        $this->assertSame(0, Ticket::count(), 'nothing was reset or seeded');

        $this->app['env'] = 'testing'; // so the trait's teardown does not ask for production confirmation
    }
}
