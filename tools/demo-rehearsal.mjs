// Week 18: timed rehearsal of the final demonstration (docs/demo-script.md).
// Walks the demo story in the real Flutter build (:5018) against the real API
// (:8018), records the time of every step, and saves one screenshot per step to
// evidence/demo-fallback/. Those screenshots + index.html are the prepared
// fallback if a dependency fails during the live demo.
//
//   node tools/demo-rehearsal.mjs        (web build served on :5018)
import { spawn, execSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { launch, sleep } from './cdp.mjs';

const backend = fileURLToPath(new URL('../backend/', import.meta.url));
const out = fileURLToPath(new URL('../evidence/demo-fallback/', import.meta.url));
mkdirSync(out, { recursive: true });
const API = 'http://127.0.0.1:8018/api/v1';
const WEB = 'http://localhost:5018/';
const PASSWORD = 'Demo-Pass-2026!'; // shared lab password of the fictional seed accounts

function stopPort(port) {
  try {
    execSync(`powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort ${port} -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"`);
  } catch { /* nothing listening */ }
  execSync('powershell -NoProfile -Command "Start-Sleep -Milliseconds 500"');
}
async function startApi({ outage = false } = {}) {
  stopPort(8018);
  const env = { ...process.env };
  if (outage) env.DB_DATABASE = `${backend}storage/does-not-exist/missing.sqlite`;
  spawn('php', ['-d', 'zend_extension=opcache', '-d', 'opcache.enable_cli=1', '-S', '127.0.0.1:8018',
    '../vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php'], { cwd: `${backend}public`, env, stdio: 'ignore', detached: true }).unref();
  for (let i = 0; i < 50; i++) {
    try { await fetch('http://127.0.0.1:8018/up'); return; } catch { await sleep(200); }
  }
  throw new Error('API did not start');
}
async function api(method, path, token) {
  const res = await fetch(API + path, { method, headers: { Accept: 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  return { status: res.status, body: await res.text() };
}

execSync('php artisan helpdesk:demo-reset', { cwd: backend });
writeFileSync(`${backend}storage/logs/laravel.log`, '');
await startApi();

const steps = [];
const t0 = Date.now();
const p = await launch({ port: 9344, width: 1366, height: 900 });
let n = 0;
async function step(title, say, fn) {
  const s = Date.now();
  await fn();
  n++;
  const file = `${String(n).padStart(2, '0')}.jpg`;
  await p.shot(`${out}${file}`, 400);
  steps.push({ n, title, say, file, at: Math.round((s - t0) / 1000), seconds: Math.round((Date.now() - s) / 100) / 10 });
  console.log(`${n}. ${title} (${steps.at(-1).seconds}s)`);
}
async function signIn(email) {
  await p.goto(WEB, 6000);
  await p.enableSemantics();
  await p.fill('Email', email);
  await p.fill('Password', PASSWORD);
  await p.click('Sign in', { exact: true });
  await sleep(4000);
  await p.enableSemantics();
}
const textShot = async (title, text) => {
  const esc = (x) => x.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  await p.goto(`data:text/html;charset=utf-8,${encodeURIComponent(`<body style="margin:0;background:#0d1117;color:#c9d1d9;font:14px/1.5 Consolas,monospace"><div style="background:#161b22;padding:10px 16px;color:#7ee787">${esc(title)}</div><pre style="padding:14px 16px;white-space:pre-wrap">${esc(text)}</pre></body>`)}`, 800);
};

try {
  await p.viewport(1366, 900);
  await step('Environment check: readiness and release', 'Health is ok, release 2026.12.08-final, scheduler running: the system I demo is the one in the portfolio.', async () => {
    const h = await api('GET', '/health');
    await textShot('$ curl http://127.0.0.1:8018/api/v1/health', JSON.stringify(JSON.parse(h.body), null, 2));
  });
  await step('Requester signs in', 'Sam, a student, sees only their own tickets. The token lives in memory only.', async () => { await signIn('student@example.test'); });
  await step('Submit a ticket with validation', 'Client validation first; the server validates again. One Idempotency-Key per form prevents duplicates.', async () => {
    await p.click('New ticket', { exact: true });
    await sleep(1500);
    await p.enableSemantics();
    await p.click('Category');
    await sleep(700);
    await p.click('Network', { exact: true });
    await sleep(500);
    await p.fill('Subject', 'VPN disconnects in Lab 2');
    await p.fill('Description', 'The VPN client disconnects every ten minutes on the Lab 2 computers since Monday.');
    await p.click('Submit ticket');
    await sleep(3000);
  });
  await step('Rule-based routing happened in the same request', 'The ticket already has a reference and Nico, the network specialist with the lowest load.', async () => {
    await p.enableSemantics();
    await p.click('VPN disconnects in Lab 2');
    await sleep(2500);
  });
  await step('Access control (API): another requester gets 404', 'Not 403: an unseen ticket looks exactly like a missing one, so ids cannot be probed (Week 15 DEF-01).', async () => {
    const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify({ email: 'employee@example.test', password: PASSWORD }) });
    const tok = (await login.json()).token;
    const list = JSON.parse((await api('GET', '/tickets?q=VPN', (await (await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify({ email: 'supervisor@example.test', password: PASSWORD }) })).json()).token)).body);
    const id = list.data[0].id;
    const r = await api('GET', `/tickets/${id}`, tok);
    await textShot(`$ curl -H "Authorization: Bearer <employee token>" ${API}/tickets/${id}`, `HTTP ${r.status}\n${r.body}`);
  });
  await step('Agent works and resolves the ticket', 'Nico starts work and resolves with a note; the requester is notified through the outbox.', async () => {
    await p.viewport(1366, 900);
    await signIn('agent.network@example.test');
    await p.fill('Search', 'VPN');
    await p.key('Enter');
    await sleep(2000);
    await p.enableSemantics();
    await p.click('VPN disconnects in Lab 2');
    await sleep(2500);
    await p.enableSemantics();
    await p.click('Start work');
    await sleep(2000);
    await p.enableSemantics();
    await p.click('Resolve');
    await sleep(1000);
    await p.enableSemantics();
    await p.fill('Note', 'Updated the VPN client profile on all Lab 2 computers.');
    await p.click('Confirm', { exact: true });
    await sleep(2500);
  });
  await step('Requester confirms: ticket closed, full history', 'Erin confirms the printer fix; the history is the audit trail (append-only ticket_events).', async () => {
    await signIn('employee@example.test');
    await p.click('Printer jam in Registrar');
    await sleep(2500);
    await p.enableSemantics();
    await p.click('Confirm fixed');
    await sleep(2500);
  });
  await step('Automation: SLA breach escalated', 'The SLA monitor escalated the overdue Wi-Fi ticket and notified the supervisor; found with search.', async () => {
    await signIn('supervisor@example.test');
    await p.fill('Search', 'Wi-Fi drops');
    await p.key('Enter');
    await sleep(2500);
    await p.enableSemantics();
    await p.click('Wi-Fi drops in Library 2F');
    await sleep(2500);
  });
  await step('Operations: readiness, metrics, jobs, dead letter', 'Every alert has an owner. This notification was rejected permanently, so a person must decide.', async () => {
    await p.clickAt(28, 28);
    await sleep(2000);
    await p.enableSemantics();
    await p.click('Operations');
    await sleep(4500);
  });
  await step('Manual handling: supervisor retries', 'Retry gives a fresh, bounded budget (4 attempts with backoff); the action is recorded.', async () => {
    await p.enableSemantics();
    await p.click('Retry', { exact: true });
    await sleep(3000);
  });
  await step('Prepared failure: database outage', 'I stop the database. Users see a plain message with a reference; readiness says degraded, liveness stays up.', async () => {
    await p.clickAt(28, 28);
    await sleep(2000);
    await startApi({ outage: true });
    await p.enableSemantics();
    await p.click('Refresh');
    await sleep(3000);
  });
  await step('Recovery without signing in again', 'Database back; Try again recovers. Nothing was lost; no secrets appeared in any error.', async () => {
    await startApi();
    await p.enableSemantics();
    await p.click('Try again');
    await sleep(3500);
  });
  await step('Logs: one correlation id across the system', 'The same id is in the response header, laravel.log, ticket_events and the outbox row: I can trace any complaint.', async () => {
    const log = readFileSync(`${backend}storage/logs/laravel.log`, 'utf8').split('\n')
      .filter((l) => /ticket\.created|outbox\.enqueued|notification\.manual_retry|health\.database_unavailable/.test(l)).slice(0, 8)
      .map((l) => l.replace(/[A-Z]:\\[^ "]*/g, '<path>').slice(0, 220)).join('\n');
    await textShot('$ grep -E "ticket.created|outbox.enqueued|manual_retry|database_unavailable" storage/logs/laravel.log', log);
  });
} finally {
  await p.close();
}

const total = Math.round((Date.now() - t0) / 1000);
writeFileSync(`${out}rehearsal.json`, JSON.stringify({ at: new Date().toISOString(), total_seconds: total, steps }, null, 2));
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
writeFileSync(`${out}index.html`, `<!doctype html><meta charset="utf-8"><title>Help Desk Demo Fallback</title>
<style>body{font:15px 'Segoe UI',Arial;margin:0;background:#f5f7fa;color:#222}header{background:#1b5e9a;color:#fff;padding:18px 24px}
section{max-width:1200px;margin:24px auto;background:#fff;border-radius:10px;box-shadow:0 1px 4px #0002;padding:18px 22px}
h2{margin:0 0 6px;color:#1b5e9a}p{margin:4px 0 12px}img{width:100%;border:1px solid #ddd;border-radius:6px}.say{color:#555;font-style:italic}</style>
<header><h1 style="margin:0">IT Help Desk Ticket Router: final demo fallback walkthrough</h1>
<p style="margin:6px 0 0">Recorded ${new Date().toISOString().slice(0, 16).replace('T', ' ')} UTC from the real build (release 2026.12.08-final), fictional data. Use only if the live demo cannot run.</p></header>
${steps.map((s) => `<section><h2>${s.n}. ${esc(s.title)}</h2><p class="say">${esc(s.say)}</p><img src="${s.file}" alt="${esc(s.title)}"></section>`).join('\n')}
`);
console.log(`\n${steps.length} steps in ${total} s (automated, without narration)`);
