<?php

namespace App\Console\Commands;

use App\Enums\Role;
use App\Models\OutboxMessage;
use App\Models\Ticket;
use App\Models\User;
use App\Services\JobRunner;
use App\Services\TicketRouter;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;

/**
 * Week 18: puts the lab database into the known starting state of the final
 * demonstration (docs/demo-script.md) in one command, so the demo can be
 * repeated, or restarted after a mistake, in seconds. Fictional data only.
 * Refuses to run in production.
 *
 *   php artisan helpdesk:demo-reset
 *
 * State after the reset:
 *   - the 6 seeded accounts and 30 historic tickets (lists have more than one page)
 *   - HD-…-000001 "Wi-Fi drops in Library 2F" past its SLA and escalated
 *   - "Printer jam in Registrar" resolved, waiting for the employee's confirmation
 *   - one notification dead-lettered (mailbox rejected) for the supervisor to handle
 *   - every other notification delivered, automation jobs recorded (scheduler "ok")
 */
class DemoReset extends Command
{
    protected $signature = 'helpdesk:demo-reset';

    protected $description = 'Reset the lab database to the final demonstration starting state (lab only)';

    public function handle(TicketRouter $router, JobRunner $jobs): int
    {
        if (app()->environment('production')) {
            $this->error('Refusing to reset data in production.');

            return self::FAILURE;
        }

        Artisan::call('migrate:fresh', ['--seed' => true, '--force' => true]);
        Artisan::call('helpdesk:seed-workload', ['--requesters' => 2, '--tickets' => 30]);

        // Escalated ticket: the seeded Wi-Fi ticket (high priority, 4 h SLA) started 5 h ago.
        DB::table('tickets')->where('id', 1)->update([
            'created_at' => now()->subHours(5),
            'sla_due_at' => now()->subHour(),
        ]);

        // A ticket waiting for the requester's confirmation.
        $employee = User::where('email', 'employee@example.test')->firstOrFail();
        $printer = $router->open($employee, [
            'category' => 'hardware',
            'subject' => 'Printer jam in Registrar',
            'description' => 'The Registrar office printer jams on every second page since this morning.',
        ]);
        $agent = $printer->agent()->firstOrFail();
        $router->transition($printer, \App\Enums\TicketStatus::InProgress, $agent);
        $router->transition($printer->refresh(), \App\Enums\TicketStatus::Resolved, $agent, 'Removed a torn label from the paper path.');

        $jobs->run('sla-scan', 'demo-reset');
        $jobs->run('dispatch-notifications', 'demo-reset');

        // One delivery the relay rejected permanently (manual handling in the demo).
        $supervisor = User::where('role', Role::Supervisor)->firstOrFail();
        $wifi = Ticket::findOrFail(1);
        OutboxMessage::create([
            'idempotency_key' => "{$wifi->reference}:sla.breach:{$supervisor->id}:demo",
            'ticket_id' => $wifi->id,
            'event' => 'sla.breach',
            'recipient_id' => $supervisor->id,
            'subject' => "[Help Desk] {$wifi->reference}: sla.breach",
            'body' => "Ticket {$wifi->reference} has breached its SLA and was escalated to the supervisor.",
            'status' => OutboxMessage::DEAD_LETTER,
            'attempts' => 1,
            'last_error_code' => 'http_422',
            'dead_letter_reason' => 'permanent_rejection',
        ]);

        $this->table(['Item', 'Value'], [
            ['Tickets', Ticket::count()],
            ['Escalated (open)', Ticket::open()->whereNotNull('sla_breached_at')->count()],
            ['Waiting for confirmation', $printer->reference.' (employee@example.test)'],
            ['Dead letters', OutboxMessage::where('status', OutboxMessage::DEAD_LETTER)->count()],
            ['Release', config('helpdesk.release')],
        ]);
        $this->info('Demo data ready. Accounts use the lab password from the README.');

        return self::SUCCESS;
    }
}
