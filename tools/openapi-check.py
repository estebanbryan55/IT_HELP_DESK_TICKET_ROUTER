"""Week 17: checks docs/openapi.yaml against the real API.

  1. Lint      - OpenAPI 3.1 structure: unique operationIds, responses, tags,
                 every $ref resolves, path parameters declared.
  2. Coverage  - every Laravel api/* route is documented and every documented
                 operation exists (php artisan route:list --json).
  3. Contract  - live requests against the running API (one or more per
                 operation, success and error cases); the status code must be
                 documented and the body must validate against its schema.

    python tools/openapi-check.py [--base http://127.0.0.1:8017/api/v1]
Exit code 1 if any check fails. Tokens and secrets are never printed.
"""
import hashlib
import hmac
import json
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SPEC = yaml.safe_load((ROOT / 'docs' / 'openapi.yaml').read_text(encoding='utf8'))
BASE = sys.argv[sys.argv.index('--base') + 1] if '--base' in sys.argv else 'http://127.0.0.1:8017/api/v1'
PASSWORD = 'Demo-Pass-2026!'  # lab password of the fictional seed accounts
failures = []


def ref(r):
    node = SPEC
    for part in r.lstrip('#/').split('/'):
        node = node[part]
    return node


# ---- 1. lint ---------------------------------------------------------------------------
print('## 1. Lint')
ops, op_ids = {}, set()
refs = re.findall(r"\$ref: '([^']+)'", (ROOT / 'docs' / 'openapi.yaml').read_text(encoding='utf8'))
for r in set(refs):
    try:
        ref(r)
    except KeyError:
        failures.append(f'unresolved $ref {r}')
for path, item in SPEC['paths'].items():
    shared = item.get('parameters', [])
    for method, op in item.items():
        if method == 'parameters':
            continue
        key = f'{method.upper()} {path}'
        ops[key] = op
        if op.get('operationId') in op_ids:
            failures.append(f'duplicate operationId {op.get("operationId")}')
        op_ids.add(op.get('operationId'))
        for need in ('operationId', 'summary', 'tags', 'responses'):
            if not op.get(need):
                failures.append(f'{key}: missing {need}')
        params = [ref(p['$ref']) if '$ref' in p else p for p in shared + op.get('parameters', [])]
        for name in re.findall(r'{(\w+)}', path):
            if not any(p['in'] == 'path' and p['name'] == name for p in params):
                failures.append(f'{key}: path parameter {name} not declared')
print(f'openapi {SPEC["openapi"]}, {len(SPEC["paths"])} paths, {len(ops)} operations, {len(set(refs))} distinct $refs, '
      f'{len(SPEC["components"]["schemas"])} schemas; problems: {len(failures)}')

# ---- 2. coverage -----------------------------------------------------------------------
print('\n## 2. Route coverage (php artisan route:list --path=api --json)')
routes = json.loads(subprocess.run('php artisan route:list --path=api --json', cwd=ROOT / 'backend', shell=True,
                                   capture_output=True, text=True).stdout)
laravel = set()
for r in routes:
    path = '/' + r['uri'].removeprefix('api/v1/').removeprefix('api/v1')
    for m in r['method'].split('|'):
        if m != 'HEAD':
            laravel.add(f'{m} {path}')
missing_doc = sorted(laravel - set(ops))
missing_route = sorted(set(ops) - laravel)
print(f'Laravel routes: {len(laravel)}, documented operations: {len(ops)}')
print(f'undocumented routes: {missing_doc or "none"}')
print(f'documented but not implemented: {missing_route or "none"}')
failures += [f'undocumented route {x}' for x in missing_doc] + [f'not implemented {x}' for x in missing_route]


# ---- 3. contract -------------------------------------------------------------------------
def validate(schema, value, where='$'):
    """Small JSON Schema subset validator (type, required, properties, items, enum,
    const, pattern, min/maxLength, minimum, $ref, allOf, oneOf, additionalProperties)."""
    errs = []
    if '$ref' in schema:
        return validate(ref(schema['$ref']), value, where)
    for sub in schema.get('allOf', []):
        errs += validate(sub, value, where)
    if 'oneOf' in schema:
        if not any(not validate(s, value, where) for s in schema['oneOf']):
            errs.append(f'{where}: matches none of oneOf')
        return errs
    t = schema.get('type')
    if t:
        types = t if isinstance(t, list) else [t]
        ok = any({'string': isinstance(value, str), 'integer': isinstance(value, int) and not isinstance(value, bool),
                  'number': isinstance(value, (int, float)) and not isinstance(value, bool), 'boolean': isinstance(value, bool),
                  'object': isinstance(value, dict), 'array': isinstance(value, list), 'null': value is None}[x] for x in types)
        if not ok:
            return [f'{where}: expected {t}, got {type(value).__name__}']
    if 'const' in schema and value != schema['const']:
        errs.append(f'{where}: expected {schema["const"]!r}')
    if 'enum' in schema and value not in schema['enum']:
        errs.append(f'{where}: {value!r} not in enum')
    if isinstance(value, str):
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            errs.append(f'{where}: does not match pattern')
        if len(value) < schema.get('minLength', 0) or len(value) > schema.get('maxLength', 10 ** 9):
            errs.append(f'{where}: length out of range')
    if isinstance(value, dict):
        for req in schema.get('required', []):
            if req not in value:
                errs.append(f'{where}: missing required {req}')
        props = schema.get('properties', {})
        for k, v in value.items():
            if k in props:
                errs += validate(props[k], v, f'{where}.{k}')
            elif isinstance(schema.get('additionalProperties'), dict):
                errs += validate(schema['additionalProperties'], v, f'{where}.{k}')
    if isinstance(value, list) and 'items' in schema:
        for i, v in enumerate(value[:25]):
            errs += validate(schema['items'], v, f'{where}[{i}]')
    return errs


def call(method, path, token=None, body=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        'Accept': 'application/json', 'Content-Type': 'application/json',
        **({'Authorization': f'Bearer {token}'} if token else {}), **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return res.status, json.loads(res.read() or b'null')
    except urllib.error.HTTPError as e:
        text = e.read()
        try:
            return e.code, json.loads(text or b'null')
        except ValueError:
            return e.code, None


def schema_for(op_key, status):
    resp = ops[op_key]['responses'].get(str(status))
    if resp is None:
        return None, False
    if '$ref' in resp:
        resp = ref(resp['$ref'])
    return resp.get('content', {}).get('application/json', {}).get('schema'), True


rows = []


def check(op_key, label, status, body):
    schema, documented = schema_for(op_key, status)
    errs = [] if not documented or schema is None else validate(schema, body)
    ok = documented and not errs
    rows.append((op_key, label, status, documented, 'n/a' if schema is None else ('valid' if not errs else '; '.join(errs[:2]))))
    if not ok:
        failures.append(f'{op_key} [{label}] HTTP {status}: ' + ('undocumented status' if not documented else '; '.join(errs[:3])))


print('\n## 3. Live contract tests against', BASE)
tok = {}
for email in ('student@example.test', 'employee@example.test', 'agent.network@example.test', 'supervisor@example.test'):
    s, b = call('POST', '/auth/login', body={'email': email, 'password': PASSWORD})
    check('POST /auth/login', f'valid ({email.split("@")[0]})', s, b)
    tok[email.split('@')[0].split('.')[0]] = b.get('token')
st, emp, ag, sup = tok['student'], tok['employee'], tok['agent'], tok['supervisor']

s, b = call('POST', '/auth/login', body={'email': 'student@example.test', 'password': 'wrong-password'}); check('POST /auth/login', 'wrong password', s, b)
s, b = call('POST', '/auth/login', body={'email': 'not-an-email'}); check('POST /auth/login', 'invalid body', s, b)
s, b = call('GET', '/health'); check('GET /health', 'ready', s, b)
s, b = call('GET', '/health/live'); check('GET /health/live', 'alive', s, b)
s, b = call('GET', '/auth/me', st); check('GET /auth/me', 'signed in', s, b)
s, b = call('GET', '/auth/me', 'hdr_1|forgedforgedforgedforged'); check('GET /auth/me', 'forged token', s, b)

key = 'contract-' + secrets.token_hex(8)
new = {'category': 'network', 'priority': 'high', 'subject': 'Contract test: VPN drops', 'description': 'VPN disconnects every ten minutes in Lab 2.'}
s, b = call('POST', '/tickets', st, new, {'Idempotency-Key': key}); check('POST /tickets', 'created', s, b)
tid = b['data']['id']
s, b = call('POST', '/tickets', st, new, {'Idempotency-Key': key}); check('POST /tickets', 'idempotent replay', s, b)
s, b = call('POST', '/tickets', st, {**new, 'subject': 'Different body'}, {'Idempotency-Key': key}); check('POST /tickets', 'key reused, other body', s, b)
s, b = call('POST', '/tickets', st, {'category': 'bogus', 'subject': 'x'}); check('POST /tickets', 'invalid', s, b)
s, b = call('POST', '/tickets', ag, new); check('POST /tickets', 'agent forbidden', s, b)
s, b = call('GET', '/tickets', st); check('GET /tickets', 'own list', s, b)
s, b = call('GET', '/tickets?q=Contract', sup); check('GET /tickets', 'search q', s, b)
s, b = call('GET', '/tickets?status=bogus', sup); check('GET /tickets', 'bad status', s, b)
s, b = call('GET', f'/tickets/{tid}', st); check('GET /tickets/{ticket}', 'owner', s, b)
s, b = call('GET', f'/tickets/{tid}', emp); check('GET /tickets/{ticket}', 'other requester', s, b)
agent_id = b if False else None
s, b = call('POST', f'/tickets/{tid}/transition', ag, {'status': 'in_progress'}); check('POST /tickets/{ticket}/transition', 'start', s, b)
s, b = call('POST', f'/tickets/{tid}/transition', ag, {'status': 'resolved'}); check('POST /tickets/{ticket}/transition', 'resolve without note', s, b)
s, b = call('POST', f'/tickets/{tid}/transition', ag, {'status': 'resolved', 'note': 'Reset the VPN profile.'}); check('POST /tickets/{ticket}/transition', 'resolve', s, b)
s, b = call('POST', f'/tickets/{tid}/transition', ag, {'status': 'resolved', 'note': 'again'}); check('POST /tickets/{ticket}/transition', 'wrong state', s, b)
s, b = call('POST', f'/tickets/{tid}/confirm', emp, {'accepted': True}); check('POST /tickets/{ticket}/confirm', 'not owner', s, b)
s, b = call('POST', f'/tickets/{tid}/confirm', st, {'accepted': False}); check('POST /tickets/{ticket}/confirm', 'reject without note', s, b)
s, b = call('POST', f'/tickets/{tid}/confirm', st, {'accepted': True}); check('POST /tickets/{ticket}/confirm', 'accept', s, b)
s, b = call('GET', '/agents', sup); check('GET /agents', 'supervisor', s, b)
agent_ids = [a['id'] for a in b['data']]
s, b = call('GET', '/agents', st); check('GET /agents', 'requester', s, b)
s, b = call('POST', f'/tickets/{tid}/assign', sup, {'agent_id': agent_ids[0]}); check('POST /tickets/{ticket}/assign', 'closed ticket', s, b)
s, b = call('POST', '/tickets/2/assign', sup, {'agent_id': agent_ids[-1]}); check('POST /tickets/{ticket}/assign', 'reassign', s, b)
s, b = call('POST', '/tickets/2/assign', sup, {'agent_id': 999999}); check('POST /tickets/{ticket}/assign', 'unknown agent', s, b)
s, b = call('GET', '/ops/metrics', sup); check('GET /ops/metrics', 'supervisor', s, b)
s, b = call('GET', '/ops/metrics', ag); check('GET /ops/metrics', 'agent', s, b)
s, b = call('POST', '/ops/jobs/sla-scan', sup); check('POST /ops/jobs/{job}', 'sla-scan', s, b)
s, b = call('POST', '/ops/jobs/daily-summary', sup); check('POST /ops/jobs/{job}', 'daily-summary', s, b)
s, b = call('POST', '/ops/jobs/unknown', sup); check('POST /ops/jobs/{job}', 'unknown job', s, b)
s, b = call('GET', '/ops/jobs', sup); check('GET /ops/jobs', 'supervisor', s, b)
s, b = call('GET', '/ops/summary', sup); check('GET /ops/summary', 'latest', s, b)
s, b = call('GET', '/ops/notifications', sup); check('GET /ops/notifications', 'all', s, b)
mid = b['data'][0]['id']
s, b = call('GET', '/ops/notifications?status=nope', sup); check('GET /ops/notifications', 'bad status', s, b)
s, b = call('POST', f'/ops/notifications/{mid}/retry', sup); check('POST /ops/notifications/{message}/retry', 'not dead letter', s, b)
s, b = call('POST', f'/ops/notifications/{mid}/dismiss', sup, {'note': 'x'}); check('POST /ops/notifications/{message}/dismiss', 'short note', s, b)
s, b = call('POST', f'/ops/notifications/{mid}/dismiss', sup, {'note': 'Contract test, not a dead letter'}); check('POST /ops/notifications/{message}/dismiss', 'not dead letter', s, b)
s, b = call('POST', '/ops/notifications/999999/retry', sup); check('POST /ops/notifications/{message}/retry', 'missing', s, b)

env = (ROOT / 'backend' / '.env').read_text(encoding='utf8')
key_id, secret = re.search(r'^INTEGRATION_HMAC_KEYS=([^:\s]+):(\S+)', env, re.M).groups()
for label, email, tamper in (('signed', 'employee@example.test', False), ('tampered', 'employee@example.test', True),
                             ('unregistered sender', 'nobody@example.test', False)):
    body = json.dumps({'requester_email': email, 'category': 'hardware', 'subject': 'Gateway contract test',
                       'description': 'Mouse not working in Room 101 since Monday.'}).encode()
    ts, nonce = str(int(time.time())), secrets.token_hex(16)
    sig = hmac.new(secret.encode(), f'{ts}.{nonce}.'.encode() + body, hashlib.sha256).hexdigest()
    s, b = call('POST', '/integrations/email-gateway/tickets', headers={'X-Key-Id': key_id, 'X-Timestamp': ts, 'X-Nonce': nonce, 'X-Signature': sig},
                raw=body.replace(b'101', b'102') if tamper else body)
    check('POST /integrations/email-gateway/tickets', label, s, b)
for t in (st, emp, ag, sup):
    s, b = call('POST', '/auth/logout', t)
check('POST /auth/logout', 'sign out', s, b)
s, b = call('GET', '/auth/me', sup); check('GET /auth/me', 'after logout', s, b)

covered = {r[0] for r in rows}
print(f'{"operation":<46} {"case":<26} {"HTTP":>4}  documented  schema')
for op_key, label, status, documented, verdict in rows:
    print(f'{op_key:<46} {label:<26} {status:>4}  {"yes" if documented else "NO":<10}  {verdict}')
print(f'\n{len(rows)} requests, {len(covered)}/{len(ops)} operations exercised, '
      f'{sum(1 for r in rows if r[3] and r[4] in ("valid", "n/a"))} conform')
print(f'operations not exercised: {sorted(set(ops) - covered) or "none"}')

print('\n## Result')
if failures:
    print(f'FAILED ({len(failures)}):')
    for f in failures:
        print(' -', f)
    sys.exit(1)
print('PASSED: spec is well-formed, matches every route, and every observed response conforms.')
