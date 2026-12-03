// Week 18: renders the final text evidence, the final UAT table and the diagrams
// as images for the report (evidence/screenshots/).
//   node tools/render-evidence-screens.mjs
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch } from './cdp.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const ev = join(root, 'evidence');
const outDir = join(ev, 'screenshots');
mkdirSync(outDir, { recursive: true });
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const colour = (l) => (/✔|PASS|All tests passed|^OK \(|PASSED|  valid$|: 0$|0 failure|no tokens|404 Not Found/.test(l) ? 'ok'
  : /✘|FAIL  |FAILED|NOT found/.test(l) ? 'bad' : /^(=+|---|##|#|>|\$)/.test(l) ? 'head' : '');

const dir = mkdtempSync(join(tmpdir(), 'w18-render-'));
const page = await launch({ port: 9346 });
async function render(html, out, width = 1200) {
  const file = join(dir, `${out}.html`);
  writeFileSync(file, html);
  await page.viewport(width, 100);
  await page.goto(pathToFileURL(file).href, 600);
  const h = await page.eval('document.documentElement.scrollHeight');
  await page.viewport(width, Math.min(Math.max(h, 200), 6000));
  await page.shot(join(outDir, out), 300);
}

for (const [src, out, cmd] of [
  ['01-phpunit-final.txt', 'test-01-phpunit-final.jpg', 'php vendor/bin/phpunit --testdox'],
  ['02-demo-preflight.txt', 'test-02-demo-preflight.jpg', 'bash tools/demo-preflight.sh'],
  ['03-flutter-tests.txt', 'test-03-flutter-tests.jpg', 'flutter analyze && flutter test'],
  ['04-openapi-contract-check.txt', 'test-04-openapi-contract-check.jpg', 'python tools/openapi-check.py'],
  ['05-secret-and-config-scan.txt', 'test-05-secret-and-config-scan.jpg', 'bash tools/secret-scan.sh'],
  ['06-demo-access-check.txt', 'test-06-demo-access-check.jpg', 'bash tools/demo-access-check.sh VPN'],
]) {
  const lines = readFileSync(join(ev, src), 'utf8').replace(/\r/g, '').split('\n').map((l) => `<div class="${colour(l)}">${esc(l) || '&nbsp;'}</div>`).join('');
  await render(`<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#0d1117;font:13px/1.45 Consolas,monospace;color:#c9d1d9}
    .bar{background:#161b22;padding:10px 16px;color:#8b949e}.bar b{color:#e6edf3}.cmd{color:#7ee787}pre{margin:0;padding:12px 16px;white-space:pre-wrap}
    .ok{color:#3fb950}.bad{color:#f85149}.head{color:#79c0ff;font-weight:bold}</style>
    <div class="bar"><b>Week 18 final evidence</b> · ${esc(src)}<br><span class="cmd">$ ${esc(cmd)}</span></div><pre>${lines}</pre>`, out);
}

const uat = JSON.parse(readFileSync(join(ev, 'uat', 'final-results.json'), 'utf8'));
await render(`<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:18px;font:13px 'Segoe UI',Arial}h2{color:#1b5e9a;margin:0 0 10px}
  table{border-collapse:collapse;width:100%}th{background:#1b5e9a;color:#fff;text-align:left;padding:6px}td{border-bottom:1px solid #e0e0e0;padding:6px;vertical-align:top}
  .ok{color:#2e7d32;font-weight:600}.bad{color:#c62828;font-weight:600}.s{font-size:11.5px;color:#444}</style>
  <h2>Final UAT dry run on release ${esc(uat.release)}: ${uat.passed}/${uat.total}</h2><table><tr><th>ID</th><th>Scenario</th><th>Criterion</th><th>Result</th><th>Observation</th></tr>
  ${uat.results.map((r) => `<tr><td>${r.id}</td><td>${esc(r.title)}</td><td>${r.criterion}</td><td class="${r.status.startsWith('Pass') ? 'ok' : 'bad'}">${r.status}</td><td class="s">${esc(r.actual)}</td></tr>`).join('')}</table>`, 'uat-01-final.jpg', 1300);

for (const [svg, out] of [['data-model.svg', 'diagram-01-data-model.jpg'], ['deployment-monitoring-diagram.svg', 'diagram-02-deployment-monitoring.jpg']]) {
  await render(`<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">${readFileSync(join(root, 'docs', svg), 'utf8')}</body>`, out);
}
await page.close();
