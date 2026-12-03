<?php

namespace App\Services\Notifications;

use App\Models\OutboxMessage;
use App\Services\RetryPolicy;
use Illuminate\Http\Client\ConnectionException;
use Illuminate\Support\Facades\Http;
use Throwable;

/**
 * Posts a notification to the mail/SMS relay (NOTIFY_DRIVER=http). The
 * Idempotency-Key lets the relay drop a resend after an interrupted attempt.
 * Short timeout: a slow relay must not hold the dispatcher.
 */
class HttpNotificationGateway implements NotificationGateway
{
    public function send(OutboxMessage $message): SendResult
    {
        $started = microtime(true);
        $ms = fn () => (int) round((microtime(true) - $started) * 1000);

        try {
            $response = Http::timeout((int) config('helpdesk.notifications.timeout_seconds'))
                ->acceptJson()
                ->withHeaders(['Idempotency-Key' => $message->idempotency_key])
                ->post((string) config('helpdesk.notifications.gateway_url'), [
                    'to' => $message->recipient?->email,
                    'subject' => $message->subject,
                    'body' => $message->body,
                ]);
        } catch (ConnectionException) {
            return new SendResult('transient', null, 'connection_failed', $ms());
        } catch (Throwable $e) {
            return new SendResult('transient', null, 'client_error:'.class_basename($e), $ms());
        }

        $class = RetryPolicy::classifyHttpStatus($response->status());

        return new SendResult(
            $class === 'none' ? null : $class,
            $response->status(),
            $class === 'none' ? null : 'http_'.$response->status(),
            $ms(),
        );
    }
}
