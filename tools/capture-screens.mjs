// Week 17 UI evidence for the UAT fixes: paging ("Load more"), search, and the
// requester's "Overdue" wording. Real Flutter build (:5017) + real API (:8017).
//   node tools/capture-screens.mjs
import { spawn, execSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { launch, sleep } from './cdp.mjs';

const backend = fileURLToPath(new URL('../backend/', import.meta.url));
const out = fileURLToPath(new URL('../evidence/screenshots/', import.meta.url));
mkdirSync(out, { recursive: true });
const WEB = 'http://localhost:5017/';
const PASSWORD = 'Demo-Pass-2026!'; // seeded lab-only demo password

function stopPort(port) {
  try {
    execSync(`powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort ${port} -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"`);
  } catch { /* nothing listening */ }
}
const artisan = (a) => execSync(`php artisan ${a}`, { cwd: backend }).toString();

artisan('migrate:fresh --seed --force');
artisan('helpdesk:seed-workload --requesters=2 --tickets=30');
execSync(`php -r "$d=new PDO('sqlite:database/database.sqlite'); $d->exec(\\"update tickets set created_at=datetime('now','-5 hours'), sla_due_at=datetime('now','-1 hours') where id=1\\");"`, { cwd: backend });
artisan('helpdesk:run-job sla-scan');
stopPort(8017);
spawn('php', ['-d', 'zend_extension=opcache', '-d', 'opcache.enable_cli=1', '-S', '127.0.0.1:8017',
  '../vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php'], { cwd: `${backend}public`, stdio: 'ignore', detached: true }).unref();
await sleep(1500);

const p = await launch({ port: 9340, width: 1366, height: 900 });
async function signIn(email) {
  await p.goto(WEB, 6000);
  await p.enableSemantics();
  await p.fill('Email', email);
  await p.fill('Password', PASSWORD);
  await p.click('Sign in', { exact: true });
  await sleep(4000);
  await p.enableSemantics();
}
try {
  await p.viewport(1366, 900);
  await signIn('supervisor@example.test');
  for (let i = 0; i < 6; i++) {
    await p.send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 683, y: 600, deltaX: 0, deltaY: 1500 });
    await sleep(400);
  }
  await sleep(800);
  await p.shot(`${out}ui-01-list-showing-20-of-n-load-more.jpg`);
  await p.enableSemantics();
  await p.click('Load more');
  await sleep(2500);
  for (let i = 0; i < 6; i++) {
    await p.send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 683, y: 600, deltaX: 0, deltaY: 1500 });
    await sleep(400);
  }
  await p.shot(`${out}ui-02-list-after-load-more-all-shown.jpg`);

  await signIn('supervisor@example.test');
  await p.fill('Search', 'projector room 999');
  await p.key('Enter');
  await sleep(2500);
  await p.shot(`${out}ui-03-search-no-match.jpg`);

  await signIn('student@example.test');
  await p.shot(`${out}ui-04-requester-sees-overdue-not-escalated.jpg`);
  await p.enableSemantics();
  await p.click('Wi-Fi drops in Library 2F');
  await sleep(2500);
  await p.shot(`${out}ui-05-requester-history-plain-language-no-internal-notes.jpg`);

  await p.viewport(375, 812, true);
  await signIn('supervisor@example.test');
  await p.shot(`${out}ui-06-narrow-375-search-field.jpg`);
} finally {
  await p.close();
}
console.log('done; API left running on :8017');
