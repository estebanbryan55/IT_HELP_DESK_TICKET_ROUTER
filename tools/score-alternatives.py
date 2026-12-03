"""Week 17 Activity 2: weighted scoring of the architecture alternatives and a
sensitivity test (does the recommendation survive reasonable weight changes?).

    python tools/score-alternatives.py > evidence/06-architecture-scoring.txt
Scores 1 (poor) .. 5 (best) for this partner's bounded context; the reasons for
every score are in docs/architecture-alternatives.md.
"""
import itertools

CRITERIA = {  # weight (sums to 100)
    'Complexity (lower is better)': 15,
    'Reliability': 15,
    'Security': 15,
    'Cost': 10,
    'Skills fit (office IT staff)': 15,
    'Change impact / extensibility': 10,
    'Data ownership': 10,
    'Supportability': 10,
}
ALTS = {
    'A  Laravel monolith + Flutter Web + scheduler/outbox (current)': [4, 4, 4, 5, 4, 3, 5, 4],
    'B  Laravel API + Redis queue workers + separate notification service': [2, 5, 4, 3, 2, 5, 5, 3],
    'C  Hosted SaaS help desk configured for the office': [5, 4, 3, 2, 5, 2, 1, 4],
}
names = list(CRITERIA)


def totals(weights):
    return {a: sum(w * s for w, s in zip(weights, scores)) / 100 for a, scores in ALTS.items()}


base = list(CRITERIA.values())
print('# Architecture alternatives: weighted scoring (1-5 per criterion)')
print()
print(f'{"criterion":<34}{"weight":>7}' + ''.join(f'{a.split()[0]:>6}' for a in ALTS))
for i, c in enumerate(names):
    print(f'{c:<34}{base[i]:>7}' + ''.join(f'{ALTS[a][i]:>6}' for a in ALTS))
t = totals(base)
print(f'{"weighted total":<34}{100:>7}' + ''.join(f'{t[a]:>6.2f}' for a in ALTS))
print()
for a in ALTS:
    print(f'  {a}: {t[a]:.2f}')
best = max(t, key=t.get)
print(f'\nRecommended with base weights: {best.split()[0]}')

# Sensitivity 1: move 10 points from each criterion to each other criterion.
flips = []
for i, j in itertools.permutations(range(len(names)), 2):
    w = base.copy()
    move = min(10, w[i])
    w[i] -= move
    w[j] += move
    tt = totals(w)
    win = max(tt, key=tt.get)
    if win != best:
        flips.append((names[i], names[j], win.split()[0], tt))
print(f'\n## Sensitivity 1: shift 10 weight points between any two criteria ({len(names) * (len(names) - 1)} cases)')
print(f'cases where the recommendation changes: {len(flips)}')
for f, to, win, tt in flips:
    print(f'  {f} -> {to}: winner {win} ' + ', '.join(f'{k.split()[0]}={v:.2f}' for k, v in tt.items()))

# Sensitivity 2: stakeholder priority profiles.
profiles = {
    'Cost-first office': {'Cost': 30},
    'Growth (campus-wide in 2 years)': {'Change impact / extensibility': 25, 'Reliability': 25},
    'Data-protection-first': {'Data ownership': 25, 'Security': 25},
    'Minimal IT staff': {'Skills fit (office IT staff)': 30, 'Complexity (lower is better)': 25},
}
print('\n## Sensitivity 2: stakeholder priority profiles (other weights scaled to keep 100)')
for pname, override in profiles.items():
    fixed = sum(override.values())
    rest = [c for c in names if c not in override]
    rest_total = sum(CRITERIA[c] for c in rest)
    w = [override.get(c, CRITERIA[c] * (100 - fixed) / rest_total) for c in names]
    tt = totals(w)
    win = max(tt, key=tt.get)
    print(f'  {pname:<34} winner {win.split()[0]}   ' + ', '.join(f'{k.split()[0]}={v:.2f}' for k, v in tt.items()))

# Sensitivity 3: score uncertainty: every score of A one point lower, then B and C one point higher.
print('\n## Sensitivity 3: score uncertainty')
for label, adj in (('A every score -1', {'A': -1}), ('B and C every score +1', {'B': 1, 'C': 1}), ('A -1 and B +1', {'A': -1, 'B': 1})):
    saved = {a: s[:] for a, s in ALTS.items()}
    for a in ALTS:
        k = a.split()[0]
        if k in adj:
            ALTS[a] = [max(1, min(5, s + adj[k])) for s in ALTS[a]]
    tt = totals(base)
    print(f'  {label:<26} winner {max(tt, key=tt.get).split()[0]}   ' + ', '.join(f'{k.split()[0]}={v:.2f}' for k, v in tt.items()))
    ALTS.update(saved)
