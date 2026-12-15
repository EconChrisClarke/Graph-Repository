"""Filter the IMDb non-commercial datasets down to what the study needs.

Keeps feature films (titleType 'movie', not Documentary) with at least 1,000 votes,
and for each the first three billed actors/actresses in IMDb credit order,
plus the first-billed actor and first-billed actress if they fall lower.
Usage: python3 01_imdb.py <dir with IMDb .tsv.gz files> <out dir>
"""
import csv, gzip, sys, os, json

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
csv.field_size_limit(10**9)

def rows(name):
    with gzip.open(os.path.join(src, name), 'rt', encoding='utf-8') as f:
        r = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        head = next(r)
        for row in r:
            yield dict(zip(head, row))

votes = {r['tconst']: (float(r['averageRating']), int(r['numVotes'])) for r in rows('title.ratings.tsv.gz')
         if int(r['numVotes']) >= 1000}
films = {}
for r in rows('title.basics.tsv.gz'):
    t = r['tconst']
    if t in votes and r['titleType'] == 'movie' and 'Documentary' not in r['genres']:
        films[t] = {'tconst': t, 'title': r['primaryTitle'], 'year': r['startYear'], 'genres': r['genres'],
                    'rating': votes[t][0], 'votes': votes[t][1]}
print('films with >=1000 votes:', len(films))

cast = {}
for r in rows('title.principals.tsv.gz'):
    t = r['tconst']
    if t in films and r['category'] in ('actor', 'actress'):
        cast.setdefault(t, []).append((int(r['ordering']), r['nconst'], r['category'], r['characters']))
leads = []
for t, c in cast.items():
    c.sort()
    # Billing rank among actors and actresses. Keep the top three, plus the first-billed
    # actor and first-billed actress wherever they fall.
    firsts = {next((i for i, x in enumerate(c) if x[2] == k), None) for k in ('actor', 'actress')}
    for rank, (o, n, cat, ch) in enumerate(c, 1):
        if rank > 3 and (rank - 1) not in firsts:
            continue
        chars = json.loads(ch) if ch.startswith('[') else []
        leads.append({'tconst': t, 'bill_rank': rank, 'nconst': n, 'category': cat, 'character': '; '.join(chars)})
need = {l['nconst'] for l in leads}
names = {r['nconst']: r['primaryName'] for r in rows('name.basics.tsv.gz') if r['nconst'] in need}
for l in leads:
    l['name'] = names.get(l['nconst'], '')

with open(os.path.join(out, 'films.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(next(iter(films.values())).keys())); w.writeheader(); w.writerows(films.values())
with open(os.path.join(out, 'billed_cast.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['tconst', 'bill_rank', 'nconst', 'name', 'category', 'character'])
    w.writeheader(); w.writerows(leads)
print('billed cast rows:', len(leads), 'people:', len(need))
