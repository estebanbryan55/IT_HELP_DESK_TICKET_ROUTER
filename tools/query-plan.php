<?php
// Week 16 PERF-01: does the (requester_id, id) index change the plan and cost
// of the requester's ticket list (WHERE requester_id = ? ORDER BY id DESC LIMIT 20)?
// Works on a temporary COPY of the lab database; the lab file is not changed.
//
//   php tools/query-plan.php
$src = __DIR__.'/../backend/database/database.sqlite';
$copy = sys_get_temp_dir().'/w16-query-plan.sqlite';
copy($src, $copy);
$db = new PDO('sqlite:'.$copy, null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
$requester = (int) $db->query("select id from users where email = 'load.r01@example.test'")->fetchColumn();
$rows = (int) $db->query('select count(*) from tickets')->fetchColumn();
$sql = 'select * from tickets where requester_id = ? order by id desc limit 20 offset 0';

function measure(PDO $db, string $sql, int $requester, string $label): void
{
    $plan = $db->prepare("explain query plan $sql");
    $plan->execute([$requester]);
    echo "--- $label\n";
    foreach ($plan->fetchAll(PDO::FETCH_ASSOC) as $p) {
        echo "  plan: {$p['detail']}\n";
    }
    $stmt = $db->prepare($sql);
    $times = [];
    for ($i = 0; $i < 300; $i++) {
        $t = hrtime(true);
        $stmt->execute([$requester]);
        $stmt->fetchAll();
        $times[] = (hrtime(true) - $t) / 1e6;
    }
    sort($times);
    printf("  300 runs: median %.3f ms, p95 %.3f ms, max %.3f ms\n\n", $times[149], $times[284], end($times));
}

echo "PERF-01 query plan check   ".date('c')."   SQLite ".$db->query('select sqlite_version()')->fetchColumn()."\n";
echo "tickets: $rows, requester: load.r01 (#$requester)\n";
echo "query: $sql\n\n";
measure($db, $sql, $requester, 'WITH index tickets_requester_id_id_index (Week 16)');
$db->exec('drop index tickets_requester_id_id_index');
measure($db, $sql, $requester, 'WITHOUT the index (Week 15 schema)');
$db = null; // release the file handle before deleting the copy
@unlink($copy);
