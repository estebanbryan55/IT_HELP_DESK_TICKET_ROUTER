<?php
// Week 16: stand-in for the mail/SMS relay used in the controlled notification
// failure. Behaviour is switched by the mode file next to this script:
//   ok      -> 202 Accepted
//   down    -> 503 (transient: the outbox must retry)
//   reject  -> 422 (permanent: the outbox must dead-letter, no retry)
// Every request is appended to mock-notify-relay.log (event and key only).
//
//   php -S 127.0.0.1:8037 tools/mock-notify-relay.php
$modeFile = __DIR__.'/.relay-mode';
$mode = is_file($modeFile) ? trim(file_get_contents($modeFile)) : 'ok';
$body = json_decode(file_get_contents('php://input'), true) ?? [];
$status = ['ok' => 202, 'down' => 503, 'reject' => 422][$mode] ?? 202;
file_put_contents(__DIR__.'/.relay.log', sprintf("%s %s %d key=%s subject=%s\n", date('H:i:s'), $mode, $status,
    $_SERVER['HTTP_IDEMPOTENCY_KEY'] ?? '-', $body['subject'] ?? '-'), FILE_APPEND);
http_response_code($status);
header('Content-Type: application/json');
echo json_encode(['accepted' => $status === 202]);
