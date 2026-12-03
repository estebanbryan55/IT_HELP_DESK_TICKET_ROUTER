<?php

namespace App\Services\Notifications;

/** Outcome of one delivery attempt. $failure is null, "transient" or "permanent". */
final class SendResult
{
    public function __construct(
        public readonly ?string $failure,
        public readonly ?int $httpStatus = null,
        public readonly ?string $errorCode = null,
        public readonly int $durationMs = 0,
    ) {}

    public function ok(): bool
    {
        return $this->failure === null;
    }
}
