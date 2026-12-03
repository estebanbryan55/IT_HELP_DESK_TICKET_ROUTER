<?php
// Week 16: data-integrity snapshot used before/after load runs and around the
// rollback rehearsal. Reads the lab SQLite file directly; prints counts only.
//
//   php tools/db-integrity.php [path/to/database.sqlite]
$path = $argv[1] ?? __DIR__.'/../backend/database/database.sqlite';
$db = new PDO('sqlite:'.$path, null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
$one = fn (string $sql) => $db->query($sql)->fetchColumn();
$tables = $db->query("select name from sqlite_master where type='table'")->fetchAll(PDO::FETCH_COLUMN);

$out = [
    'tickets' => (int) $one('select count(*) from tickets'),
    'ticket_events' => (int) $one('select count(*) from ticket_events'),
    'duplicate_idempotency_keys' => (int) $one('select count(*) from (select requester_id, idempotency_key from tickets where idempotency_key is not null group by 1,2 having count(*) > 1)'),
    'duplicate_references' => (int) $one('select count(*) from (select reference from tickets group by 1 having count(*) > 1)'),
    'tickets_without_created_event' => (int) $one("select count(*) from tickets t where t.idempotency_key is not null and not exists (select 1 from ticket_events e where e.ticket_id = t.id and e.action = 'created')"),
    'closed_without_closed_at' => (int) $one("select count(*) from tickets where status = 'closed' and closed_at is null"),
    'migrations' => (int) $one('select count(*) from migrations'),
    'has_week16_schema' => in_array('notification_outbox', $tables, true),
];
if ($out['has_week16_schema']) {
    $out['outbox_by_status'] = $db->query('select status, count(*) n from notification_outbox group by status')->fetchAll(PDO::FETCH_KEY_PAIR);
    $out['job_runs'] = (int) $one('select count(*) from job_runs');
}
$out['ticket_state_fingerprint'] = substr(hash('sha256', implode(',', $db->query('select id || ":" || status from tickets order by id')->fetchAll(PDO::FETCH_COLUMN))), 0, 16);
echo json_encode($out, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES), "\n";
