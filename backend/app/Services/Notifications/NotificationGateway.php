<?php

namespace App\Services\Notifications;

use App\Models\OutboxMessage;

interface NotificationGateway
{
    public function send(OutboxMessage $message): SendResult;
}
