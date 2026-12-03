"""Week 16: turns a raw laravel.log captured during a run into a short,
reviewable summary (counts per level/event and a few truncated examples).
SQL bindings and stack traces are cut off; absolute paths are shortened.

    python tools/summarize-log.py evidence/perf/envB-before-laravel-log.raw > evidence/perf/envB-before-log-summary.txt
"""
import collections
import re
import sys

path = sys.argv[1]
entries = []
for line in open(path, encoding='utf8', errors='replace'):
    m = re.match(r'^\[(\S+ \S+)\] (\w+)\.(\w+): (.*)', line)
    if m:
        entries.append((m.group(1), m.group(3), m.group(4)))


def key(msg):
    msg = re.sub(r'[A-Z]:[\\/][^ ,)"]*', '<path>', msg)
    if 'database is locked' in msg:
        sql = re.search(r'SQL: (\w+ \w* ?"?\w+"?)', msg)
        return 'SQLSTATE database is locked :: ' + (sql.group(1) if sql else '?')
    return re.split(r'[ {]', msg, maxsplit=1)[0][:80]


def clean(msg):
    msg = re.sub(r'[A-Z]:[\\/][^ ,)"]*', '<path>', msg)
    msg = re.sub(r'\(Connection: sqlite.*?SQL: ', '(SQL: ', msg)
    msg = re.sub(r'update "cache" set .*', 'update "cache" set <values omitted>', msg)
    msg = re.sub(r'insert into "tickets" .*', 'insert into "tickets" <values omitted>', msg)
    return msg[:220]


print(f'# Log summary of {path.split("/")[-1]}  ({len(entries)} entries)')
if entries:
    print(f'# from {entries[0][0]} to {entries[-1][0]} (UTC)')
print()
by_level = collections.Counter(e[1] for e in entries)
print('## Entries per level')
for level, n in by_level.most_common():
    print(f'  {level:<8} {n}')
print()
print('## WARNING/ERROR entries by kind')
kinds = collections.Counter((e[1], key(e[2])) for e in entries if e[1] in ('WARNING', 'ERROR', 'CRITICAL'))
for (level, k), n in kinds.most_common(15):
    print(f'  {n:>6}  {level:<7} {k}')
print()
print('## INFO events (top 12)')
info = collections.Counter(key(e[2]) for e in entries if e[1] == 'INFO')
for k, n in info.most_common(12):
    print(f'  {n:>6}  {k}')
print()
print('## First example of each WARNING/ERROR kind (truncated)')
seen = set()
for ts, level, msg in entries:
    if level in ('WARNING', 'ERROR', 'CRITICAL') and key(msg) not in seen:
        seen.add(key(msg))
        print(f'  [{ts}] {level}: {clean(msg)}')
        if len(seen) >= 10:
            break
