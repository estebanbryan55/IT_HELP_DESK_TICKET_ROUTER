<?php

namespace App\Console\Commands;

use App\Enums\Role;
use App\Enums\TicketCategory;
use App\Enums\TicketPriority;
use App\Enums\TicketStatus;
use App\Models\User;
use Database\Seeders\DatabaseSeeder;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;

/**
 * Week 16: fictional data volume for the workload models (Topic 1).
 * Creates load-test requesters on the reserved example.test domain and a
 * history of tickets so list queries run against a realistic table size.
 * Refuses to run in production.
 *
 *   php artisan helpdesk:seed-workload --requesters=20 --tickets=6000
 */
class SeedWorkloadData extends Command
{
    protected $signature = 'helpdesk:seed-workload {--requesters=20} {--tickets=6000}';

    protected $description = 'Create fictional load-test users and ticket history (lab only)';

    public function handle(): int
    {
        if (app()->environment('production')) {
            $this->error('Refusing to seed workload data in production.');

            return self::FAILURE;
        }

        $hash = Hash::make(DatabaseSeeder::DEMO_PASSWORD);
        $requesterIds = [];
        for ($i = 1; $i <= (int) $this->option('requesters'); $i++) {
            $email = sprintf('load.r%02d@example.test', $i);
            $user = User::firstOrNew(['email' => $email]);
            $user->forceFill([
                'name' => sprintf('Load Requester %02d', $i),
                'password' => $hash,
                'role' => Role::Requester,
                'email_verified_at' => now(),
            ])->saveQuietly();
            $requesterIds[] = $user->id;
        }

        $agents = User::where('role', Role::Agent)->get(['id', 'specialization']);
        $categories = TicketCategory::cases();
        $priorities = [TicketPriority::Low, TicketPriority::Normal, TicketPriority::Normal, TicketPriority::High, TicketPriority::Urgent];
        // Mostly finished history, a working set of open tickets (roughly a term of activity).
        $statuses = [TicketStatus::Closed, TicketStatus::Closed, TicketStatus::Closed, TicketStatus::Closed, TicketStatus::Resolved,
            TicketStatus::InProgress, TicketStatus::Assigned];
        $nextId = (int) DB::table('tickets')->max('id') + 1;
        $total = (int) $this->option('tickets');
        $year = now()->format('Y');

        $bar = $this->output->createProgressBar($total);
        foreach (array_chunk(range(0, $total - 1), 500) as $chunk) {
            $rows = [];
            foreach ($chunk as $n) {
                $category = $categories[$n % count($categories)];
                $priority = $priorities[$n % count($priorities)];
                $status = $statuses[$n % count($statuses)];
                $agent = $agents->firstWhere('specialization', $category) ?? $agents->first();
                $created = now()->subMinutes(($total - $n) * 20);
                $done = in_array($status, [TicketStatus::Resolved, TicketStatus::Closed], true);
                $rows[] = [
                    'id' => $nextId,
                    'reference' => sprintf('HD-%s-%06d', $year, $nextId),
                    'requester_id' => $requesterIds[$n % count($requesterIds)],
                    'assigned_agent_id' => $agent?->id,
                    'category' => $category->value,
                    'priority' => $priority->value,
                    'status' => $status->value,
                    'source' => 'web',
                    'subject' => "Load-test ticket {$nextId}",
                    'description' => 'Fictional ticket generated for the Week 16 workload model.',
                    'sla_due_at' => $created->copy()->addMinutes((int) round($category->slaHours() * 60 * $priority->slaMultiplier())),
                    'resolved_at' => $done ? $created->copy()->addHours(3) : null,
                    'closed_at' => $status === TicketStatus::Closed ? $created->copy()->addHours(5) : null,
                    'created_at' => $created,
                    'updated_at' => $created,
                ];
                $nextId++;
            }
            DB::table('tickets')->insert($rows);
            $bar->advance(count($chunk));
        }
        $bar->finish();
        $this->newLine();
        $this->info(sprintf('Requesters: %d, tickets now: %d', count($requesterIds), DB::table('tickets')->count()));

        return self::SUCCESS;
    }
}
