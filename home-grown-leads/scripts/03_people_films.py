"""Birthplaces of billed actors, and film metadata, from Wikidata (matched on IMDb IDs).

Inputs (work dir): films.csv, billed_cast.csv, themed_wd.csv / themed_wp.csv; plus the DLu Oscar file.
Outputs (work dir): people.csv, film_meta.csv
Usage: python3 03_people_films.py <work dir> <oscars.tsv>
"""
import csv, os, sys
from wd import sparql, qid, batched, resolve_places

work, oscars = sys.argv[1], sys.argv[2]
films = {r['tconst']: r for r in csv.DictReader(open(os.path.join(work, 'films.csv')))}
themed = set()
for name in ('themed_wd.csv', 'themed_wp.csv'):
    if os.path.exists(os.path.join(work, name)):
        themed |= {r['tconst'] for r in csv.DictReader(open(os.path.join(work, name)))}
# Films that can enter any version of the sample: >=25k votes, or themed (so the sheet can show
# the ones just below the threshold too).
keep = {t for t, f in films.items() if int(f['votes']) >= 25000 or t in themed}
cast = [r for r in csv.DictReader(open(os.path.join(work, 'billed_cast.csv'))) if r['tconst'] in keep]
people = sorted({r['nconst'] for r in cast})
print('films kept', len(keep), 'people', len(people))

# --- people: birthplace, then which target country (if any) it lies in -------------------
pob = {}
for b in batched(people, 250):
    for r in sparql(f'''SELECT ?imdb ?pob ?pobLabel ?ctryLabel WHERE {{ VALUES ?imdb {{ {' '.join('"'+n+'"' for n in b)} }}
        ?p wdt:P345 ?imdb . OPTIONAL {{ ?p wdt:P19 ?pob . OPTIONAL {{ ?pob wdt:P17 ?ctry }} }}
        SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}'''):
        e = pob.setdefault(r['imdb'], {'pob_qid': '', 'pob': '', 'pob_country': ''})
        if r.get('pob') and not e['pob_qid']:
            e.update(pob_qid=qid(r['pob']), pob=r.get('pobLabel', ''), pob_country=r.get('ctryLabel', ''))
places = {e['pob_qid'] for e in pob.values() if e['pob_qid']}
region = resolve_places(places)
with open(os.path.join(work, 'people.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['nconst', 'in_wikidata', 'birthplace', 'birth_country', 'birth_region'])
    for n in people:
        e = pob.get(n)
        reg = sorted(region.get(e['pob_qid'], ())) if e else []
        w.writerow([n, 'yes' if e else 'no', e['pob'] if e else '', e['pob_country'] if e else '', '; '.join(reg)])
print('people in wikidata', len(pob), 'with birthplace', sum(1 for e in pob.values() if e['pob_qid']))

# --- films: country of origin, original language ------------------------------------------
meta = {}
for b in batched(sorted(keep), 300):
    for r in sparql(f'''SELECT ?imdb ?coLabel ?langLabel WHERE {{ VALUES ?imdb {{ {' '.join('"'+t+'"' for t in b)} }}
        ?f wdt:P345 ?imdb . OPTIONAL {{ ?f wdt:P495 ?co }} OPTIONAL {{ ?f wdt:P364 ?lang }}
        SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}'''):
        e = meta.setdefault(r['imdb'], {'countries': set(), 'languages': set()})
        if r.get('coLabel'): e['countries'].add(r['coLabel'])
        if r.get('langLabel'): e['languages'].add(r['langLabel'])

noms = {}
for r in csv.DictReader(open(oscars), delimiter='\t'):
    for t in r['FilmId'].split('|'):
        if t.startswith('tt'):
            noms[t] = noms.get(t, 0) + 1
with open(os.path.join(work, 'film_meta.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['tconst', 'origin_countries', 'original_languages', 'oscar_nominations'])
    for t in sorted(keep):
        e = meta.get(t, {'countries': set(), 'languages': set()})
        w.writerow([t, '; '.join(sorted(e['countries'])), '; '.join(sorted(e['languages'])), noms.get(t, 0)])
print('films with wikidata meta', len(meta))
