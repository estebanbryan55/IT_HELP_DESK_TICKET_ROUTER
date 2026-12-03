// Week 16: renders report images in headless Edge (no extra libraries):
//  * terminal-style images of the saved text evidence (evidence/screenshots/test-*.jpg)
//  * the deployment/monitoring diagram (docs/*.svg -> evidence/screenshots/diagram-*.jpg)
//  * charts built from the measured JSON (evidence/screenshots/chart-*.jpg)
//   node tools/render-evidence-screens.mjs
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch } from './cdp.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const ev = join(root, 'evidence');
const outDir = join(ev, 'screenshots');
const shots = [
  ['01-phpunit-week16.txt', 'test-01-phpunit-week16.jpg', 'php vendor/bin/phpunit --testdox'],
  ['02-query-plan-perf01.txt', 'test-02-query-plan-perf01.jpg', 'php tools/query-plan.php'],
  ['04-rollback-rehearsal.txt', 'test-03-rollback-rehearsal.jpg', 'bash tools/rollback-rehearsal.sh'],
  ['05-notification-failure.txt', 'test-04-notification-failure.jpg', 'bash tools/notification-failure.sh'],
  ['06-failure-injection-week16.txt', 'test-05-failure-injection.jpg', 'bash tools/failure-injection.sh'],
  ['08-flutter-tests.txt', 'test-06-flutter-tests.jpg', 'flutter test --reporter expanded'],
  ['09-secret-and-config-scan.txt', 'test-07-secret-and-config-scan.jpg', 'bash tools/secret-scan.sh'],
  ['perf/envA-summary.txt', 'test-08-load-envA.jpg', 'node tools/load-test.mjs --env A (php artisan serve)'],
  ['perf/envB-before-summary.txt', 'test-09-load-envB-before.jpg', 'bash tools/perf-run.sh envB-before (initial code)'],
  ['perf/envB-fix2-summary.txt', 'test-10-load-envB-fix2.jpg', 'bash tools/perf-run.sh envB-fix2 (IMMEDIATE transactions)'],
  ['perf/envB-fix3-summary.txt', 'test-11-load-envB-fix3.jpg', 'bash tools/perf-run.sh envB-fix3 peak,spike'],
  ['perf/envB-fix4-storm-summary.txt', 'test-12-load-envB-fix4-storm.jpg', 'TRIGGER_SLA_AT=115 bash tools/perf-run.sh envB-fix4-storm peak'],
  ['perf/envB-before-log-summary.txt', 'test-13-log-envB-before-locks.jpg', 'python tools/summarize-log.py (laravel.log during envB-before)'],
];

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const colour = (line) => {
  if (/✔|All tests passed|^OK \(|: yes|HTTP 20[01]|"status":"ok"|sent_after_retry|no tokens|no matches|files containing them: 0/.test(line)) return 'ok';
  if (/✘|FAIL|ERROR|locked|dead_letter|HTTP 5|NO$/.test(line)) return 'bad';
  if (/^(=+|---|##|#|>|model)/.test(line)) return 'head';
  if (/503|Retry-After|degraded|retry|attention|warn/i.test(line)) return 'warn';
  return '';
};

const dir = mkdtempSync(join(tmpdir(), 'w16-render-'));
const page = await launch({ port: 9336 });

async function render(html, out, width = 1200, minHeight = 300) {
  const file = join(dir, `${out}.html`);
  writeFileSync(file, html);
  await page.viewport(width, 100); // measure the real content height, not the window
  await page.goto(pathToFileURL(file).href, 600);
  const height = await page.eval('document.documentElement.scrollHeight');
  await page.viewport(width, Math.min(Math.max(height, minHeight), 6000));
  await page.shot(join(outDir, out), 300);
}

// ---- charts from the measured JSON -------------------------------------------------
const load = (label) => JSON.parse(readFileSync(join(ev, 'perf', `${label}-results.json`), 'utf8'));
const runs = [['envA', 'A dev server'], ['envB-before', 'B initial'], ['envB-fix1', 'B fix 1'], ['envB-fix2', 'B fix 2'], ['envB-fix3', 'B fix 3']];

function bars(title, unit, rows, max, colourOf) {
  const w = 1100, left = 230, barW = w - left - 140, rowH = 30;
  const h = 70 + rows.length * rowH;
  const items = rows.map(([label, value, note], i) => {
    const y = 50 + i * rowH;
    const len = value == null ? 0 : Math.max(2, (Math.min(value, max) / max) * barW);
    return `<text x="${left - 10}" y="${y + 18}" text-anchor="end">${esc(label)}</text>
      <rect x="${left}" y="${y + 4}" width="${len}" height="20" rx="3" fill="${colourOf(value)}"/>
      <text x="${left + len + 8}" y="${y + 19}">${value == null ? 'n/a' : value.toLocaleString('en-US')} ${unit}${note ? ' ' + esc(note) : ''}</text>`;
  }).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" font-family="Segoe UI, Arial" font-size="13">
    <rect width="100%" height="100%" fill="#fff"/><text x="20" y="28" font-size="17" font-weight="700" fill="#1b5e9a">${esc(title)}</text>${items}</svg>`;
}

const rowsFor = (model, metric) => runs.map(([l, name]) => {
  const r = load(l).results.find((x) => x.model === model);
  return [name, r ? (metric === 'err' ? Math.round(r.overall.error_rate * 10000) / 100 : r.overall[metric]) : null];
});
const p95Peak = rowsFor('peak', 'p95_ms');
const errPeak = rowsFor('peak', 'err');
const errSpike = rowsFor('spike', 'err');
const tput = rowsFor('peak', 'throughput_rps');

const chartHtml = (svgs) => `<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">${svgs.join('<br>')}</body>`;
await page.viewport(1100, 800);
await render(chartHtml([
  bars('Peak model (20 VUs): p95 latency per run (lower is better; threshold 1,000 ms)', 'ms', p95Peak, 9500, (v) => (v > 1000 ? '#c62828' : '#2e7d32')),
  bars('Peak model: throughput (requests per second)', 'req/s', tput, 20, () => '#1b5e9a'),
]), 'chart-01-peak-latency-throughput.jpg', 1100);
await render(chartHtml([
  bars('Peak model: server errors (5xx + network) per run, % (threshold 2%)', '%', errPeak, 30, (v) => (v > 2 ? '#c62828' : '#2e7d32')),
  bars('Spike model: server errors per run, % (must fail safely)', '%', errSpike, 30, (v) => (v > 2 ? '#c62828' : '#2e7d32')),
]), 'chart-02-error-rates.jpg', 1100);

// Time series: breach storm mid-peak, before and after PERF-05.
function series(label, title) {
  const r = load(label).results.find((x) => x.model === 'peak');
  const pts = r.series;
  const w = 1100, h = 260, left = 70, right = 30, top = 40, bottom = 40;
  const maxY = 2000;
  const x = (i) => left + (i / (pts.length - 1)) * (w - left - right);
  const y = (v) => top + (1 - Math.min(v, maxY) / maxY) * (h - top - bottom);
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.p95_ms ?? 0).toFixed(1)}`).join(' ');
  const errs = pts.map((p, i) => (p.errors ? `<circle cx="${x(i)}" cy="${y(Math.min(p.p95_ms, maxY))}" r="7" fill="#c62828"/><text x="${x(i) + 10}" y="${y(Math.min(p.p95_ms, maxY)) + 4}" fill="#c62828">${p.errors} × 5xx, p95 ${Math.round(p.p95_ms)} ms</text>` : '')).join('');
  const grid = [0, 500, 1000, 1500, 2000].map((v) => `<line x1="${left}" x2="${w - right}" y1="${y(v)}" y2="${y(v)}" stroke="#e0e0e0"/><text x="${left - 8}" y="${y(v) + 4}" text-anchor="end" fill="#666">${v}</text>`).join('');
  const ticks = pts.map((p, i) => (i % 3 === 0 ? `<text x="${x(i)}" y="${h - 18}" text-anchor="middle" fill="#666">${p.second}s</text>` : '')).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" font-family="Segoe UI, Arial" font-size="12">
    <rect width="100%" height="100%" fill="#fff"/><text x="20" y="24" font-size="15" font-weight="700" fill="#1b5e9a">${esc(title)}</text>
    ${grid}${ticks}<path d="${line}" fill="none" stroke="#1b5e9a" stroke-width="2.5"/>${errs}
    <text x="${left}" y="${h - 4}" fill="#666">p95 per 10-second bucket (ms, capped at 2,000 on the chart); SLA scan with ~1,700 overdue tickets started about 30 s into the window</text></svg>`;
}
await render(chartHtml([
  series('envB-fix3-storm', 'Breach storm during peak, PERF-04 only (chunks of 100): 3 × 5xx, worst bucket p95 10 s'),
  series('envB-fix4-storm', 'Same storm with PERF-05 (chunks of 25, max 200 alerts per run): 0 errors, worst bucket 609 ms'),
]), 'chart-03-breach-storm-before-after.jpg', 1100);

// ---- diagram -----------------------------------------------------------------------------
const svg = readFileSync(join(root, 'docs', 'week16-deployment-monitoring-diagram.svg'), 'utf8');
await render(`<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">${svg}</body>`, 'diagram-01-deployment-monitoring.jpg', 1200, 760);

// ---- text evidence --------------------------------------------------------------------
for (const [src, out, cmd] of shots) {
  const text = readFileSync(join(ev, src), 'utf8').replace(/\r/g, '');
  const lines = text.split('\n').map((l) => `<div class="${colour(l)}">${esc(l) || '&nbsp;'}</div>`).join('');
  const html = `<!doctype html><meta charset="utf-8"><style>
    body{margin:0;background:#0d1117;font:13px/1.45 Consolas,'Cascadia Mono',monospace;color:#c9d1d9}
    .bar{background:#161b22;padding:10px 16px;border-bottom:1px solid #30363d;color:#8b949e}
    .bar b{color:#e6edf3}.cmd{color:#7ee787}
    pre{margin:0;padding:12px 16px;white-space:pre-wrap;word-break:break-word}
    .ok{color:#3fb950}.bad{color:#f85149}.head{color:#79c0ff;font-weight:bold}.warn{color:#d29922}
  </style><div class="bar"><b>Week 16 evidence</b> · ${esc(src)}<br><span class="cmd">$ ${esc(cmd)}</span></div><pre>${lines}</pre>`;
  await render(html, out);
}
await page.close();
