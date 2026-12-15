"""Small helpers for Wikidata SPARQL and the Wikipedia API, with on-disk caching."""
import json, os, time, hashlib, urllib.request, urllib.parse

UA = {'User-Agent': 'film-research-script/1.0 (econ chart research)'}
CACHE = os.environ.get('FILM_CACHE', os.path.join(os.path.dirname(__file__), '..', 'cache'))
os.makedirs(CACHE, exist_ok=True)


def _get(url, data=None, timeout=300):
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as e:  # timeouts and 429/5xx from public endpoints
            if attempt == 5:
                raise
            wait = 5 * (attempt + 1)
            ra = getattr(e, 'headers', None) and e.headers.get('Retry-After')
            if ra and ra.isdigit():
                wait = max(wait, int(ra) + 1)
            time.sleep(wait)


def sparql(query, cache=True):
    key = os.path.join(CACHE, 'sparql-' + hashlib.sha1(query.encode()).hexdigest() + '.json')
    if cache and os.path.exists(key):
        return json.load(open(key))
    body = urllib.parse.urlencode({'query': query, 'format': 'json'}).encode()
    raw = _get('https://query.wikidata.org/sparql', data=body)
    rows = [{k: v['value'] for k, v in b.items()} for b in json.loads(raw)['results']['bindings']]
    json.dump(rows, open(key, 'w'))
    time.sleep(2)
    return rows


def qid(uri):
    return uri.rsplit('/', 1)[-1]


def batched(seq, n):
    seq = list(seq)
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def wiki_api(params):
    params = dict(params, format='json', formatversion='2')
    key = os.path.join(CACHE, 'wiki-' + hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest() + '.json')
    if os.path.exists(key):
        return json.load(open(key))
    out = json.loads(_get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(params)))
    json.dump(out, open(key, 'w'))
    time.sleep(6.0)  # stay well inside Wikipedia's anonymous rate limit
    return out


TARGETS = {'Q22': 'Scotland', 'Q25': 'Wales', 'Q21': 'England', 'Q26': 'Ireland', 'Q27': 'Ireland',
           'Q22890': 'Ireland', 'Q408': 'Australia',
           # historical states, which Wikidata keeps as separate items from the modern countries
           'Q230791': 'Scotland',            # Kingdom of Scotland
           'Q179876': 'England',             # Kingdom of England
           'Q1483510': 'Wales', 'Q816814': 'Wales',   # Principality of Wales, Kingdom of Gwynedd
           'Q215530': 'Ireland', 'Q844250': 'Ireland', 'Q31747': 'Ireland',  # Kingdom/Lordship of Ireland, Irish Free State
           'Q18348382': 'Australia'}         # Colony of New South Wales


def resolve_places(places):
    """place QID -> set of study countries it lies in.

    Only administrative containment counts: the place itself, anything it is
    located in (P131, followed upward), or its country (P17). 'Part of' and
    'location' links are deliberately not followed: they wander (World War II
    lists Australia as a location; chains of 'part of' link London to Ireland).
    Ireland is the island: Republic of Ireland (Q27) or Northern Ireland (Q26).
    """
    res = {}
    vals = ' '.join('wd:' + t for t in TARGETS)
    for b in batched(sorted(places), 200):
        rows = sparql(f'''SELECT ?loc ?t WHERE {{ VALUES ?loc {{ {' '.join('wd:'+p for p in b)} }}
            VALUES ?t {{ {vals} }} {{ ?loc wdt:P131* ?t }} UNION {{ ?loc wdt:P17 ?t }} }}''')
        for r in rows:
            res.setdefault(qid(r['loc']), set()).add(TARGETS[qid(r['t'])])
    return res
