#!/usr/bin/env node
// Week 17 workload driver (Node 18+, no dependencies).
//
//   node tools/load-test.mjs --base http://127.0.0.1:8017/api/v1 --env A \
//        --models baseline,ordinary,peak,spike --out ../evidence/perf-envA.json
//
// Virtual users (VUs) sign in once with the fictional seeded accounts
// (load.rNN@example.test, the three agents, the supervisor), then loop over a
// role-specific request mix with think time. Logins are spaced 3.2 s apart so
// the per-IP login limit (20/min) is respected: the rate limiter is part of
// the system under test, not something the tool works around.
//
// Results: client-side latency per request (percentiles, throughput, status
// classes, per-endpoint), 10-second time series, and php process CPU/memory
// sampled every 2 s. Warm-up seconds are excluded from the statistics.
import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { writeFileSync } from 'node:fs';

const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => {
  if (a.startsWith('--')) acc.push([a.slice(2), all[i + 1]?.startsWith('--') ? 'true' : all[i + 1]]);
  return acc;
}, []));
const BASE = args.base ?? 'http://127.0.0.1:8017/api/v1';
const ENV = args.env ?? 'A';
const PASSWORD = 'Demo-Pass-2026!'; // shared lab password of the fictional seed accounts
const SCALE = Number(args.scale ?? 1); // shorten every phase for a smoke run (e.g. 0.1)

// ---- Workload models (docs/workload-model.md) ---------------------------------
const MODELS = {
  baseline: { vus: { requester: 1 }, thinkMs: [1000, 1000], durationS: 30, warmupS: 5, createShare: 0.15,
    question: 'Unloaded latency per endpoint (reference point).' },
  ordinary: { vus: { requester: 7, agent: 2, supervisor: 1 }, thinkMs: [2000, 6000], durationS: 180, warmupS: 20, createShare: 0.15,
    question: 'A normal office hour: ~10 people active at once, a few tickets per minute.' },
  peak: { vus: { requester: 16, agent: 3, supervisor: 1 }, thinkMs: [500, 1500], durationS: 180, warmupS: 20, createShare: 0.30,
    question: 'Deadline/outage morning: everyone active, ticket submissions double.' },
  spike: { vus: { requester: 16, agent: 3, supervisor: 1 }, thinkMs: [0, 0], durationS: 45, warmupS: 0, createShare: 0.30,
    question: 'Sudden burst with no think time: does it fail safely and recover?' },
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const rand = (a, b) => a + Math.random() * (b - a);
const pick = (xs) => xs[Math.floor(Math.random() * xs.length)];

async function call(method, path, token, body, extraHeaders = {}) {
  const t0 = performance.now();
  let status = 0;
  let json = null;
  try {
    const res = await fetch(BASE + path, {
      method,
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...extraHeaders,
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(15000), // same limit as the Flutter client
    });
    status = res.status;
    const text = await res.text();
    try { json = JSON.parse(text); } catch { json = null; }
  } catch {
    status = 0; // network error or client timeout
  }
  return { status, json, ms: performance.now() - t0 };
}

// ---- Accounts -------------------------------------------------------------------
const ACCOUNTS = {
  requester: Array.from({ length: 16 }, (_, i) => `load.r${String(i + 1).padStart(2, '0')}@example.test`),
  agent: ['agent.network@example.test', 'agent.hardware@example.test', 'agent.accounts@example.test'],
  supervisor: ['supervisor@example.test'],
};

async function signInAll() {
  const sessions = { requester: [], agent: [], supervisor: [] };
  for (const role of ['supervisor', 'agent', 'requester']) {
    for (const email of ACCOUNTS[role]) {
      for (let attempt = 0; attempt < 5; attempt++) {
        const r = await call('POST', '/auth/login', null, { email, password: PASSWORD });
        if (r.status === 200) { sessions[role].push({ email, token: r.json.token }); break; }
        process.stderr.write(`login ${email} -> ${r.status}, waiting\n`);
        await sleep(15000);
      }
      await sleep(3200);
    }
  }
  return sessions;
}

// ---- Request mix per role -----------------------------------------------------
const SUBJECTS = ['Wi-Fi drops in Library 2F', 'Cannot print to Room 210 printer', 'Projector not detected', 'LMS login loops back',
  'Laptop will not charge', 'Email quota warning', 'Lab PC 14 very slow'];
const CATS = ['network', 'hardware', 'software', 'account', 'other'];

async function requesterStep(vu, model, record) {
  const r = Math.random();
  if (r < model.createShare) {
    const key = randomUUID();
    const res = await call('POST', '/tickets', vu.token, {
      category: pick(CATS), priority: pick(['low', 'normal', 'normal', 'high']),
      subject: pick(SUBJECTS), description: 'Fictional load-test ticket: the device stops working after a few minutes of use.',
    }, { 'Idempotency-Key': key });
    record('POST /tickets', res);
    if (res.status === 201) vu.created.push(res.json?.data?.id);
  } else if (r < model.createShare + 0.15 && vu.lastList.length) {
    record('GET /tickets/{id}', await call('GET', `/tickets/${pick(vu.lastList)}`, vu.token));
  } else if (r < model.createShare + 0.25) {
    record('GET /tickets?status', await call('GET', `/tickets?status=${pick(['open', 'assigned', 'resolved'])}`, vu.token));
  } else {
    const res = await call('GET', '/tickets', vu.token);
    record('GET /tickets', res);
    if (res.status === 200) vu.lastList = (res.json?.data ?? []).map((t) => t.id);
  }
}

async function agentStep(vu, model, record) {
  const r = Math.random();
  if (r < 0.5 || !vu.lastList.length) {
    const res = await call('GET', '/tickets', vu.token);
    record('GET /tickets', res);
    if (res.status === 200) vu.lastList = (res.json?.data ?? []).filter((t) => ['assigned', 'in_progress'].includes(t.status)).map((t) => ({ id: t.id, status: t.status }));
  } else if (r < 0.8) {
    record('GET /tickets/{id}', await call('GET', `/tickets/${pick(vu.lastList).id}`, vu.token));
  } else {
    const t = pick(vu.lastList);
    const to = t.status === 'assigned' ? 'in_progress' : 'resolved';
    const res = await call('POST', `/tickets/${t.id}/transition`, vu.token, { status: to, note: to === 'resolved' ? 'Fixed during load test.' : null });
    record('POST /tickets/{id}/transition', res);
    t.status = res.status === 200 ? to : t.status;
  }
}

async function supervisorStep(vu, model, record) {
  const r = Math.random();
  if (r < 0.4) record('GET /tickets (all)', await call('GET', '/tickets', vu.token));
  else if (r < 0.6) record('GET /ops/metrics', await call('GET', '/ops/metrics', vu.token));
  else if (r < 0.8) record('GET /health', await call('GET', '/health', null));
  else record('GET /tickets?page', await call('GET', `/tickets?page=${1 + Math.floor(Math.random() * 20)}`, vu.token));
}

const STEP = { requester: requesterStep, agent: agentStep, supervisor: supervisorStep };

// ---- Resource sampler (php processes) ---------------------------------------
function startSampler() {
  const samples = [];
  const ps = spawn('powershell', ['-NoProfile', '-Command',
    'while ($true) { $p = Get-Process php -ErrorAction SilentlyContinue; ' +
    '$c = ($p | Measure-Object CPU -Sum).Sum; $m = ($p | Measure-Object WorkingSet64 -Sum).Sum; ' +
    '[Console]::Out.WriteLine(("{0},{1},{2}" -f [DateTimeOffset]::Now.ToUnixTimeMilliseconds(), $c, $m)); Start-Sleep -Milliseconds 2000 }']);
  let buf = '';
  ps.stdout.on('data', (d) => {
    buf += d;
    let i;
    while ((i = buf.indexOf('\n')) >= 0) {
      const [t, cpu, mem] = buf.slice(0, i).trim().split(',').map(Number);
      buf = buf.slice(i + 1);
      if (!Number.isNaN(t)) samples.push({ t, cpu: cpu || 0, mem: mem || 0 });
    }
  });
  return { samples, stop: () => ps.kill() };
}

function resourceStats(samples, from, to) {
  const s = samples.filter((x) => x.t >= from && x.t <= to);
  const cpuPct = [];
  for (let i = 1; i < s.length; i++) {
    const dt = (s[i].t - s[i - 1].t) / 1000;
    if (dt > 0 && s[i].cpu >= s[i - 1].cpu) cpuPct.push(((s[i].cpu - s[i - 1].cpu) / dt) * 100); // % of one core
  }
  const mem = s.map((x) => x.mem / 1048576);
  const avg = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null);
  return {
    samples: s.length,
    php_cpu_avg_pct_of_one_core: round(avg(cpuPct)),
    php_cpu_max_pct_of_one_core: round(cpuPct.length ? Math.max(...cpuPct) : null),
    php_memory_avg_mb: round(avg(mem)),
    php_memory_max_mb: round(mem.length ? Math.max(...mem) : null),
  };
}

// ---- Statistics ------------------------------------------------------------------
const round = (x) => (x == null ? null : Math.round(x * 10) / 10);
function pct(sorted, p) {
  if (!sorted.length) return null;
  return round(sorted[Math.max(0, Math.ceil((p / 100) * sorted.length) - 1)]);
}
function summarize(rows, seconds) {
  const ms = rows.map((r) => r.ms).sort((a, b) => a - b);
  const by = (f) => rows.filter(f).length;
  return {
    requests: rows.length,
    throughput_rps: round(rows.length / Math.max(1, seconds)),
    p50_ms: pct(ms, 50), p90_ms: pct(ms, 90), p95_ms: pct(ms, 95), p99_ms: pct(ms, 99), max_ms: round(ms.at(-1) ?? null),
    status_2xx: by((r) => r.status >= 200 && r.status < 300),
    status_409_expected_conflict: by((r) => r.status === 409),
    status_429_rate_limited: by((r) => r.status === 429),
    status_other_4xx: by((r) => r.status >= 400 && r.status < 500 && ![409, 429].includes(r.status)),
    status_5xx: by((r) => r.status >= 500),
    network_or_timeout: by((r) => r.status === 0),
    error_rate: rows.length ? Math.round((by((r) => r.status >= 500 || r.status === 0) / rows.length) * 10000) / 10000 : 0,
  };
}

async function runModel(name, sessions, sampler) {
  const m = { ...MODELS[name] };
  m.durationS = Math.max(5, Math.round(m.durationS * SCALE));
  m.warmupS = Math.round(m.warmupS * SCALE);
  const rows = [];
  const start = Date.now();
  const measureFrom = start + m.warmupS * 1000;
  const end = start + (m.warmupS + m.durationS) * 1000;
  const record = (endpoint, res) => {
    const t = Date.now();
    if (t >= measureFrom && t <= end) rows.push({ t, endpoint, status: res.status, ms: res.ms });
  };

  const vus = [];
  for (const [role, n] of Object.entries(m.vus)) {
    for (let i = 0; i < n; i++) {
      const s = sessions[role][i % sessions[role].length];
      vus.push({ role, token: s.token, lastList: [], created: [] });
    }
  }
  process.stderr.write(`[${ENV}] ${name}: ${vus.length} VUs, ${m.warmupS}s warm-up + ${m.durationS}s\n`);

  await Promise.all(vus.map(async (vu, i) => {
    await sleep(i * 150); // ramp-up: stagger VU starts
    while (Date.now() < end) {
      await STEP[vu.role](vu, m, record);
      const think = rand(...m.thinkMs);
      if (think > 0) await sleep(think);
    }
  }));

  // Time series in 10 s buckets.
  const series = [];
  for (let b = measureFrom; b < end; b += 10000) {
    const bucket = rows.filter((r) => r.t >= b && r.t < b + 10000);
    const s = summarize(bucket, 10);
    series.push({ second: Math.round((b - measureFrom) / 1000), requests: s.requests, p95_ms: s.p95_ms, errors: s.status_5xx + s.network_or_timeout, rate_limited: s.status_429_rate_limited });
  }
  const endpoints = {};
  for (const ep of [...new Set(rows.map((r) => r.endpoint))].sort()) {
    endpoints[ep] = summarize(rows.filter((r) => r.endpoint === ep), m.durationS);
  }

  return {
    model: name,
    question: m.question,
    virtual_users: m.vus,
    think_time_ms: m.thinkMs,
    warmup_s: m.warmupS,
    duration_s: m.durationS,
    create_share: m.createShare,
    overall: summarize(rows, m.durationS),
    endpoints,
    series,
    resources: resourceStats(sampler.samples, measureFrom, end),
    tickets_created: vus.reduce((n, v) => n + v.created.length, 0),
  };
}

// ---- Main -------------------------------------------------------------------------
const models = (args.models ?? 'baseline,ordinary,peak,spike').split(',');
const sampler = startSampler();
const startedAt = new Date().toISOString();
const health0 = await call('GET', '/health');
process.stderr.write(`[${ENV}] health before: ${health0.status} ${JSON.stringify(health0.json?.checks ?? {})}\n`);
const sessions = await signInAll();
const results = [];
for (const name of models) {
  results.push(await runModel(name, sessions, sampler));
  await sleep(5000); // cool-down between models
}
const health1 = await call('GET', '/health');
sampler.stop();

// Sign out every VU token so no load-test token outlives the run.
for (const s of Object.values(sessions).flat()) await call('POST', '/auth/logout', s.token);

const report = {
  environment: ENV,
  base_url: BASE,
  started_at: startedAt,
  finished_at: new Date().toISOString(),
  node: process.version,
  health_before: { status: health0.status, body: health0.json },
  health_after: { status: health1.status, body: health1.json },
  results,
};
if (args.out) writeFileSync(args.out, JSON.stringify(report, null, 2));

// Human-readable summary on stdout.
console.log(`Environment ${ENV}  ${BASE}  ${startedAt}`);
console.log('model     VUs  req   rps   p50    p95    p99    max     2xx  409  429  5xx  net  err%   cpu%avg  memMBmax');
for (const r of results) {
  const o = r.overall;
  const vus = Object.values(r.virtual_users).reduce((a, b) => a + b, 0);
  console.log([r.model.padEnd(9), String(vus).padStart(3), String(o.requests).padStart(5), String(o.throughput_rps).padStart(5),
    String(o.p50_ms).padStart(6), String(o.p95_ms).padStart(6), String(o.p99_ms).padStart(6), String(o.max_ms).padStart(7),
    String(o.status_2xx).padStart(6), String(o.status_409_expected_conflict).padStart(4), String(o.status_429_rate_limited).padStart(4),
    String(o.status_5xx).padStart(4), String(o.network_or_timeout).padStart(4), (o.error_rate * 100).toFixed(2).padStart(6),
    String(r.resources.php_cpu_avg_pct_of_one_core).padStart(8), String(r.resources.php_memory_max_mb).padStart(9)].join(' '));
}
console.log(`health after: HTTP ${health1.status} ${JSON.stringify(health1.json?.checks ?? {})}`);
