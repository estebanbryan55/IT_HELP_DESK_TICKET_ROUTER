// Week 18 UAT dry run: executes the 12 UAT scenario cards (docs/uat-scenarios.md)
// in the real Flutter Web build (headless Edge) against the real API, and
// verifies each outcome through the API/database. Produces a pass/fail record
// with one screenshot per scenario. This is the facilitator's DRY RUN before
// (and the retest after) the stakeholder session; it does not replace testers.
//
//   node tools/uat-run.mjs <label>          e.g. before-fixes | retest
// Expects the web build on :5018 (node tools/serve-web.mjs 5018).
import { spawn, execSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { launch, sleep } from './cdp.mjs';

const LABEL = process.argv[2] ?? 'run';
const backend = fileURLToPath(new URL('../backend/', import.meta.url));
const tools = fileURLToPath(new URL('./', import.meta.url));
const outDir = fileURLToPath(new URL(`../evidence/uat/${LABEL}/`, import.meta.url));
mkdirSync(outDir, { recursive: true });
const API = 'http://127.0.0.1:8018/api/v1';
const WEB = 'http://localhost:5018/';
const PASSWORD = 'Demo-Pass-2026!'; // shared lab password of the fictional seed accounts

// ---- environment helpers ---------------------------------------------------------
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
    '../vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php'],
  { cwd: `${backend}public`, env, stdio: 'ignore', detached: true }).unref();
  for (let i = 0; i < 50; i++) {
    try { await fetch('http://127.0.0.1:8018/up'); return; } catch { await sleep(200); }
  }
  throw new Error('API did not start');
}
const artisan = (args, env = {}) => execSync(`php artisan ${args}`, { cwd: backend, env: { ...process.env, ...env } }).toString();
const sql = (q) => JSON.parse(execSync(`php -r "$d=new PDO('sqlite:database/database.sqlite'); echo json_encode($d->query(\\"${q}\\")->fetchAll(PDO::FETCH_ASSOC));"`, { cwd: backend }).toString());

async function api(method, path, token, body) {
  const res = await fetch(API + path, {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  let json = null;
  try { json = await res.json(); } catch { /* empty */ }
  return { status: res.status, json };
}
const tokens = {};
const tokenFor = async (email) => (tokens[email] ??= (await api('POST', '/auth/login', null, { email, password: PASSWORD })).json.token);

// ---- data for the session -----------------------------------------------------------
artisan('migrate:fresh --seed --force');
artisan('helpdesk:seed-workload --requesters=2 --tickets=30');
artisan('helpdesk:run-job dispatch-notifications');
// UAT-08: the seeded Wi-Fi ticket (#1) is past its SLA.
execSync(`php -r "$d=new PDO('sqlite:database/database.sqlite'); $d->exec(\\"update tickets set created_at=datetime('now','-5 hours'), sla_due_at=datetime('now','-1 hours') where id=1\\");"`, { cwd: backend });
artisan('helpdesk:run-job sla-scan');
artisan('helpdesk:run-job dispatch-notifications');
// UAT-09: one notification the relay rejects permanently (mailbox does not exist).
writeFileSync(`${tools}.relay-mode`, 'reject');
stopPort(8037);
spawn('php', ['-S', '127.0.0.1:8037', `${tools}mock-notify-relay.php`], { stdio: 'ignore', detached: true }).unref();
await sleep(800);
await startApi();
const emp = await tokenFor('employee@example.test');
const failTicket = (await api('POST', '/tickets', emp, { category: 'hardware', subject: 'Keyboard missing keys in Lab 4', description: 'Two keys are missing from the keyboard of PC 12 in Lab 4.' })).json.data;
artisan('helpdesk:run-job dispatch-notifications', { NOTIFY_DRIVER: 'http', NOTIFY_GATEWAY_URL: 'http://127.0.0.1:8037/send' });
writeFileSync(`${tools}.relay-mode`, 'ok');
stopPort(8037);

// ---- scenario runner ---------------------------------------------------------------------
const results = [];
const p = await launch({ port: 9338, width: 1366, height: 900 });
let interactions = 0;
const click = async (text, opts) => { interactions++; await p.click(text, opts); };
const fill = async (label, text) => { interactions++; await p.fill(label, text); };
const seen = async (text, opts) => !!(await p.find(text, opts));

async function signIn(email) {
  await p.viewport(1366, 900);
  await p.goto(WEB, 6000);
  await p.enableSemantics();
  await p.fill('Email', email);
  await p.fill('Password', PASSWORD);
  await p.click('Sign in', { exact: true });
  await sleep(3500);
  await p.enableSemantics();
}
async function openTicket(subject) {
  await click(subject);
  await sleep(2500);
  await p.enableSemantics();
}

async function scenario(id, title, role, criterion, fn) {
  interactions = 0;
  const started = Date.now();
  let status = 'Pass';
  let actual = '';
  try {
    const r = await fn();
    actual = r.actual;
    if (!r.ok) status = 'Fail';
    else if (r.comment) { status = 'Pass with comment'; actual += ` (${r.comment})`; }
  } catch (e) {
    status = 'Fail';
    actual = `Could not complete: ${e.message}`;
  }
  await p.shot(`${outDir}${id}.jpg`, 400);
  results.push({ id, title, role, criterion, status, actual, interactions, seconds: Math.round((Date.now() - started) / 100) / 10 });
  console.log(`${id} ${status}: ${actual}`);
}

try {
  // UAT-01 Requester submits a valid ticket
  await signIn('student@example.test');
  await scenario('UAT-01', 'Submit a valid ticket and see its reference', 'Requester', 'AC-1, AC-3', async () => {
    await click('New ticket', { exact: true });
    await sleep(1500);
    await p.enableSemantics();
    await click('Category');
    await sleep(800);
    await click('Software', { exact: true });
    await sleep(600);
    await fill('Subject', 'Cannot open the LMS gradebook');
    await fill('Description', 'The LMS gradebook page shows a blank screen after login since this morning.');
    await click('Submit ticket');
    await sleep(3000);
    await p.enableSemantics();
    const t = (await api('GET', '/tickets', await tokenFor('student@example.test'))).json.data.find((x) => x.subject === 'Cannot open the LMS gradebook');
    const listed = await seen('Cannot open the LMS gradebook');
    return {
      ok: !!t && listed && !!t.agent,
      actual: t ? `${t.reference} created, assigned to ${t.agent?.name ?? 'nobody'}; visible in My tickets: ${listed}; ${interactions} interactions` : 'ticket not found',
    };
  });

  // UAT-02 Validation before sending
  await scenario('UAT-02', 'Get clear messages for missing fields; nothing is sent', 'Requester', 'AC-2', async () => {
    const before = sql('select count(*) n from tickets')[0].n;
    await click('New ticket', { exact: true });
    await sleep(1500);
    await p.enableSemantics();
    await fill('Subject', 'pc');
    await click('Submit ticket');
    await sleep(1200);
    await p.enableSemantics();
    const msgs = ['Choose a category', 'Subject must be at least 5 characters', 'Description must be at least 10 characters'];
    const shown = [];
    for (const m of msgs) if (await seen(m)) shown.push(m);
    const after = sql('select count(*) n from tickets')[0].n;
    await p.shot(`${outDir}UAT-02.jpg`, 200);
    await p.clickAt(28, 28); // back to the list
    await sleep(1500);
    return { ok: shown.length === 3 && before === after, actual: `messages shown: ${shown.length}/3 (${shown.join('; ')}); tickets before/after: ${before}/${after}` };
  });

  // UAT-03 Agent works and resolves the new ticket
  const t01 = (await api('GET', '/tickets', await tokenFor('student@example.test'))).json.data.find((x) => x.subject === 'Cannot open the LMS gradebook');
  const agentEmail = { 'Hana Hardware': 'agent.hardware@example.test', 'Nico Network': 'agent.network@example.test', 'Ari Accounts': 'agent.accounts@example.test' }[t01?.agent?.name];
  await signIn(agentEmail ?? 'agent.accounts@example.test');
  await scenario('UAT-03', 'Agent starts work and resolves with a note', 'Agent', 'AC-4', async () => {
    await openTicket('Cannot open the LMS gradebook');
    await click('Start work');
    await sleep(2000);
    await p.enableSemantics();
    await click('Resolve');
    await sleep(1000);
    await p.enableSemantics();
    await fill('Note', 'Cleared the LMS cache and re-linked the gradebook.');
    await click('Confirm', { exact: true });
    await sleep(2500);
    await p.enableSemantics();
    const t = (await api('GET', `/tickets/${t01.id}`, await tokenFor(agentEmail))).json.data;
    return { ok: t.status === 'resolved' && !!t.resolution_note, actual: `status ${t.status}, note "${t.resolution_note}", ${interactions} interactions` };
  });

  // UAT-04 Requester confirms
  await signIn('student@example.test');
  await scenario('UAT-04', 'Requester confirms the fix and the ticket closes', 'Requester', 'AC-4', async () => {
    await openTicket('Cannot open the LMS gradebook');
    const offered = await seen('Confirm fixed') && await seen('Not fixed');
    await click('Confirm fixed');
    await sleep(2500);
    await p.enableSemantics();
    const t = (await api('GET', `/tickets/${t01.id}`, await tokenFor('student@example.test'))).json.data;
    const steps = t.events.map((e) => e.to_status ?? e.action).join(' → ');
    return { ok: offered && t.status === 'closed', actual: `both buttons offered: ${offered}; status ${t.status}; history: ${steps}` };
  });

  // UAT-05 Requester rejects ("Not fixed")
  const ag = await tokenFor('agent.hardware@example.test');
  const projector = (await api('GET', '/tickets', emp)).json.data.find((x) => x.subject.startsWith('Projector'));
  await api('POST', `/tickets/${projector.id}/transition`, ag, { status: 'in_progress' });
  await api('POST', `/tickets/${projector.id}/transition`, ag, { status: 'resolved', note: 'Replaced the HDMI cable.' });
  await signIn('employee@example.test');
  await scenario('UAT-05', 'Requester says "Not fixed" and the agent is told', 'Requester', 'AC-5', async () => {
    await openTicket('Projector not detected');
    await click('Not fixed');
    await sleep(1000);
    await p.enableSemantics();
    await fill('Note', 'Still no signal with the new cable.');
    await click('Confirm', { exact: true });
    await sleep(2500);
    await p.enableSemantics();
    const t = (await api('GET', `/tickets/${projector.id}`, emp)).json.data;
    const notified = sql(`select count(*) n from notification_outbox where ticket_id=${projector.id} and event='ticket.reopened'`)[0].n;
    return { ok: t.status === 'in_progress' && notified > 0, actual: `status ${t.status}; ticket.reopened queued for agent: ${notified > 0}` };
  });

  // UAT-06..09 Supervisor
  await signIn('supervisor@example.test');
  await scenario('UAT-06', 'Supervisor reassigns a ticket to another agent', 'Supervisor', 'AC-3', async () => {
    await openTicket('Keyboard missing keys in Lab 4');
    await click('Reassign');
    await sleep(1500);
    await p.enableSemantics();
    await click('Nico Network');
    await sleep(2500);
    const t = (await api('GET', `/tickets/${failTicket.id}`, await tokenFor('supervisor@example.test'))).json.data;
    const hanaSees = (await api('GET', `/tickets/${failTicket.id}`, await tokenFor('agent.hardware@example.test'))).status;
    await p.shot(`${outDir}UAT-06.jpg`, 200);
    await p.clickAt(28, 28);
    await sleep(2000);
    return { ok: t.agent?.name === 'Nico Network' && hanaSees === 404, actual: `now assigned to ${t.agent?.name}; previous agent gets HTTP ${hanaSees}` };
  });

  await scenario('UAT-07', 'Supervisor finds an older ticket by reference', 'Supervisor', 'AC-6', async () => {
    const target = sql("select reference, subject from tickets where subject like 'Load-test ticket%' order by id limit 1")[0];
    const t0 = Date.now();
    await p.enableSemantics();
    let found = await seen(target.reference);
    let how = 'visible on first screen';
    if (!found && await seen('Search')) {
      await fill('Search', target.reference);
      await p.key('Enter');
      await sleep(2500);
      await p.enableSemantics();
      found = await seen(target.reference);
      how = 'search by reference';
    }
    if (!found) {
      for (let i = 0; i < 8 && !found; i++) {
        await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 683, y: 500, deltaX: 0, deltaY: 1200 });
        await sleep(600);
        await p.enableSemantics();
        found = await seen(target.reference);
        if (!found && await seen('Load more')) { await click('Load more'); await sleep(2000); await p.enableSemantics(); found = await seen(target.reference); how = 'Load more'; }
      }
      if (!found) how = 'scrolled to the end of the list';
    }
    const secs = Math.round((Date.now() - t0) / 1000);
    const total = sql('select count(*) n from tickets')[0].n;
    return { ok: found && secs <= 30, actual: `${target.reference} ${found ? 'found' : 'NOT found'} (${how}); ${total} tickets exist, list shows the newest 20 only unless paged; ${secs} s` };
  });

  await scenario('UAT-08', 'Overdue ticket is marked Escalated on list and page', 'Supervisor', 'AC-7', async () => {
    await p.goto(WEB, 300); // stay signed in? token is in memory: reload signs out, so sign in again
    await signIn('supervisor@example.test');
    let how = 'first screen';
    if (!(await seen('Wi-Fi drops in Library 2F')) && await seen('Search')) {
      await fill('Search', 'Wi-Fi drops');
      await p.key('Enter');
      await sleep(2500);
      await p.enableSemantics();
      how = 'search';
    }
    const onList = await seen('Escalated');
    await openTicket('Wi-Fi drops in Library 2F');
    const onPage = await seen('Escalated');
    const notified = sql("select count(*) n from notification_outbox where ticket_id=1 and event='sla.breach' and recipient_id=(select id from users where email='supervisor@example.test')")[0].n;
    return { ok: onList && onPage && notified > 0, actual: `found via ${how}; list: ${onList}; ticket page: ${onPage}${onPage ? '' : ' (page shows only "SLA overdue")'}; supervisor notified: ${notified > 0}` };
  });

  await scenario('UAT-09', 'Supervisor retries a failed notification', 'Supervisor', 'AC-8', async () => {
    await p.clickAt(28, 28);
    await sleep(2000);
    await p.enableSemantics();
    await click('Operations');
    await sleep(4000);
    await p.enableSemantics();
    const listed = await seen('Notifications needing review') && await seen('Permanent Rejection');
    await click('Retry', { exact: true });
    await sleep(3000);
    const row = sql(`select status, resolution_note from notification_outbox where ticket_id=${failTicket.id} and resolution_note is not null`)[0];
    return { ok: listed && row?.status === 'pending', actual: `dead letter listed: ${listed}; after Retry: ${row?.status} (${row?.resolution_note})` };
  });

  // UAT-10 access control
  await scenario('UAT-10', 'Requester and agent cannot open tickets that are not theirs', 'Requester / Agent', 'AC-9', async () => {
    const st = await tokenFor('student@example.test');
    const r1 = await api('GET', `/tickets/${projector.id}`, st);
    const r2 = await api('GET', `/tickets/${projector.id}`, await tokenFor('agent.accounts@example.test'));
    const leaks = JSON.stringify([r1.json, r2.json]).includes('Projector');
    await p.goto(WEB, 300);
    await signIn('agent.accounts@example.test');
    const visible = await seen('Projector not detected');
    return { ok: r1.status === 404 && r2.status === 404 && !leaks && !visible, actual: `student HTTP ${r1.status}, other agent HTTP ${r2.status}, details leaked: ${leaks}, shown in agent list: ${visible}` };
  });

  // UAT-11 outage and recovery
  await signIn('student@example.test');
  await scenario('UAT-11', 'Outage shows a safe message; Try again recovers', 'Requester', 'AC-10', async () => {
    await startApi({ outage: true });
    await click('Refresh');
    await sleep(2500);
    await p.enableSemantics();
    const msg = await seen('temporarily unavailable');
    const ref = await seen('ref ');
    await p.shot(`${outDir}UAT-11a-outage.jpg`, 200);
    await startApi();
    await click('Try again');
    await sleep(3000);
    await p.enableSemantics();
    const back = await seen('Cannot open the LMS gradebook');
    return { ok: msg && ref && back, actual: `safe message: ${msg}; reference shown: ${ref}; recovered without new sign-in: ${back}` };
  });

  // UAT-12 phone width
  await scenario('UAT-12', 'Submit a ticket at 375 px width', 'Requester', 'AC-11', async () => {
    await p.viewport(375, 812, true);
    await p.goto(WEB, 6000);
    await p.enableSemantics();
    await p.fill('Email', 'employee@example.test');
    await p.fill('Password', PASSWORD);
    await p.click('Sign in', { exact: true });
    await sleep(3500);
    await p.enableSemantics();
    await click('New ticket', { exact: true });
    await sleep(1500);
    await p.enableSemantics();
    await click('Category');
    await sleep(800);
    await click('Network', { exact: true });
    await sleep(600);
    await fill('Subject', 'No Wi-Fi in Faculty Room');
    await fill('Description', 'Laptops cannot see the campus Wi-Fi in the faculty room since noon.');
    const overflow = await p.eval('document.documentElement.scrollWidth > window.innerWidth');
    await click('Submit ticket');
    await sleep(3000);
    await p.enableSemantics();
    const created = (await api('GET', '/tickets', emp)).json.data.some((x) => x.subject === 'No Wi-Fi in Faculty Room');
    return { ok: created && !overflow, actual: `ticket created: ${created}; horizontal overflow: ${overflow}` };
  });
} finally {
  await p.close();
}

// helper used by UAT-07 scrolling
async function send(method, params) { return p.send(method, params); }

const passed = results.filter((r) => r.status.startsWith('Pass')).length;
writeFileSync(`${outDir}../${LABEL}-results.json`, JSON.stringify({ label: LABEL, release: '2026.12.08-final', at: new Date().toISOString(), passed, total: results.length, results }, null, 2));
const md = [`# UAT dry run: ${LABEL}`, '', `Release 2026.12.08-final · ${new Date().toISOString()} · ${passed}/${results.length} passed`, '',
  '| ID | Scenario | Role | Criterion | Result | Actual | Interactions | Seconds |', '|---|---|---|---|---|---|---|---|',
  ...results.map((r) => `| ${r.id} | ${r.title} | ${r.role} | ${r.criterion} | **${r.status}** | ${r.actual.replace(/\|/g, '/')} | ${r.interactions} | ${r.seconds} |`)].join('\n');
writeFileSync(`${outDir}../${LABEL}-results.md`, md + '\n');
console.log(`\n${passed}/${results.length} passed`);
