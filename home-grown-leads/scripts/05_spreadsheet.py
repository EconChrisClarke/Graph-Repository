"""Assemble the home-grown leads spreadsheet. Every rule is a column, so each can be checked by filtering.

Usage: python3 05_spreadsheet.py <work dir> <oscars.tsv> <out.xlsx>
"""
import csv, os, sys, collections
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

work, oscars, out = sys.argv[1], sys.argv[2], sys.argv[3]
COUNTRIES = ['Scotland', 'Wales', 'Ireland', 'England', 'Australia']
MIN_VOTES, MIN_SHARE, MIN_BUDGET = 25000, 0.5, 20_000_000


def read(name):
    return list(csv.DictReader(open(os.path.join(work, name))))


films = {r['tconst']: r for r in read('films.csv')}
tm = {r['tconst']: r for r in read('tmdb_films.csv')}
people = {r['tmdb_person']: r for r in read('people.csv')}
shares = {r['tconst']: r for r in read('setting_shares.csv')}
cast = collections.defaultdict(list)
for r in read('tmdb_cast.csv'):
    cast[r['tconst']].append(r)
noms = collections.Counter()
for r in csv.DictReader(open(oscars), delimiter='\t'):
    for t in set(r['FilmId'].split('|')):
        if t.startswith('tt'):
            noms[t] += 1

cand = collections.defaultdict(lambda: collections.defaultdict(list))   # (tconst, country) -> source -> details
for r in read('themed_wd.csv'):
    if r['tconst'] in tm and r['tconst'] in films:
        cand[(r['tconst'], r['country'])][r['source']].append(r['detail'])


def setting_share(t, c):
    s = shares.get(t)
    return float(s[c]) if s else 0.0


def meets_theme(t, c):
    return 'wd_subject' in cand[(t, c)] or setting_share(t, c) >= MIN_SHARE


def flags(t):
    f, m = films[t], tm[t]
    en = m['original_language'] == 'en'
    us = 'US' in m['production_countries'].split('; ')
    budget = int(m['budget_usd']) if m['budget_usd'] else 0
    main = int(f['votes']) >= MIN_VOTES and en
    return {'en': en, 'us': us, 'budget': budget, 'noms': noms.get(t, 0),
            'in_main': main, 'in_hollywood': main and us, 'in_prestige': en and noms.get(t, 0) > 0,
            'in_budget': en and budget >= MIN_BUDGET}


def leads(t):
    rows = []
    for r in sorted(cast.get(t, []), key=lambda r: int(r['bill_rank'])):
        p = people.get(r['tmdb_person'], {})
        rank = int(r['bill_rank'])
        rows.append(dict(r, bill_rank=rank, rule_actor_actress=r['first_of_gender'] == 'Y',
                         rule_top_billed=rank == 1, rule_top3=rank <= 3,
                         birthplace=p.get('birthplace', ''), birth_country=p.get('birth_country', ''),
                         birth_region=p.get('birth_region', ''), birth_source=p.get('birthplace_source', ''),
                         imdb_id=p.get('imdb_id', ''), known=bool(p.get('birthplace_source'))))
    return rows


F = {t: flags(t) for t in tm if t in films}
L = {t: leads(t) for t in F}
RULES = [('rule_actor_actress', 'First-billed actor + first-billed actress'),
         ('rule_top_billed', 'Top-billed only'), ('rule_top3', 'Top three billed')]
VERSIONS = [('in_main', 'Main: 25,000+ IMDb votes, English-language'),
            ('in_hollywood', 'Hollywood: main sample, US among production countries'),
            ('in_prestige', 'Prestige: any Oscar nomination, English-language'),
            ('in_budget', 'Big budget: reported budget $20m+ (nominal), English-language')]
home = lambda l, c: c in l['birth_region'].split('; ')


def tally(ts, rule, c):
    slots = known = h = 0
    for t in ts:
        for l in L[t]:
            if l[rule]:
                slots += 1
                if l['known']:
                    known += 1
                    h += home(l, c)
    return slots, known, h


wb = Workbook()
bold, fill = Font(bold=True), PatternFill('solid', fgColor='F2E5E7')


def sheet(ws, header, rows, widths=None, pct=(), dec=()):
    ws.append(header)
    for cell in ws[1]:
        cell.font, cell.fill = bold, fill
    for r in rows:
        ws.append(r)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for i, h in enumerate(header, 1):
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(h, max(10, min(40, len(h) + 2)))
    for row in ws.iter_rows(min_row=2):
        for i in pct:
            row[i].number_format = '0.0%'
        for i in dec:
            row[i].number_format = '0.0'


# --- Summary --------------------------------------------------------------------------------
rows = []
for vkey, vname in VERSIONS:
    pool = [t for t in F if F[t][vkey]]
    for rkey, rname in RULES:
        for c in COUNTRIES:
            tf = [t for (t, cc) in cand if cc == c and F[t][vkey] and meets_theme(t, c)]
            s, k, h = tally(tf, rkey, c)
            bs, bk, bh = tally(pool, rkey, c)
            p, b = (h / k if k else None), (bh / bk if bk else None)
            rows.append([vname, rname, c, len(tf), s, k, h, p, len(pool), bk, bh, b,
                         p / b if p is not None and b else None])
ws = wb.active; ws.title = 'Summary'
sheet(ws, ['Sample', 'Lead rule', 'Country', 'Themed films', 'Lead slots', 'Leads with known birthplace',
           'Leads born in country', 'Home-grown share', 'All films in sample', 'All leads with known birthplace',
           'All leads born in country', 'Baseline share', 'Ratio (themed / baseline)'], rows,
      {'Sample': 50, 'Lead rule': 38}, pct=(7, 11), dec=(12,))

# --- Themed films (all candidates; the rule is a column) --------------------------------------
rows = []
for (t, c), src in sorted(cand.items(), key=lambda kv: (kv[0][1], -int(films[kv[0][0]]['votes']))):
    f, fl, ls = films[t], F[t], L[t]
    actor = next((l for l in ls if l['rule_actor_actress'] and l['category'] == 'actor'), {})
    actress = next((l for l in ls if l['rule_actor_actress'] and l['category'] == 'actress'), {})
    top = next((l for l in ls if l['bill_rank'] == 1), {})
    hg = lambda l: '' if not l or not l.get('known') else ('yes' if home(l, c) else 'no')
    rows.append([c, 'Y' if meets_theme(t, c) else '', f['title'], int(f['year']) if f['year'].isdigit() else f['year'],
                 int(f['votes']), float(f['rating']), setting_share(t, c), int(shares[t]['n_settings']) if t in shares else 0,
                 'Y' if 'wd_subject' in src else '', '; '.join(sorted(set(sum(src.values(), []))))[:200],
                 tm[t]['original_language'], tm[t]['production_countries'], fl['budget'] or None, fl['noms'],
                 'Y' if fl['in_main'] else '', 'Y' if fl['in_hollywood'] else '', 'Y' if fl['in_prestige'] else '',
                 'Y' if fl['in_budget'] else '',
                 top.get('name', ''), top.get('birthplace', ''), hg(top),
                 actor.get('name', ''), actor.get('birthplace', ''), hg(actor),
                 actress.get('name', ''), actress.get('birthplace', ''), hg(actress),
                 tm[t]['keywords'][:300], 'https://www.imdb.com/title/' + t + '/'])
ws = wb.create_sheet('Themed films')
sheet(ws, ['Country theme', 'Meets theme rule', 'Title', 'Year', 'IMDb votes', 'IMDb rating',
           'Share of settings in country', 'Number of settings', 'Main subject from country', 'Wikidata detail',
           'Original language', 'Production countries', 'Budget (USD, nominal)', 'Oscar nominations',
           'In main sample', 'In Hollywood sample', 'In prestige sample', 'In big-budget sample',
           'Top-billed', 'Top-billed born', 'Top-billed home-grown', 'First actor', 'First actor born',
           'First actor home-grown', 'First actress', 'First actress born', 'First actress home-grown',
           'TMDb keywords', 'IMDb link'], rows,
      {'Title': 34, 'Wikidata detail': 28, 'Top-billed': 22, 'First actor': 22, 'First actress': 22,
       'Top-billed born': 20, 'First actor born': 20, 'First actress born': 20, 'TMDb keywords': 40, 'IMDb link': 36},
      pct=(6,))
for row in ws.iter_rows(min_row=2):
    row[12].number_format = '#,##0'

# --- Leads detail ----------------------------------------------------------------------------
rows = []
for (t, c) in sorted(cand, key=lambda k: (k[1], -int(films[k[0]]['votes']))):
    for l in L[t]:
        rows.append([c, 'Y' if meets_theme(t, c) else '', films[t]['title'], films[t]['year'], int(films[t]['votes']),
                     l['bill_rank'], l['name'], l['category'], l['character'], l['birthplace'], l['birth_country'],
                     l['birth_region'], l['birth_source'], '' if not l['known'] else ('yes' if home(l, c) else 'no'),
                     'Y' if l['rule_actor_actress'] else '', 'Y' if l['rule_top_billed'] else '',
                     'Y' if l['rule_top3'] else '', 'Y' if F[t]['in_main'] else '', 'Y' if F[t]['in_hollywood'] else '',
                     'Y' if F[t]['in_prestige'] else '', 'Y' if F[t]['in_budget'] else '',
                     ('https://www.imdb.com/name/' + l['imdb_id'] + '/') if l['imdb_id'] else ''])
ws = wb.create_sheet('Leads detail')
sheet(ws, ['Country theme', 'Meets theme rule', 'Title', 'Year', 'IMDb votes', 'Billing rank', 'Name', 'Category',
           'Character', 'Birthplace', 'Birth country', 'Birth region (study)', 'Birthplace source', 'Home-grown',
           'Rule: first actor/actress', 'Rule: top-billed', 'Rule: top three', 'In main sample', 'In Hollywood sample',
           'In prestige sample', 'In big-budget sample', 'IMDb link'], rows,
      {'Title': 34, 'Name': 22, 'Character': 24, 'Birthplace': 22, 'IMDb link': 36})

# --- Method -----------------------------------------------------------------------------------
notes = [
    'Home-grown leads in films about Scotland, Wales, Ireland, England and Australia',
    '',
    'QUESTION. In films about a country, how often is the lead born in that country, compared with that country\'s',
    'share of leads in films generally (the baseline)?',
    '',
    'THEMED FILMS (column "Meets theme rule"). A film is about a country if either:',
    '  (a) at least half of its Wikidata narrative locations (P840) are in the country ("Share of settings in country"), or',
    '  (b) its Wikidata main subject (P921) is a person born in the country, or a place or event located only in that country.',
    '  Candidates that fail both are kept in the sheet, unmarked, so the cut can be seen. A film with one Edinburgh scene',
    '  among six settings (Avengers: Infinity War) scores 1/6 for Scotland and is excluded.',
    '  "In the country": the place is the country, lies in it by Wikidata\'s located-in chain (P131), has it as its country',
    '  (P17), or is a historical state of it (Kingdom of Scotland, Kingdom of England, Principality of Wales, etc.).',
    '  Ireland = the island of Ireland (Republic plus Northern Ireland), for settings and birthplaces alike.',
    '  A film can be about more than one country and then counts once for each.',
    '',
    'FILMS. IMDb feature films (not documentaries) with 25,000+ votes, any Oscar nomination, or a Wikidata theme match,',
    '  matched to TMDb on IMDb ID. English-language = TMDb original language is English.',
    '',
    'SAMPLES (columns "In ... sample"):',
    '  Main: 25,000+ IMDb votes, English-language.',
    '  Hollywood: main sample with the United States among TMDb production countries.',
    '  Prestige: English-language with at least one Oscar nomination in any category (DLu/oscar_data).',
    '  Big budget: English-language with a reported budget of $20m+ (nominal dollars; TMDb budgets are missing for many films).',
    '',
    'LEAD RULES (TMDb cast order, which follows on-screen billing; IMDb\'s principals file does not, e.g. it omits',
    '  Florence Pugh from Outlaw King):',
    '  First-billed actor + first-billed actress (main rule; mirrors the Oscar lead categories; uses TMDb gender).',
    '  Top-billed only.   Top three billed.',
    '',
    'HOME-GROWN = born in the country. Birthplace from Wikidata (P19), matched on the person\'s IMDb ID; where Wikidata has',
    '  none, TMDb\'s place-of-birth text (country words only; "UK" alone stays unknown). Leads with no birthplace are left',
    '  out of both numerator and denominator ("Leads with known birthplace").',
    '',
    f'Thresholds used: {MIN_VOTES:,} votes; setting share {MIN_SHARE:.0%}; budget ${MIN_BUDGET:,}. All are constants at the top',
    '  of scripts/05_spreadsheet.py.',
    'Sources: IMDb non-commercial datasets; TMDb API; Wikidata; DLu/oscar_data. This product uses the TMDB API but is',
    '  not endorsed or certified by TMDB.',
]
ws = wb.create_sheet('Method', 0)
for n in notes:
    ws.append([n])
ws['A1'].font = Font(bold=True, size=13)
ws.column_dimensions['A'].width = 130
wb.save(out)
print('wrote', out, '| candidates', len(cand), '| meeting theme rule', sum(meets_theme(t, c) for t, c in cand))
