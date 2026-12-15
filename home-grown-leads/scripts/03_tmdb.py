"""Cast in billing order, plus film details, from TMDb.

IMDb's principals file is not a reliable billing list (for Outlaw King it lists
Rebecca Robin but not Florence Pugh), so the lead rules use TMDb's cast order,
which follows the on-screen billing. TMDb also gives budget, revenue, production
countries, original language, keywords, and each person's IMDb ID and birthplace.

Films looked up: 25,000+ IMDb votes, or any Oscar nomination, or themed by Wikidata.
The TMDb key is injected by the environment's network proxy; no key is read here.
Usage: python3 03_tmdb.py <work dir> <oscars.tsv>
Outputs (work dir): tmdb_films.csv, tmdb_cast.csv, tmdb_people.csv
"""
import csv, json, os, sys, time, hashlib, urllib.request
from concurrent.futures import ThreadPoolExecutor

work, oscars = sys.argv[1], sys.argv[2]
CACHE = os.environ.get('FILM_CACHE', os.path.join(os.path.dirname(__file__), '..', 'cache'))
os.makedirs(CACHE, exist_ok=True)
HDR = {'Authorization': 'Bearer proxy-injected', 'Accept': 'application/json'}


def tmdb(path):
    key = os.path.join(CACHE, 'tmdb-' + hashlib.sha1(path.encode()).hexdigest() + '.json')
    if os.path.exists(key):
        return json.load(open(key))
    for attempt in range(6):
        try:
            raw = urllib.request.urlopen(urllib.request.Request('https://api.themoviedb.org/3' + path, headers=HDR),
                                         timeout=60).read()
            out = json.loads(raw)
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                out = None
                break
            time.sleep(3 * (attempt + 1))
        except Exception:
            time.sleep(3 * (attempt + 1))
    else:
        raise RuntimeError('TMDb failed: ' + path)
    json.dump(out, open(key, 'w'))
    return out


films = {r['tconst']: r for r in csv.DictReader(open(os.path.join(work, 'films.csv')))}
themed = {r['tconst'] for r in csv.DictReader(open(os.path.join(work, 'themed_wd.csv')))}
nominated = set()
for r in csv.DictReader(open(oscars), delimiter='\t'):
    nominated |= {t for t in r['FilmId'].split('|') if t.startswith('tt')}
keep = sorted(t for t, f in films.items() if int(f['votes']) >= 25000 or t in themed or t in nominated)
print('films to look up', len(keep), flush=True)


def film(t):
    found = tmdb(f'/find/{t}?external_source=imdb_id') or {}
    res = found.get('movie_results') or []
    if not res:
        return t, None
    return t, tmdb(f"/movie/{res[0]['id']}?append_to_response=credits,keywords")


with ThreadPoolExecutor(8) as ex:
    details = dict(ex.map(film, keep))
print('found on TMDb', sum(1 for d in details.values() if d), flush=True)

frows, crows, pids = [], [], set()
for t in keep:
    d = details.get(t)
    if not d:
        continue
    frows.append({'tconst': t, 'tmdb_id': d['id'], 'original_language': d.get('original_language', ''),
                  'production_countries': '; '.join(c['iso_3166_1'] for c in d.get('production_countries', [])),
                  'budget_usd': d.get('budget') or '', 'revenue_usd': d.get('revenue') or '',
                  'keywords': '; '.join(k['name'] for k in d.get('keywords', {}).get('keywords', []))})
    cast = sorted(d.get('credits', {}).get('cast', []), key=lambda c: c['order'])
    first = {}
    for c in cast:
        if c.get('gender') in (1, 2):
            first.setdefault(c['gender'], c['id'])
    for i, c in enumerate(cast, 1):
        if i <= 3 or c['id'] in first.values():
            crows.append({'tconst': t, 'bill_rank': i, 'tmdb_person': c['id'], 'name': c['name'],
                          'category': {1: 'actress', 2: 'actor'}.get(c.get('gender'), 'unknown'),
                          'character': c.get('character', ''),
                          'first_of_gender': 'Y' if first.get(c.get('gender')) == c['id'] else ''})
            pids.add(c['id'])
print('cast rows', len(crows), 'people', len(pids), flush=True)

with ThreadPoolExecutor(8) as ex:
    people = dict(zip(sorted(pids), ex.map(lambda p: tmdb(f'/person/{p}'), sorted(pids))))
prow = [{'tmdb_person': p, 'imdb_id': (d or {}).get('imdb_id') or '', 'tmdb_place_of_birth': (d or {}).get('place_of_birth') or ''}
        for p, d in people.items()]

for name, rows in (('tmdb_films.csv', frows), ('tmdb_cast.csv', crows), ('tmdb_people.csv', prow)):
    with open(os.path.join(work, name), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('done', flush=True)
