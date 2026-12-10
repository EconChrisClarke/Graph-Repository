"""Build the Scottish Oscar nominee table and share-of-total bar chart.

Inputs (../data):
  oscars_DLu_oscar_data.tsv  full Academy Awards nominations, from github.com/DLu/oscar_data
  scottish_coding.csv        hand coding of Scottish nominees (birthplaces from published biographies)
  population.csv             populations of the main English-speaking countries

Outputs (repo root):
  scottish-oscar-acting-nominees.html   table
  scottish-oscar-share-vs-population.html  bar chart

Usage: python3 build.py <path to econ-chart-style build_chart.py>
"""
import csv, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data')
ROOT = os.path.join(HERE, '..', '..')

rows = [r for r in csv.DictReader(open(os.path.join(DATA, 'oscars_DLu_oscar_data.tsv')), delimiter='\t')
        if r['Class'] == 'Acting']
wins = [r for r in rows if r['Winner'] == 'True']
coding = {c['name']: c for c in csv.DictReader(open(os.path.join(DATA, 'scottish_coding.csv')))}
born = {n for n, c in coding.items() if c['coding'] == 'born in Scotland'}
ident = {n for n, c in coding.items() if c['coding'] == 'Scottish-identifying'}
scots = born | ident

CAT = {'ACTOR IN A LEADING ROLE': 'Lead actor', 'ACTRESS IN A LEADING ROLE': 'Lead actress',
       'ACTOR IN A SUPPORTING ROLE': 'Supporting actor', 'ACTRESS IN A SUPPORTING ROLE': 'Supporting actress'}

def share(group, pool):
    return 100 * sum(r['Name'] in group for r in pool) / len(pool)

n_noms, n_wins = sum(r['Name'] in scots for r in rows), sum(r['Name'] in scots for r in wins)
print(f'Acting nominations: {len(rows)}, winning nominations: {len(wins)}')
print(f'Scottish incl. Swinton: {n_noms} noms ({share(scots, rows):.2f}%), {n_wins} wins ({share(scots, wins):.2f}%)')
print(f'Born in Scotland only:  noms {share(born, rows):.2f}%, wins {share(born, wins):.2f}%')

pop = list(csv.DictReader(open(os.path.join(DATA, 'population.csv'))))
scot_pop = float(next(p for p in pop if p['country'].startswith('Scotland'))['population_millions'])
anglo = sum(float(p['population_millions']) for p in pop if not p['country'].startswith('Scotland'))
pop_share = 100 * scot_pop / anglo
print(f'English-speaking population {anglo:.1f}m, Scotland {scot_pop}m = {pop_share:.2f}%')

# ---- table -----------------------------------------------------------------
trows = []
for r in rows:
    if r['Name'] not in scots:
        continue
    c = coding[r['Name']]
    tr = {'year': r['Year'][:4], 'name': r['Name'], 'born': c['birthplace'],
          'category': CAT[r['CanonicalCategory']], 'film': r['Film'],
          'result': 'Won' if r['Winner'] == 'True' else 'Nominated'}
    if c['coding'] == 'Scottish-identifying':
        tr['_note'] = ('Tilda Swinton was born in London to a Scottish Borders family, spent part of her '
                       'childhood in Scotland and has lived in Nairn for over 20 years.')
    trows.append(tr)
trows.sort(key=lambda t: t['year'])

ceremonies = int(rows[-1]['Ceremony'])
table = {
    'headline': f"In {ceremonies} years of Oscars, Scots have {n_noms} acting nominations, and six of them are Deborah Kerr's",
    'subhead': 'Every Academy Award acting nomination for a Scottish performer, lead and supporting, 1929–2026 ceremonies',
    'source': 'Academy Awards database, via DLu/oscar_data; birthplaces from published biographies',
    'sourceUrl': 'https://github.com/DLu/oscar_data',
    'note': (f'Scottish = born in Scotland, plus Tilda Swinton. David Niven and Donald Crisp, both born in London '
             f'and both of whom falsely claimed Scottish birthplaces, are excluded. {n_noms} of {len(rows):,} '
             f'acting nominations; {n_wins} of {len(wins)} wins.'),
    'handle': '@EconChrisClarke', 'logo': True,
    'columns': [
        {'key': 'year', 'label': 'Year', 'align': 'left', 'muted': True},
        {'key': 'name', 'label': 'Nominee', 'align': 'left', 'strong': True},
        {'key': 'born', 'label': 'Born', 'align': 'left', 'muted': True},
        {'key': 'film', 'label': 'Film', 'align': 'left', 'flex': True},
        {'key': 'category', 'label': 'Category', 'align': 'left', 'muted': True},
        {'key': 'result', 'label': 'Result', 'align': 'right'},
    ],
    'rows': trows,
    'badge': {'column': 'result', 'values': ['Won']},
    'stack': {'title': 'name', 'titleAside': 'born', 'right': 'result', 'sub': ['year', 'film', 'category']},
    'rowHighlight': None,
}
for t in trows:
    assert all(k in t for k in ('year', 'name', 'born', 'film', 'category', 'result'))
assert len(table['headline']) <= 110, len(table['headline'])
tpl = open(os.path.join(HERE, 'table-template.html')).read()
a, b = tpl.index('/* TABLE_CONFIG_START */'), tpl.index('/* TABLE_CONFIG_END */')
html = (tpl[:a] + '/* TABLE_CONFIG_START */\nconst TABLE = ' + json.dumps(table, indent=1, ensure_ascii=False)
        + ';\n' + tpl[b:]).replace('TABLE_TITLE', table['headline'])
open(os.path.join(ROOT, 'scottish-oscar-acting-nominees.html'), 'w').write(html)
json.dump(table, open(os.path.join(DATA, 'table.json'), 'w'), indent=1, ensure_ascii=False)

# ---- bar chart ---------------------------------------------------------------
chart = {
    'type': 'bar',
    'headline': 'Scots get about half their population share of Oscar acting nominations, and fewer wins',
    'subhead': 'Scottish share, %: Oscar acting nominations and wins, 1929–2026, vs population of the main English-speaking countries',
    'source': ('Academy Awards via DLu/oscar_data; US Census, ONS, NRS, StatCan, ABS, CSO, Stats NZ, '
               'UN World Population Prospects 2024'),
    'sourceUrl': 'https://github.com/DLu/oscar_data',
    'note': (f'Acting = lead and supporting actor and actress, {len(rows):,} nominations and {len(wins)} wins. '
             f'Scottish = born in Scotland, plus Tilda Swinton; born-in-Scotland only gives '
             f'{share(born, rows):.1f}% of nominations and {share(born, wins):.1f}% of wins. Population: US, UK, '
             f'Canada, Australia, Ireland, New Zealand and the English-speaking Caribbean, 2024-25 '
             f'({anglo:.0f}m). Scotland\'s share was higher in earlier decades (about 2.5% in 1930), so '
             f'today\'s figure understates the gap.'),
    'handle': '@EconChrisClarke',
    'xType': 'category',
    'categories': ['English-speaking population', 'Acting nominations', 'Acting wins'],
    'format': {'prefix': '', 'suffix': '%', 'decimals': 1, 'compact': False},
    'series': [{'name': 'Scottish share',
                'data': [round(pop_share, 2), round(share(scots, rows), 2), round(share(scots, wins), 2)]}],
}
cfg = os.path.join(DATA, 'chart.json')
json.dump(chart, open(cfg, 'w'), indent=1, ensure_ascii=False)
if len(sys.argv) > 1:
    subprocess.run([sys.executable, sys.argv[1], '--config', cfg,
                    '--out', os.path.join(ROOT, 'scottish-oscar-share-vs-population.html')], check=True)
