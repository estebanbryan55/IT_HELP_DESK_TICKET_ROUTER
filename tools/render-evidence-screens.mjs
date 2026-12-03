// Week 17: renders report images in headless Edge:
//  * terminal-style images of the text evidence (evidence/screenshots/test-*.jpg)
//  * the UAT before/after tables (from evidence/uat/*-results.json)
//  * the data model and deployment diagrams (docs/*.svg)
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
  ['01-phpunit-week17.txt', 'test-01-phpunit-week17.jpg', 'php vendor/bin/phpunit --testdox'],
  ['02-flutter-tests.txt', 'test-02-flutter-tests.jpg', 'flutter test --reporter expanded'],
  ['03-openapi-contract-check.txt', 'test-03-openapi-contract-check.jpg', 'python tools/openapi-check.py'],
  ['04-failure-injection-regression.txt', 'test-04-failure-injection-regression.jpg', 'bash tools/failure-injection.sh'],
  ['05-secret-and-config-scan.txt', 'test-05-secret-and-config-scan.jpg', 'bash tools/secret-scan.sh'],
  ['06-architecture-scoring.txt', 'test-06-architecture-scoring.jpg', 'python tools/score-alternatives.py'],
];
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const colour = (line) => {
  if (/✔|All tests passed|^OK \(|PASSED|  valid$|: 0$|no tokens|no matches|HTTP 20[01]|"status":"ok"|winner A/.test(line)) return 'ok';
  if (/✘|FAIL|NOT found|  NO  |undocumented|winner B|winner C/.test(line)) return 'bad';
  if (/^(=+|---|##|#|>|criterion|operation)/.test(line)) return 'head';
  if (/503|Retry-After|degraded/.test(line)) return 'warn';
  return '';
};

const dir = mkdtempSync(join(tmpdir(), 'w17-render-'));
const page = await launch({ port: 9342 });
async function render(html, out, width = 1200) {
  const file = join(dir, `${out}.html`);
  writeFileSync(file, html);
  await page.viewport(width, 100);
  await page.goto(pathToFileURL(file).href, 600);
  const height = await page.eval('document.documentElement.scrollHeight');
  await page.viewport(width, Math.min(Math.max(height, 200), 6000));
  await page.shot(join(outDir, out), 300);
}

// UAT before/after table
const runOf = (l) => JSON.parse(readFileSync(join(ev, 'uat', `${l}-results.json`), 'utf8'));
const before = runOf('before-fixes');
const after = runOf('retest');
const cell = (s) => `<td class="${s.startsWith('Pass') ? 'ok' : 'bad'}">${esc(s)}</td>`;
const rows = before.results.map((b, i) => `<tr><td>${b.id}</td><td>${esc(b.title)}</td><td>${b.criterion}</td>${cell(b.status)}${cell(after.results[i].status)}<td class="small">${esc(after.results[i].actual)}</td></tr>`).join('');
await render(`<!doctype html><meta charset="utf-8"><style>
  body{margin:0;padding:18px;font:13px 'Segoe UI',Arial;background:#fff;color:#222}
  h2{color:#1b5e9a;margin:0 0 10px}table{border-collapse:collapse;width:100%}
  th{background:#1b5e9a;color:#fff;text-align:left;padding:6px}td{border-bottom:1px solid #e0e0e0;padding:6px;vertical-align:top}
  .ok{color:#2e7d32;font-weight:600}.bad{color:#c62828;font-weight:600}.small{font-size:11.5px;color:#444}
</style><h2>UAT dry run: before fixes ${before.passed}/${before.total} → retest ${after.passed}/${after.total} (release ${after.release})</h2>
<table><tr><th>ID</th><th>Scenario</th><th>Criterion</th><th>Before</th><th>Retest</th><th>Retest observation</th></tr>${rows}</table>`, 'uat-01-before-vs-retest.jpg', 1300);

for (const [svg, out, w] of [['data-model.svg', 'diagram-01-data-model.jpg', 1200], ['deployment-monitoring-diagram.svg', 'diagram-02-deployment-monitoring.jpg', 1200]]) {
  await render(`<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">${readFileSync(join(root, 'docs', svg), 'utf8')}</body>`, out, w);
}

for (const [src, out, cmd] of shots) {
  const text = readFileSync(join(ev, src), 'utf8').replace(/\r/g, '');
  const lines = text.split('\n').map((l) => `<div class="${colour(l)}">${esc(l) || '&nbsp;'}</div>`).join('');
  await render(`<!doctype html><meta charset="utf-8"><style>
    body{margin:0;background:#0d1117;font:13px/1.45 Consolas,'Cascadia Mono',monospace;color:#c9d1d9}
    .bar{background:#161b22;padding:10px 16px;border-bottom:1px solid #30363d;color:#8b949e}
    .bar b{color:#e6edf3}.cmd{color:#7ee787}
    pre{margin:0;padding:12px 16px;white-space:pre-wrap;word-break:break-word}
    .ok{color:#3fb950}.bad{color:#f85149}.head{color:#79c0ff;font-weight:bold}.warn{color:#d29922}
  </style><div class="bar"><b>Week 17 evidence</b> · ${esc(src)}<br><span class="cmd">$ ${esc(cmd)}</span></div><pre>${lines}</pre>`, out);
}
await page.close();
