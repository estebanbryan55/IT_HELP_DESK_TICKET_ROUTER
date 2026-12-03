<?php

namespace App\Services;

use App\Models\OutboxMessage;
use App\Models\Ticket;
use App\Models\User;
use App\Services\Notifications\NotificationGateway;
use App\Services\Notifications\SendResult;
use Illuminate\Support\Facades\Context;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/**
 * Week 16: transactional outbox for ticket notifications.
 *
 *  - enqueue() runs inside the caller's transaction, so a state change and its
 *    notification are saved together or not at all.
 *  - dispatchDue() delivers due messages with a bounded retry budget; a
 *    permanent failure or an exhausted budget goes to "dead_letter" for a
 *    supervisor to retry or dismiss (manual handling of permanent failure).
 */
class NotificationOutbox
{
    /** Text carries only the ticket reference and status: no description or contact details. */
    private const TEMPLATES = [
        'ticket.received' => 'We received your ticket {ticket}. You will be told when it is resolved.',
        'ticket.assigned' => 'Ticket {ticket} ({priority}) has been assigned to you.',
        'ticket.reassigned' => 'Ticket {ticket} was reassigned to you because the previous agent is unavailable.',
        'ticket.needs_triage' => 'Ticket {ticket} could not be routed automatically and needs triage.',
        'ticket.resolved' => 'Ticket {ticket} was marked resolved. Please confirm or reopen it.',
        'ticket.reopened' => 'Ticket {ticket} was reopened by the requester.',
        'ticket.closed' => 'Ticket {ticket} was confirmed and closed by the requester.',
        'sla.warning' => 'Ticket {ticket} has used {ratio} of its SLA time.',
        'sla.breach' => 'Ticket {ticket} has breached its SLA and was escalated to the supervisor.',
        'summary.daily' => 'The support summary for {date} is ready.',
    ];

    public function __construct(
        private readonly NotificationGateway $gateway,
        private readonly RetryPolicy $policy,
    ) {}

    /**
     * $occurrence distinguishes repeated, legitimate events of the same kind
     * (e.g. a ticket resolved twice); the same key twice is a no-op.
     *
     * @param array<string, string> $vars
     */
    public function enqueue(string $event, User $recipient, ?Ticket $ticket = null, string $occurrence = '0', array $vars = []): ?OutboxMessage
    {
        $key = ($ticket?->reference ?? 'system').":{$event}:{$recipient->id}:{$occurrence}";
        if (OutboxMessage::where('idempotency_key', $key)->exists()) {
            Log::info('outbox.duplicate_skipped', ['idempotency_key' => $key]);

            return null;
        }

        $text = self::TEMPLATES[$event] ?? $event;
        $replace = ['ticket' => $ticket?->reference ?? '', 'priority' => $ticket?->priority?->value ?? '', ...$vars];
        foreach ($replace as $k => $v) {
            $text = str_replace('{'.$k.'}', (string) $v, $text);
        }

        $message = OutboxMessage::create([
            'idempotency_key' => $key,
            'ticket_id' => $ticket?->id,
            'event' => $event,
            'recipient_id' => $recipient->id,
            'subject' => '[Help Desk] '.($ticket?->reference ?? 'Summary').": {$event}",
            'body' => mb_substr($text, 0, 300),
            'status' => OutboxMessage::PENDING,
            'attempts' => 0,
            'next_attempt_at' => now(),
            'correlation_id' => Context::get('correlation_id'),
        ]);

        Log::info('outbox.enqueued', ['message_id' => $message->id, 'event' => $event, 'recipient_id' => $recipient->id]);

        return $message;
    }

    /**
     * Week 16 PERF-03: drains batch after batch until nothing is due or the time
     * budget is spent (the first version sent one batch of 25 per minute and fell
     * behind during the peak model).
     *
     * @return array{processed: int, sent: int, retried: int, dead_lettered: int, recovered: int, batches: int}
     */
    public function dispatchDue(?int $budgetSeconds = null): array
    {
        $budget = $budgetSeconds ?? (int) config('helpdesk.notifications.dispatch_budget_seconds');
        $deadline = microtime(true) + $budget;
        $total = ['processed' => 0, 'sent' => 0, 'retried' => 0, 'dead_lettered' => 0, 'recovered' => 0, 'batches' => 0];
        $attempted = []; // each message gets at most one attempt per run, whatever its retry delay
        do {
            $batch = $this->dispatchBatch($attempted);
            $total['batches']++;
            foreach ($batch as $k => $v) {
                $total[$k] += $v;
            }
            usleep(10000); // PERF-04: let request writers in between batches
        } while ($batch['processed'] > 0 && microtime(true) < $deadline && count($attempted) < 5000);

        return $total;
    }

    /** @return array{processed: int, sent: int, retried: int, dead_lettered: int, recovered: int} */
    private function dispatchBatch(array &$attempted): array
    {
        $stats = ['sent' => 0, 'retried' => 0, 'dead_lettered' => 0, 'recovered' => 0];

        // Claim a batch inside a short transaction; the gateway call happens outside it.
        $ids = DB::transaction(function () use (&$stats, $attempted) {
            // Recovery: "sending" past its lease means the process stopped mid-call.
            // Safe to resend: the relay de-duplicates by Idempotency-Key.
            $stats['recovered'] = OutboxMessage::where('status', OutboxMessage::SENDING)
                ->where('next_attempt_at', '<=', now())
                ->update(['status' => OutboxMessage::RETRYING, 'next_attempt_at' => now()]);
            if ($stats['recovered'] > 0) {
                Log::warning('outbox.recovered_in_flight', ['count' => $stats['recovered']]);
            }

            $batch = OutboxMessage::whereIn('status', OutboxMessage::DUE)
                ->where('next_attempt_at', '<=', now())
                ->whereNotIn('id', $attempted)
                ->orderBy('next_attempt_at')->orderBy('id')
                ->limit((int) config('helpdesk.notifications.batch_size'))
                ->pluck('id')->all();

            OutboxMessage::whereIn('id', $batch)->update([
                'status' => OutboxMessage::SENDING,
                // next_attempt_at doubles as the lease expiry while sending.
                'next_attempt_at' => now()->addSeconds((int) config('helpdesk.notifications.lease_seconds')),
            ]);

            return $batch;
        });
        array_push($attempted, ...$ids);

        foreach ($ids as $id) {
            $message = OutboxMessage::with('recipient')->find($id);
            if ($message === null) {
                continue;
            }
            $this->recordOutcome($message, $this->gateway->send($message), $stats);
        }

        return ['processed' => count($ids), ...$stats];
    }

    private function recordOutcome(OutboxMessage $m, SendResult $r, array &$stats): void
    {
        $m->attempts++;
        $context = [
            'message_id' => $m->id,
            'event' => $m->event,
            'attempt' => $m->attempts,
            'max_attempts' => $this->policy->maxAttempts,
            'http_status' => $r->httpStatus,
            'error_code' => $r->errorCode,
            'duration_ms' => $r->durationMs,
            'origin_correlation_id' => $m->correlation_id,
        ];

        if ($r->ok()) {
            $m->fill(['status' => OutboxMessage::SENT, 'sent_at' => now(), 'last_error_code' => null, 'next_attempt_at' => null])->save();
            $stats['sent']++;
            Log::info($m->attempts > 1 ? 'notification.sent_after_retry' : 'notification.sent', $context);

            return;
        }

        $m->last_error_code = $r->errorCode;
        if ($r->failure === 'transient' && $this->policy->canRetry($m->attempts)) {
            $delay = $this->policy->delayAfter($m->attempts);
            $m->fill(['status' => OutboxMessage::RETRYING, 'next_attempt_at' => now()->addMilliseconds($delay)])->save();
            $stats['retried']++;
            Log::warning('notification.retry_scheduled', [...$context, 'retry_in_ms' => $delay]);

            return;
        }

        $m->fill([
            'status' => OutboxMessage::DEAD_LETTER,
            'dead_letter_reason' => $r->failure === 'transient' ? 'retries_exhausted' : 'permanent_rejection',
            'next_attempt_at' => null,
        ])->save();
        $stats['dead_lettered']++;
        Log::error('notification.dead_lettered', [...$context, 'reason' => $m->dead_letter_reason, 'action' => 'manual_review_required']);
    }

    /** Supervisor action after fixing the cause (e.g. correcting a mailbox): a fresh retry budget. */
    public function manualRetry(OutboxMessage $m, User $actor): OutboxMessage
    {
        $m->fill([
            'status' => OutboxMessage::PENDING,
            'attempts' => 0,
            'next_attempt_at' => now(),
            'dead_letter_reason' => null,
            'resolution_note' => "manual retry by user #{$actor->id}",
        ])->save();
        Log::info('notification.manual_retry', ['message_id' => $m->id, 'actor_id' => $actor->id]);

        return $m;
    }

    public function dismiss(OutboxMessage $m, User $actor, string $note): OutboxMessage
    {
        $m->fill(['status' => OutboxMessage::DISMISSED, 'resolution_note' => mb_substr("user #{$actor->id}: ".trim($note), 0, 300)])->save();
        Log::info('notification.dismissed', ['message_id' => $m->id, 'actor_id' => $actor->id]);

        return $m;
    }
}
