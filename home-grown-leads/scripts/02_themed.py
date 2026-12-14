"""Which films are about each country? Three independent, mechanical sources.

  wd_setting   Wikidata narrative location (P840) is in the country
  wd_subject   Wikidata main subject (P921) is in the country, or is a person born there
  wp_category  Wikipedia "Films set in <country>" category or its "Films set in ..." subcategories

"In the country" means the place is the country, is located in it (P131, chained), or has it
as its country (P17); see wd.resolve_places.
Ireland means the island of Ireland (Republic plus Northern Ireland).

Usage: python3 02_themed.py <out dir> [wd|wp|all]
Writes themed_wd.csv and/or themed_wp.csv; later steps read both.
"""
import csv, os, sys
from wd import sparql, qid, batched, wiki_api, resolve_places

out = sys.argv[1]
PART = sys.argv[2] if len(sys.argv) > 2 else 'all'
WP_ROOTS = {'Scotland': ['Films set in Scotland'], 'Wales': ['Films set in Wales'],
            'England': ['Films set in England'], 'Australia': ['Films set in Australia'],
            'Ireland': ['Films set in Ireland', 'Films set in Northern Ireland']}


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


def category_pages(root, depth=3):
    seen, frontier, qids = set(), ['Category:' + root], {}
    for _ in range(depth + 1):
        nxt = []
        for cat in frontier:
            if cat in seen:
                continue
            seen.add(cat)
            cont = {}
            while True:
                d = wiki_api(dict(action='query', generator='categorymembers', gcmtitle=cat, gcmlimit='500',
                                  gcmtype='page|subcat', prop='pageprops', ppprop='wikibase_item', **cont))
                for p in d.get('query', {}).get('pages', []):
                    if p['ns'] == 14:
                        if p['title'].startswith('Category:Films set in'):
                            nxt.append(p['title'])
                    elif p['ns'] == 0 and p.get('pageprops', {}).get('wikibase_item'):
                        qids[p['pageprops']['wikibase_item']] = cat.replace('Category:', '')
                if 'continue' not in d:
                    break
                cont = {'gcmcontinue': d['continue']['gcmcontinue']}
        frontier = nxt
    return qids


def wikipedia_part():
    hits = []
    for country, roots in WP_ROOTS.items():
        q2cat = {}
        for root in roots:
            q2cat.update(category_pages(root))
        n = 0
        for b in batched(q2cat, 300):
            for r in sparql(f'''SELECT ?f ?imdb WHERE {{ VALUES ?f {{ {' '.join('wd:'+q for q in b)} }} ?f wdt:P345 ?imdb }}'''):
                hits.append((r['imdb'], country, 'wp_category', q2cat[qid(r['f'])])); n += 1
        print(country, 'wikipedia pages', len(q2cat), 'with imdb', n, flush=True)
    return hits


def write(name, hits):
    hits = sorted({h for h in hits if h[0].startswith('tt')})
    with open(os.path.join(out, name), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['tconst', 'country', 'source', 'detail'])
        w.writerows(hits)
    print(name, len(hits), flush=True)


if PART in ('wd', 'all'):
    write('themed_wd.csv', wikidata_part())
if PART in ('wp', 'all'):
    write('themed_wp.csv', wikipedia_part())
