"""Assemble the home-grown leads spreadsheet.

Every rule is a column, so each one can be checked or changed by filtering.
Usage: python3 04_spreadsheet.py <work dir> <out.xlsx>
"""
import csv, os, sys, collections
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

work, out = sys.argv[1], sys.argv[2]
COUNTRIES = ['Scotland', 'Wales', 'Ireland', 'England', 'Australia']
MIN_VOTES = 25000


def read(name):
    p = os.path.join(work, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


films = {r['tconst']: r for r in read('films.csv')}
meta = {r['tconst']: r for r in read('film_meta.csv')}
people = {r['nconst']: r for r in read('people.csv')}
cast = collections.defaultdict(list)
for r in read('billed_cast.csv'):
    if r['tconst'] in meta:
        cast[r['tconst']].append(r)

themed = collections.defaultdict(lambda: collections.defaultdict(list))   # (tconst,country) -> source -> details
for r in read('themed_wd.csv') + read('themed_wp.csv'):
    if r['tconst'] in meta:
        themed[(r['tconst'], r['country'])][r['source']].append(r['detail'])


def film_flags(t):
    f, m = films[t], meta[t]
    langs = m['original_languages']
    english = 'yes' if 'English' in langs.split('; ') else ('unknown' if not langs else 'no')
    us = 'United States' in m['origin_countries'].split('; ')
    main = int(f['votes']) >= MIN_VOTES and english != 'no'
    return {'english': english, 'us_origin': 'yes' if us else 'no', 'oscar_noms': int(m['oscar_nominations']),
            'in_main': main, 'in_hollywood': main and us,
            'in_prestige': english != 'no' and int(m['oscar_nominations']) > 0}


def lead_rows(t):
    """Billed cast with the three lead rules marked."""
    c = sorted(cast.get(t, []), key=lambda r: int(r['bill_rank']))
    first = {}
    for r in c:
        first.setdefault(r['category'], r['nconst'])
    rows = []
    for r in c:
        p = people.get(r['nconst'], {})
        rank = int(r['bill_rank'])
        rows.append(dict(r, bill_rank=rank,
                         rule_actor_actress=first.get(r['category']) == r['nconst'],
                         rule_top_billed=rank == 1, rule_top3=rank <= 3,
                         birthplace=p.get('birthplace', ''), birth_country=p.get('birth_country', ''),
                         birth_region=p.get('birth_region', ''), known=bool(p.get('birthplace'))))
    return rows


FLAGS = {t: film_flags(t) for t in meta}
LEADS = {t: lead_rows(t) for t in meta}
RULES = [('rule_actor_actress', 'First-billed actor + first-billed actress'),
         ('rule_top_billed', 'Top-billed only'), ('rule_top3', 'Top three billed')]
VERSIONS = [('in_main', 'Main: 25,000+ IMDb votes, English-language'),
            ('in_hollywood', 'Hollywood: main sample, US among countries of origin'),
            ('in_prestige', 'Prestige: any Oscar nomination, English-language')]


def share(films_iter, rule, country):
    slots = known = home = 0
    for t in films_iter:
        for l in LEADS[t]:
            if l[rule]:
                slots += 1
                if l['known']:
                    known += 1
                    home += country in l['birth_region'].split('; ')
    return slots, known, home


wb = Workbook()
bold, head_fill = Font(bold=True), PatternFill('solid', fgColor='F2E5E7')


def sheet(ws, header, rows, widths=None):
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = bold, head_fill
    for r in rows:
        ws.append(r)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for i, h in enumerate(header, 1):
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(h, max(10, min(40, len(h) + 2)))


# --- Summary ------------------------------------------------------------------------------
ws = wb.active; ws.title = 'Summary'
rows = []
for vkey, vname in VERSIONS:
    pool = [t for t in meta if FLAGS[t][vkey]]
    for rkey, rname in RULES:
        for c in COUNTRIES:
            tf = [t for (t, cc) in themed if cc == c and FLAGS[t][vkey]]
            s, k, h = share(tf, rkey, c)
            bs, bk, bh = share(pool, rkey, c)
            pct = h / k if k else None
            base = bh / bk if bk else None
            rows.append([vname, rname, c, len(tf), s, k, h, pct, len(pool), bk, base,
                         (pct / base) if pct is not None and base else None])
sheet(ws, ['Sample', 'Lead rule', 'Country', 'Themed films', 'Lead slots', 'Leads with known birthplace',
           'Leads born in country', 'Home-grown share', 'All films in sample', 'All leads with known birthplace',
           'Baseline: share of all leads born in country', 'Ratio (themed / baseline)'], rows,
      {'Sample': 46, 'Lead rule': 38})
for row in ws.iter_rows(min_row=2):
    for i in (7, 10):
        row[i].number_format = '0.0%'
    row[11].number_format = '0.0'

# --- Films ----------------------------------------------------------------------------------
ws = wb.create_sheet('Themed films')
rows = []
for (t, c), src in sorted(themed.items(), key=lambda kv: (kv[0][1], -int(films[kv[0][0]]['votes']))):
    f, fl = films[t], FLAGS[t]
    L = [l for l in LEADS[t] if l['rule_actor_actress']]
    actor = next((l for l in L if l['category'] == 'actor'), {})
    actress = next((l for l in L if l['category'] == 'actress'), {})
    top = next((l for l in LEADS[t] if l['bill_rank'] == 1), {})
    hg = lambda l: ('' if not l or not l.get('known') else ('yes' if c in l['birth_region'].split('; ') else 'no'))
    rows.append([c, f['title'], int(f['year']) if f['year'].isdigit() else f['year'], int(f['votes']), float(f['rating']),
                 'Y' if 'wd_setting' in src else '', 'Y' if 'wd_subject' in src else '', 'Y' if 'wp_category' in src else '',
                 '; '.join(sorted(set(sum(src.values(), []))))[:200],
                 fl['english'], fl['us_origin'], meta[t]['origin_countries'], fl['oscar_noms'],
                 'Y' if fl['in_main'] else '', 'Y' if fl['in_hollywood'] else '', 'Y' if fl['in_prestige'] else '',
                 top.get('name', ''), top.get('birthplace', ''), hg(top),
                 actor.get('name', ''), actor.get('birthplace', ''), hg(actor),
                 actress.get('name', ''), actress.get('birthplace', ''), hg(actress),
                 'https://www.imdb.com/title/' + t + '/'])
sheet(ws, ['Country theme', 'Title', 'Year', 'IMDb votes', 'IMDb rating', 'Source: Wikidata setting',
           'Source: Wikidata subject', 'Source: Wikipedia category', 'Source detail', 'English-language',
           'US origin', 'Countries of origin', 'Oscar nominations', 'In main sample', 'In Hollywood sample',
           'In prestige sample', 'Top-billed', 'Top-billed born', 'Top-billed home-grown',
           'First actor', 'First actor born', 'First actor home-grown',
           'First actress', 'First actress born', 'First actress home-grown', 'IMDb link'], rows,
      {'Title': 34, 'Source detail': 30, 'Countries of origin': 26, 'Top-billed': 22, 'First actor': 22,
       'First actress': 22, 'Top-billed born': 20, 'First actor born': 20, 'First actress born': 20, 'IMDb link': 36})

# --- Leads (one row per themed film x billed person) ----------------------------------------
ws = wb.create_sheet('Leads detail')
rows = []
for (t, c) in sorted(themed, key=lambda k: (k[1], -int(films[k[0]]['votes']))):
    for l in LEADS[t]:
        rows.append([c, films[t]['title'], films[t]['year'], int(films[t]['votes']), l['bill_rank'], l['name'],
                     l['category'], l['character'], l['birthplace'], l['birth_country'], l['birth_region'],
                     ('' if not l['known'] else ('yes' if c in l['birth_region'].split('; ') else 'no')),
                     'Y' if l['rule_actor_actress'] else '', 'Y' if l['rule_top_billed'] else '',
                     'Y' if l['rule_top3'] else '', 'Y' if FLAGS[t]['in_main'] else '',
                     'Y' if FLAGS[t]['in_hollywood'] else '', 'Y' if FLAGS[t]['in_prestige'] else '',
                     'https://www.imdb.com/name/' + l['nconst'] + '/'])
sheet(ws, ['Country theme', 'Title', 'Year', 'IMDb votes', 'Billing rank', 'Name', 'Category', 'Character',
           'Birthplace', 'Birth country', 'Birth region (study)', 'Home-grown', 'Rule: first actor/actress',
           'Rule: top-billed', 'Rule: top three', 'In main sample', 'In Hollywood sample', 'In prestige sample',
           'IMDb link'], rows,
      {'Title': 34, 'Name': 22, 'Character': 24, 'Birthplace': 22, 'IMDb link': 36})

# --- Method -----------------------------------------------------------------------------------
ws = wb.create_sheet('Method')
notes = [
    'Home-grown leads in films about Scotland, Wales, Ireland, England and Australia',
    '',
    'THEMED FILMS. A film is about a country if any of these mechanical sources says so (see the Source columns):',
    '  Wikidata setting: the film\'s narrative location (P840) is the country or is located in it (P131 chain, or P17 country).',
    '  Wikidata subject: the film\'s main subject (P921) is a person born in the country, or a place/event located only in it.',
    '  Wikipedia category: the film is in "Films set in <country>" or one of its "Films set in ..." subcategories (3 levels).',
    '  Ireland = the island of Ireland (Republic plus Northern Ireland), for both settings and birthplaces.',
    '  A film can be about more than one country; it then counts once for each.',
    '',
    'FILMS. IMDb feature films (not documentaries, not TV) with at least 1,000 votes, from the IMDb non-commercial datasets.',
    '',
    'SAMPLES:',
    '  Main: 25,000+ IMDb votes and English-language (Wikidata original language; films with no language recorded are kept).',
    '  Hollywood: the main sample, restricted to films with the United States among their countries of origin (Wikidata P495).',
    '  Prestige: English-language films with at least one Oscar nomination in any category (DLu/oscar_data).',
    '',
    'LEAD RULES (IMDb credit order among actors and actresses):',
    '  First-billed actor + first-billed actress (main rule, mirrors the Oscar lead categories).',
    '  Top-billed only.  Top three billed.',
    '',
    'HOME-GROWN = born in the country, from Wikidata place of birth (P19), matched to the actor on IMDb ID.',
    '  Leads with no birthplace in Wikidata are left out of both numerator and denominator (see "Leads with known birthplace").',
    '',
    'BASELINE = the share of all leads (same sample, same rule) born in that country. The ratio shows how much more',
    '  likely a home-grown lead is in a film about the country than in films generally.',
    '',
    'Sources: IMDb non-commercial datasets (datasets.imdbws.com); Wikidata; English Wikipedia categories; DLu/oscar_data.',
]
for n in notes:
    ws.append([n])
ws['A1'].font = Font(bold=True, size=13)
ws.column_dimensions['A'].width = 140
wb.move_sheet('Method', offset=-3)
wb.save(out)
print('wrote', out, 'themed film-country rows', len(themed))
