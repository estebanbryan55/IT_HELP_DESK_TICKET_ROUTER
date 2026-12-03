<?php

namespace App\Services\Notifications;

use App\Models\OutboxMessage;
use Illuminate\Support\Facades\Log;

/**
 * Lab driver: "delivers" by writing the minimised message to the log. Used
 * when no mail/SMS relay is approved for the environment (NOTIFY_DRIVER=log).
 */
class LogNotificationGateway implements NotificationGateway
{
    public function send(OutboxMessage $message): SendResult
    {
        Log::info('notification.delivered_to_log', [
            'message_id' => $message->id,
            'event' => $message->event,
            'recipient_id' => $message->recipient_id,
        ]);

        return new SendResult(null, 200);
    }
}
