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
    trows.append(tr)
trows.sort(key=lambda t: t['year'])

ceremonies = int(rows[-1]['Ceremony'])
table = {
    'headline': f"In {ceremonies} years of Oscars, Scots have {n_noms} acting nominations, and six of them are Deborah Kerr's",
    'subhead': 'Every Academy Award acting nomination for a Scottish performer, lead and supporting, 1929–2026 ceremonies',
    'source': 'Academy Awards database, via DLu/oscar_data; birthplaces from published biographies',
    'sourceUrl': 'https://github.com/DLu/oscar_data',
    'note': (f'Scottish = born in Scotland, plus Tilda Swinton (born in London to a Scottish family; lives in '
             f'the Highlands). {n_noms} of {len(rows):,} acting nominations; {n_wins} of {len(wins)} wins.'),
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
    'compact': [
        {'key': 'year', 'label': 'Year', 'align': 'left', 'muted': True},
        {'key': 'name', 'sub': 'born', 'label': 'Nominee', 'align': 'left', 'strong': True},
        {'key': 'film', 'sub': 'category', 'label': 'Film', 'align': 'left', 'flex': True},
        {'key': 'result', 'label': 'Result', 'align': 'right'},
    ],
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
    'subhead': "Scotland's share of the main English-speaking countries' population, and of Oscar acting nominations and wins (1929–2026), %",
    'source': ('Academy Awards via DLu/oscar_data; US Census, ONS, NRS, StatCan, ABS, CSO, Stats NZ, '
               'UN World Population Prospects 2024'),
    'sourceUrl': 'https://github.com/DLu/oscar_data',
    'note': (f'Acting = lead and supporting actor and actress, {len(rows):,} nominations and {len(wins)} wins. '
             f'Scottish = born in Scotland, plus Tilda Swinton. Population: US, UK, '
             f'Canada, Australia, Ireland, New Zealand and the English-speaking Caribbean, 2024-25 '
             f'({anglo:.0f}m). Scotland\'s share was higher in earlier decades (about 2.5% in 1930), so '
             f'today\'s figure understates the gap.'),
    'handle': '@EconChrisClarke',
    'xType': 'category',
    'categories': ['Population', 'Nominations', 'Wins'],
    'format': {'prefix': '', 'suffix': '%', 'decimals': 1, 'compact': False},
    'series': [{'name': 'Scottish share',
                'data': [round(pop_share, 2), round(share(scots, rows), 2), round(share(scots, wins), 2)]}],
}
cfg = os.path.join(DATA, 'chart.json')
json.dump(chart, open(cfg, 'w'), indent=1, ensure_ascii=False)
BARS_OUT = os.path.join(ROOT, 'scottish-oscar-share-vs-population.html')
if len(sys.argv) > 1:
    subprocess.run([sys.executable, sys.argv[1], '--config', cfg, '--out', BARS_OUT], check=True)
    # Phone legibility: with only three bars the template's defaults leave thin bars and
    # small labels. The template has no config field for this, so scale the category
    # labels, value labels and bar thickness inside drawHBars for this chart only.
    h = open(BARS_OUT).read()
    a = h.index('function drawHBars('); b = h.index('\nfunction ', a + 10)
    f = h[a:b]
    f2 = (f.replace("'500 ' + (T.szAxis*s)", "'600 ' + (T.szAxis*s*1.4)")
           .replace("'700 ' + (T.szLabel*s)", "'700 ' + (T.szLabel*s*1.4)")
           .replace("T.szAxis*s*0.36", "T.szAxis*s*1.4*0.36")
           .replace("T.szLabel*s*0.36", "T.szLabel*s*1.4*0.36")
           .replace("rowH*0.62/nS, T.szLabel*s*2.4", "rowH*0.72/nS, T.szLabel*s*4.4"))
    assert f2.count('*1.4') >= 4 and '4.4' in f2, 'drawHBars patch did not apply'
    open(BARS_OUT, 'w').write(h[:a] + f2 + h[b:])
