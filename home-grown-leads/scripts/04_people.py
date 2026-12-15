"""Where was each billed actor born?

Primary: Wikidata place of birth (P19), matched on the IMDb ID that TMDb gives for the person,
placed in a study country by wd.resolve_places (administrative containment only).
Fallback, only where Wikidata has no birthplace: TMDb's free-text place_of_birth, matched on
its country words ("Scotland", "Wales", "Northern Ireland", "Ireland", "England", "Australia").
A birthplace given only as "UK" cannot be placed in a constituent country and stays unknown.

Usage: python3 04_people.py <work dir>      Output (work dir): people.csv
"""
import csv, os, re, sys
from wd import sparql, qid, batched, resolve_places

work = sys.argv[1]
tp = list(csv.DictReader(open(os.path.join(work, 'tmdb_people.csv'))))
imdb_ids = sorted({p['imdb_id'] for p in tp if p['imdb_id'].startswith('nm')})
print('people', len(tp), 'with IMDb id', len(imdb_ids), flush=True)

pob = {}
for b in batched(imdb_ids, 250):
    for r in sparql(f'''SELECT ?imdb ?pob ?pobLabel ?ctryLabel WHERE {{ VALUES ?imdb {{ {' '.join('"'+n+'"' for n in b)} }}
        ?p wdt:P345 ?imdb ; wdt:P19 ?pob . OPTIONAL {{ ?pob wdt:P17 ?ctry }}
        SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}'''):
        pob.setdefault(r['imdb'], {'qid': qid(r['pob']), 'place': r.get('pobLabel', ''), 'country': r.get('ctryLabel', '')})
region = resolve_places({e['qid'] for e in pob.values()})


def from_text(s):
    s = s.lower()
    if 'australia' in s or 'new south wales' in s:
        return 'Australia'
    if 'northern ireland' in s or re.search(r'\bireland\b', s):
        return 'Ireland'
    for c in ('scotland', 'wales', 'england'):
        if re.search(r'\b' + c + r'\b', s):
            return c.title()
    return ''


rows = []
for p in tp:
    e = pob.get(p['imdb_id'])
    if e:
        rows.append([p['tmdb_person'], p['imdb_id'], e['place'], e['country'], '; '.join(sorted(region.get(e['qid'], ()))),
                     'Wikidata'])
    elif p['tmdb_place_of_birth']:
        rows.append([p['tmdb_person'], p['imdb_id'], p['tmdb_place_of_birth'], '', from_text(p['tmdb_place_of_birth']),
                     'TMDb text'])
    else:
        rows.append([p['tmdb_person'], p['imdb_id'], '', '', '', ''])
with open(os.path.join(work, 'people.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['tmdb_person', 'imdb_id', 'birthplace', 'birth_country', 'birth_region', 'birthplace_source'])
    w.writerows(rows)
print('birthplaces: Wikidata', sum(r[5] == 'Wikidata' for r in rows), 'TMDb text', sum(r[5] == 'TMDb text' for r in rows),
      'unknown', sum(r[5] == '' for r in rows))
