// Week 16 UI evidence: drives the real Flutter Web build (http://localhost:5016)
// against the real Laravel API (:8016) in headless Edge and saves screenshots
// of the new supervisor Operations screen and the escalation badge.
//
//   node tools/capture-screens.mjs
// Expects: web build served on :5016 (node tools/serve-web.mjs 5016), lab DB
// seeded; the script starts/stops the API on :8016 and the mock relay on :8037.
import { spawn, execSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { launch, sleep } from './cdp.mjs';

const backend = fileURLToPath(new URL('../backend/', import.meta.url));
const tools = fileURLToPath(new URL('./', import.meta.url));
const out = fileURLToPath(new URL('../evidence/screenshots/', import.meta.url));
const API = 'http://127.0.0.1:8016/api/v1';
const WEB = 'http://localhost:5016/';
const PASSWORD = 'Demo-Pass-2026!'; // seeded lab-only demo password

function stopPort(port) {
  try {
    execSync(`powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort ${port} -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"`);
  } catch { /* nothing was listening */ }
  execSync('powershell -NoProfile -Command "Start-Sleep -Milliseconds 500"');
}

async function startApi({ outage = false } = {}) {
  stopPort(8016);
  const env = { ...process.env };
  if (outage) env.DB_DATABASE = `${backend}storage/does-not-exist/missing.sqlite`;
  spawn('php', ['-d', 'zend_extension=opcache', '-d', 'opcache.enable_cli=1', '-S', '127.0.0.1:8016', '../vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php'],
    { cwd: `${backend}public`, env, stdio: 'ignore', detached: true }).unref();
  for (let i = 0; i < 50; i++) {
    try { await fetch('http://127.0.0.1:8016/up'); return; } catch { await sleep(200); }
  }
  throw new Error('API did not start');
}

const artisan = (args, env = {}) => execSync(`php artisan ${args}`, { cwd: backend, env: { ...process.env, ...env } }).toString();

async function signIn(p, email) {
  await p.enableSemantics();
  await p.fill('Email', email);
  await p.fill('Password', PASSWORD);
  await p.click('Sign in', { exact: true });
  await sleep(4500);
}

// ---- Data for the screens: one breached ticket, one dead-lettered notification ----
artisan('migrate:fresh --seed --force');
artisan('helpdesk:run-job dispatch-notifications'); // deliver the seed notifications (log driver)
// Age the seeded Wi-Fi ticket (8 h SLA, high priority = 4 h) so the SLA monitor escalates it.
execSync(`php -r "$d=new PDO('sqlite:database/database.sqlite'); $d->exec(\\"update tickets set created_at=datetime('now','-5 hours'), sla_due_at=datetime('now','-1 hours') where id=1\\");"`, { cwd: backend });
artisan('helpdesk:run-job sla-scan');
// A notification the relay rejects permanently -> dead letter (manual review).
writeFileSync(`${tools}.relay-mode`, 'reject');
stopPort(8037);
spawn('php', ['-S', '127.0.0.1:8037', `${tools}mock-notify-relay.php`], { stdio: 'ignore', detached: true }).unref();
await sleep(800);
artisan('helpdesk:run-job dispatch-notifications', { NOTIFY_DRIVER: 'http', NOTIFY_GATEWAY_URL: 'http://127.0.0.1:8037/send' });
writeFileSync(`${tools}.relay-mode`, 'ok');

await startApi();
const p = await launch({ width: 1366, height: 900 });
try {
  await p.viewport(1366, 900);
  await p.goto(WEB, 7000);
  await signIn(p, 'supervisor@example.test');
  await p.shot(`${out}ui-01-supervisor-list-escalated-badge.jpg`);

  await p.enableSemantics();
  await p.click('Operations');
  await sleep(4500); // the lab API (php -S, no OPcache) needs ~0.4 s per request
  await p.shot(`${out}ui-02-operations-readiness-metrics-jobs.jpg`);

  await p.viewport(1366, 1200);
  await sleep(800);
  await p.shot(`${out}ui-03-operations-dead-letter-and-alert.jpg`);

  await p.enableSemantics();
  await p.click('Retry', { exact: true });
  await sleep(2500);
  await p.shot(`${out}ui-04-dead-letter-retried-by-supervisor.jpg`, 200);

  await sleep(4000);
  await p.enableSemantics();
  await p.click('Run sla scan');
  await sleep(2500);
  await p.shot(`${out}ui-05-manual-sla-scan-job-recorded.jpg`, 200);

  // Narrow (375 px) browser
  await p.viewport(375, 812, true);
  await p.goto(WEB, 6000);
  await signIn(p, 'supervisor@example.test');
  await p.enableSemantics();
  await p.click('Operations');
  await sleep(4500); // the lab API (php -S, no OPcache) needs ~0.4 s per request
  await p.shot(`${out}ui-06-narrow-375-operations.jpg`);

  // Database outage while on the Operations screen
  await p.viewport(1366, 900);
  await startApi({ outage: true });
  await p.enableSemantics();
  await p.click('Refresh');
  await sleep(4000);
  await p.shot(`${out}ui-07-operations-during-database-outage.jpg`);

  await startApi();
  await p.enableSemantics();
  await p.click('Try again');
  await sleep(4500);
  await p.shot(`${out}ui-08-operations-recovered.jpg`);
} finally {
  await p.close();
  stopPort(8037);
}
console.log('done; API left running on :8016');
