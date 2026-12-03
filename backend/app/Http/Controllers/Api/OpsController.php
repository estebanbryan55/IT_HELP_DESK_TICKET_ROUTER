<?php

namespace App\Http\Controllers\Api;

use App\Enums\Role;
use App\Http\Controllers\Controller;
use App\Models\JobRun;
use App\Models\OutboxMessage;
use App\Models\SupportSummary;
use App\Models\Ticket;
use App\Services\JobRunner;
use App\Services\NotificationOutbox;
use App\Support\RequestMetrics;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\Rule;

/**
 * Week 16: supervisor-only operations API used by the Flutter "Operations"
 * screen: metrics, automation job runs, the dead-letter queue, and summaries.
 */
class OpsController extends Controller
{
    public function __construct(private NotificationOutbox $outbox, private JobRunner $jobs) {}

    public function metrics(Request $request): JsonResponse
    {
        $this->supervisorOnly($request);
        $window = (int) config('helpdesk.monitoring.window_minutes');
        $http = RequestMetrics::summary($window);
        $p95Limit = (int) config('helpdesk.monitoring.p95_alert_ms');

        $alerts = [];
        if (($http['p95_ms'] ?? 0) > $p95Limit) {
            $alerts[] = "p95 latency {$http['p95_ms']} ms is above {$p95Limit} ms";
        }
        if ($http['server_error_rate'] > (float) config('helpdesk.monitoring.error_rate_alert')) {
            $alerts[] = 'server error rate '.round($http['server_error_rate'] * 100, 2).'% is above the threshold';
        }
        $dead = OutboxMessage::where('status', OutboxMessage::DEAD_LETTER)->count();
        if ($dead > 0) {
            $alerts[] = "{$dead} notification(s) in dead letter need manual review";
        }

        return response()->json([
            'generated_at' => now()->toIso8601String(),
            'http' => $http,
            'tickets' => [
                'open' => Ticket::open()->count(),
                'breached_open' => Ticket::open()->whereNotNull('sla_breached_at')->count(),
                'unassigned_open' => Ticket::open()->whereNull('assigned_agent_id')->count(),
            ],
            'notifications' => (object) OutboxMessage::query()->select('status', DB::raw('count(*) as n'))
                ->groupBy('status')->pluck('n', 'status')->map(fn ($n) => (int) $n)->all(),
            'alerts' => $alerts,
        ]);
    }

    public function jobs(Request $request): JsonResponse
    {
        $this->supervisorOnly($request);

        return response()->json(['data' => JobRun::orderByDesc('id')->limit(20)->get()
            ->map(fn (JobRun $r) => [
                'id' => $r->id, 'job' => $r->job, 'trigger' => $r->trigger, 'status' => $r->status,
                'stats' => $r->stats, 'duration_ms' => $r->duration_ms,
                'finished_at' => $r->finished_at?->toIso8601String(),
            ])]);
    }

    public function runJob(Request $request, string $job): JsonResponse
    {
        $this->supervisorOnly($request);
        abort_unless(in_array($job, JobRunner::JOBS, true), 404);

        $run = $this->jobs->run($job, 'manual');
        if ($run === null) {
            return response()->json(['message' => 'This job is already running. Try again in a moment.'], 409);
        }

        return response()->json(['data' => [
            'id' => $run->id, 'job' => $run->job, 'status' => $run->status, 'stats' => $run->stats, 'duration_ms' => $run->duration_ms,
        ]], $run->status === 'ok' ? 200 : 500);
    }

    public function notifications(Request $request): JsonResponse
    {
        $this->supervisorOnly($request);
        $filters = $request->validate(['status' => ['nullable', Rule::in([
            OutboxMessage::PENDING, OutboxMessage::RETRYING, OutboxMessage::SENDING, OutboxMessage::SENT,
            OutboxMessage::DEAD_LETTER, OutboxMessage::DISMISSED,
        ])]]);

        $rows = OutboxMessage::with(['ticket:id,reference', 'recipient:id,name'])
            ->when($filters['status'] ?? null, fn ($q, $s) => $q->where('status', $s))
            ->orderByDesc('id')->limit(50)->get();

        return response()->json(['data' => $rows->map(fn (OutboxMessage $m) => $this->notificationJson($m))]);
    }

    public function retryNotification(Request $request, OutboxMessage $message): JsonResponse
    {
        $this->supervisorOnly($request);
        if ($message->status !== OutboxMessage::DEAD_LETTER) {
            return response()->json(['message' => 'Only dead-lettered notifications can be retried.'], 409);
        }

        return response()->json(['data' => $this->notificationJson($this->outbox->manualRetry($message, $request->user()))]);
    }

    public function dismissNotification(Request $request, OutboxMessage $message): JsonResponse
    {
        $this->supervisorOnly($request);
        $data = $request->validate(['note' => ['required', 'string', 'min:5', 'max:200']]);
        if ($message->status !== OutboxMessage::DEAD_LETTER) {
            return response()->json(['message' => 'Only dead-lettered notifications can be dismissed.'], 409);
        }

        return response()->json(['data' => $this->notificationJson($this->outbox->dismiss($message, $request->user(), $data['note']))]);
    }

    public function latestSummary(Request $request): JsonResponse
    {
        $this->supervisorOnly($request);
        $summary = SupportSummary::latest('id')->first();
        if (! $summary) {
            return response()->json(['message' => 'No summary has been generated yet.'], 404);
        }

        return response()->json(['data' => [
            'id' => $summary->id, 'date' => $summary->date->toDateString(), 'trigger' => $summary->trigger,
            'data' => $summary->data, 'created_at' => $summary->created_at->toIso8601String(),
        ]]);
    }

    private function notificationJson(OutboxMessage $m): array
    {
        $m->loadMissing(['ticket:id,reference', 'recipient:id,name']);

        return [
            'id' => $m->id,
            'event' => $m->event,
            'ticket' => $m->ticket?->reference,
            'recipient' => $m->recipient?->name,
            'status' => $m->status,
            'attempts' => $m->attempts,
            'last_error_code' => $m->last_error_code,
            'dead_letter_reason' => $m->dead_letter_reason,
            'resolution_note' => $m->resolution_note,
            'next_attempt_at' => $m->next_attempt_at?->toIso8601String(),
            'created_at' => $m->created_at?->toIso8601String(),
        ];
    }

    private function supervisorOnly(Request $request): void
    {
        abort_unless($request->user()->isRole(Role::Supervisor), 403);
    }
}
