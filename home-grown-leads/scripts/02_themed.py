"""Which films are about each country? Mechanical sources from Wikidata.

  wd_setting   the film's narrative location (P840) is in the country; setting_shares.csv gives the
               share of all the film's listed settings that are in each country
  wd_subject   the film's main subject (P921) is a person born in the country, or a place or event
               located only in it

"In the country" means the place is the country, is located in it (P131, chained), or has it
as its country (P17); see wd.resolve_places. Ireland means the island of Ireland.
Wikipedia's "Films set in ..." categories were tried and dropped: they are rate-limited from
this environment and, like P840, include films with a single scene in a place.

Usage: python3 02_themed.py <out dir>   writes themed_wd.csv and setting_shares.csv
"""
import csv, os, sys
from wd import sparql, qid, batched, resolve_places

out = sys.argv[1]
COUNTRIES = ['Scotland', 'Wales', 'Ireland', 'England', 'Australia']

def wikidata_part():
    hits = []
    # A. narrative location
    rows = sparql('''SELECT ?imdb ?loc ?locLabel WHERE { ?f wdt:P31 wd:Q11424 ; wdt:P345 ?imdb ; wdt:P840 ?loc .
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }''')
    print('setting rows', len(rows), flush=True)
    where = resolve_places({qid(r['loc']) for r in rows})
    for r in rows:
        for c in where.get(qid(r['loc']), ()):
            hits.append((r['imdb'], c, 'wd_setting', r.get('locLabel', '')))
    # Share of each film's listed settings that lie in each country. A film with one
    # Edinburgh scene among six settings scores 1/6 for Scotland; Trainspotting scores high.
    locs = {}
    for r in rows:
        locs.setdefault(r['imdb'], set()).add(qid(r['loc']))
    with open(os.path.join(out, 'setting_shares.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['tconst', 'n_settings'] + COUNTRIES)
        for t, L in sorted(locs.items()):
            w.writerow([t, len(L)] + [round(sum(c in where.get(l, ()) for l in L) / len(L), 3) for c in COUNTRIES])
    # B. main subject: the subject itself as a place/event, or a person's birthplace
    rows = sparql('''SELECT ?imdb ?s ?sLabel ?pob WHERE { ?f wdt:P31 wd:Q11424 ; wdt:P345 ?imdb ; wdt:P921 ?s .
      OPTIONAL { ?s wdt:P19 ?pob } SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }''')
    print('subject rows', len(rows), flush=True)
    # A subject spanning several countries (a war, a pandemic) says nothing about any one of them.
    multi = set()
    for b in batched(sorted({qid(r['s']) for r in rows if not r.get('pob')}), 300):
        for m in sparql(f'''SELECT ?s WHERE {{ VALUES ?s {{ {' '.join('wd:'+q for q in b)} }}
            ?s wdt:P17 ?c . }} GROUP BY ?s HAVING (COUNT(DISTINCT ?c) > 1)'''):
            multi.add(qid(m['s']))
    rows = [r for r in rows if r.get('pob') or qid(r['s']) not in multi]
    where = resolve_places({qid(r['pob']) if r.get('pob') else qid(r['s']) for r in rows})
    for r in rows:
        p = qid(r['pob']) if r.get('pob') else qid(r['s'])
        for c in where.get(p, ()):
            hits.append((r['imdb'], c, 'wd_subject', r.get('sLabel', '')))
    return hits


def write(name, hits):
    hits = sorted({h for h in hits if h[0].startswith('tt')})
    with open(os.path.join(out, name), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['tconst', 'country', 'source', 'detail'])
        w.writerows(hits)
    print(name, len(hits), flush=True)


write('themed_wd.csv', wikidata_part())
