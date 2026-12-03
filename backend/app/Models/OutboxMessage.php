<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/**
 * Week 16: one notification waiting for (or finished with) delivery.
 * The body holds only the ticket reference and status (data minimisation).
 */
#[Fillable([
    'idempotency_key', 'ticket_id', 'event', 'recipient_id', 'subject', 'body', 'status', 'attempts',
    'next_attempt_at', 'last_error_code', 'dead_letter_reason', 'resolution_note', 'sent_at', 'correlation_id',
])]
class OutboxMessage extends Model
{
    public const PENDING = 'pending';
    public const RETRYING = 'retrying';
    public const SENDING = 'sending';
    public const SENT = 'sent';
    public const DEAD_LETTER = 'dead_letter';
    public const DISMISSED = 'dismissed';

    /** Statuses the dispatcher picks up. */
    public const DUE = [self::PENDING, self::RETRYING];

    protected $table = 'notification_outbox';

    protected function casts(): array
    {
        return [
            'attempts' => 'integer',
            'next_attempt_at' => 'datetime',
            'sent_at' => 'datetime',
        ];
    }

    public function recipient(): BelongsTo
    {
        return $this->belongsTo(User::class, 'recipient_id');
    }

    public function ticket(): BelongsTo
    {
        return $this->belongsTo(Ticket::class);
    }
}
