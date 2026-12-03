<?php

namespace App\Services;

use App\Enums\Role;
use App\Enums\TicketStatus;
use App\Models\OutboxMessage;
use App\Models\SupportSummary;
use App\Models\Ticket;
use App\Models\User;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/** Week 16: daily support summary for supervisors (aggregate counts only). */
class SupportSummaryService
{
    public function __construct(private readonly NotificationOutbox $outbox) {}

    public function generate(string $trigger): SupportSummary
    {
        $tz = (string) config('helpdesk.timezone');
        $start = now($tz)->startOfDay()->utc();
        $date = now($tz)->toDateString();

        // Aggregates in SQL so the cost does not grow with ticket text or row size.
        $byStatus = Ticket::query()->select('status', DB::raw('count(*) as n'))->groupBy('status')->pluck('n', 'status');
        $open = Ticket::open();
        $data = [
            'totals' => [
                'all' => (int) $byStatus->sum(),
                'open' => (clone $open)->count(),
                'submitted_today' => Ticket::where('created_at', '>=', $start)->count(),
                'closed_today' => Ticket::where('closed_at', '>=', $start)->count(),
                'breached_open' => (clone $open)->whereNotNull('sla_breached_at')->count(),
                'unassigned_open' => (clone $open)->whereNull('assigned_agent_id')->count(),
            ],
            'by_status' => $byStatus->map(fn ($n) => (int) $n)->all(),
            'open_by_category' => (clone $open)->select('category', DB::raw('count(*) as n'))->groupBy('category')->pluck('n', 'category')->map(fn ($n) => (int) $n)->all(),
            'open_by_agent' => (clone $open)->whereNotNull('assigned_agent_id')->select('assigned_agent_id', DB::raw('count(*) as n'))->groupBy('assigned_agent_id')->pluck('n', 'assigned_agent_id')->map(fn ($n) => (int) $n)->all(),
            'avg_resolution_minutes' => $this->avgResolutionMinutes(),
            'notifications' => OutboxMessage::query()->select('status', DB::raw('count(*) as n'))->groupBy('status')->pluck('n', 'status')->map(fn ($n) => (int) $n)->all(),
        ];

        return DB::transaction(function () use ($trigger, $date, $data) {
            $summary = SupportSummary::create(['date' => $date, 'trigger' => $trigger, 'data' => $data]);
            foreach (User::where('role', Role::Supervisor)->where('is_active', true)->get() as $s) {
                $this->outbox->enqueue('summary.daily', $s, null, "summary-{$summary->id}", ['date' => $date]);
            }
            Log::info('summary.generated', ['summary_id' => $summary->id, 'date' => $date, 'trigger' => $trigger, 'open' => $data['totals']['open']]);

            return $summary;
        });
    }

    private function avgResolutionMinutes(): ?int
    {
        $rows = Ticket::whereNotNull('resolved_at')->whereIn('status', [TicketStatus::Resolved, TicketStatus::Closed])
            ->latest('id')->limit(500)->get(['created_at', 'resolved_at']);

        return $rows->isEmpty() ? null
            : (int) round($rows->avg(fn ($t) => ($t->resolved_at->getTimestamp() - $t->created_at->getTimestamp()) / 60));
    }
}
