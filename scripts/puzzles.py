"""Make the daily puzzles: makes sure puzzles for today and the next two days exist in data/puzzles.json.

Each puzzle is 5 prompts, easy to hard. Every prompt is checked against the data (15-400 valid answers and a real
spread of career games). A puzzle's answers and games-played numbers are frozen when it is made, so a puzzle never
changes after it goes out. Prompts used in the last 120 puzzles are not reused.
"""
import json, os, sys, random, datetime, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import today_et, season_start, season_label

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, 'data', 'players.json')
PZ = os.path.join(ROOT, 'data', 'puzzles.json')

LBL = {'Arizona Coyotes': 'Phoenix/Arizona Coyotes', 'Ottawa Senators (1917)': 'original Ottawa Senators (1917–34)',
       'Winnipeg Jets (1979)': 'original Winnipeg Jets (1979–96)', 'Montréal Canadiens': 'Montreal Canadiens',
       'Utah Mammoth': 'Utah Mammoth/Utah Hockey Club'}
CN = {'SWE': 'Swedish-born', 'FIN': 'Finnish-born', 'CZE': 'Czech-born', 'RUS': 'Russian-born', 'SVK': 'Slovak-born',
      'USA': 'American-born', 'CHE': 'Swiss-born', 'DEU': 'German-born', 'GBR': 'British-born', 'LVA': 'Latvian-born', 'DNK': 'Danish-born'}
DRAFT = {'ANA': 'Anaheim Ducks', 'BOS': 'Boston Bruins', 'BUF': 'Buffalo Sabres', 'CGY': 'Calgary Flames', 'CAR': 'Carolina Hurricanes',
         'CHI': 'Chicago Blackhawks', 'COL': 'Colorado Avalanche', 'CBJ': 'Columbus Blue Jackets', 'DAL': 'Dallas Stars',
         'DET': 'Detroit Red Wings', 'EDM': 'Edmonton Oilers', 'FLA': 'Florida Panthers', 'LAK': 'Los Angeles Kings',
         'MIN': 'Minnesota Wild', 'MTL': 'Montreal Canadiens', 'NSH': 'Nashville Predators', 'NJD': 'New Jersey Devils',
         'NYI': 'New York Islanders', 'NYR': 'New York Rangers', 'OTT': 'Ottawa Senators', 'PHI': 'Philadelphia Flyers',
         'PIT': 'Pittsburgh Penguins', 'SJS': 'San Jose Sharks', 'STL': 'St. Louis Blues', 'TBL': 'Tampa Bay Lightning',
         'TOR': 'Toronto Maple Leafs', 'VAN': 'Vancouver Canucks', 'WSH': 'Washington Capitals'}
OLD = {'New York Americans', 'Montreal Maroons', 'Montreal Wanderers', 'Hamilton Tigers', 'Philadelphia Quakers',
       'Pittsburgh Pirates', 'St. Louis Eagles', 'Quebec Bulldogs', 'Ottawa Senators (1917)'}
DEF70 = {'Hartford Whalers', 'Atlanta Thrashers', 'Quebec Nordiques', 'Minnesota North Stars', 'Winnipeg Jets (1979)'}
NEW = {'ctry', 'state', 'draft', 'rshd', 'recent', 'late', 'pgoal'}
L = lambda t: LBL.get(t, t)
art = lambda w: 'An' if w[0] in 'AEIOU' else 'A'


def candidates(P, day):
    start = season_start(day)
    teams = sorted({t for p in P for t in p['teams']})
    C = []

    def add(spec, text, pool, kind, ts):
        if not pool:
            return
        g = sorted(p['gp'] for p in pool)
        C.append(dict(spec=spec, text=text, pool=pool, n=len(g), u20=sum(x <= 20 for x in g), mx=g[-1], kind=kind, teams=ts))

    for a in teams:
        pl = [p for p in P if a in p['teams']]
        t = L(a)
        add(f'any|{a}', f'Played for the {t}', pl, 'any', [a])
        add(f'goal|{a}', f'Scored a goal for the {t}', [p for p in pl if p['teams'][a]['g'] > 0], 'goal', [a])
        add(f'goalie|{a}', f'A goalie who played for the {t}', [p for p in pl if p['pos'] == 'G'], 'goalie', [a])
        add(f'nogoal|{a}', f'A skater who played for the {t} but never scored a goal for them',
            [p for p in pl if p['pos'] != 'G' and p['teams'][a]['g'] == 0 and p['teams'][a]['gp'] > 0], 'nogoal', [a])
        add(f'pgoal|{a}', f'Scored a playoff goal for the {t}', [p for p in pl if p['teams'][a]['pg'] > 0], 'pgoal', [a])
        add(f'rshd|{a}', f'A right-shot defenseman who played for the {t}', [p for p in pl if p['pos'] == 'D' and p['shoots'] == 'R'], 'rshd', [a])
        add(f'recent{start}|{a}', f'Played for the {t} last season ({season_label(start - 1)})',
            [p for p in pl if start in p['teams'][a]['seasons']], 'recent', [a])
        add(f'late|{a}', f'A 5th-round draft pick or later who played for the {t}', [p for p in pl if (p['dround'] or 0) >= 5], 'late', [a])
        for c, adj in CN.items():
            add(f'ctry|{c}|{a}', f'{art(adj)} {adj} player who played for the {t}', [p for p in pl if p['country'] == c], 'ctry', [a])
        for b in teams:
            if a < b:
                add(f'both|{a}|{b}', f'Played for both the {t} and the {L(b)}', [p for p in pl if b in p['teams']], 'both', [a, b])
    for ab, t in DRAFT.items():
        add(f'draft|{ab}', f'Was drafted by the {t}', [p for p in P if p['dteam'] == ab], 'draft', [t])
    states = collections.Counter(p['prov'] for p in P if p['country'] == 'USA' and p['prov'])
    for s, _ in states.most_common(8):
        for a in teams:
            add(f'state|{s}|{a}', f'Born in {s} and played for the {L(a)}',
                [p for p in P if a in p['teams'] and p['country'] == 'USA' and p['prov'] == s], 'state', [a])
    add('rgoalie', 'A goalie who catches with his right hand', [p for p in P if p['pos'] == 'G' and p['shoots'] == 'R'], 'special', [])
    add(f'debut{start}', f'Made his NHL debut this season ({season_label(start)})', [p for p in P if p['from'] == start + 1], 'debut', [])
    return [c for c in C if 15 <= c['n'] <= 400 and ((c['u20'] >= 2 and c['mx'] >= 300) or c['kind'] in ('debut', 'special'))]


SLOTS = [
    lambda c: 80 <= c['n'] <= 350 and not set(c['teams']) & OLD and (c['kind'] in ('any', 'goal') or (c['kind'] == 'both' and not set(c['teams']) & DEF70)),
    lambda c: c['kind'] in NEW and 60 <= c['n'] <= 220,
    lambda c: c['kind'] in ('goal', 'goalie', 'nogoal') and 30 <= c['n'] <= 160 and not set(c['teams']) & OLD,
    lambda c: (c['kind'] in NEW and 25 <= c['n'] <= 90) or c['kind'] in ('debut', 'special'),
    lambda c: c['kind'] not in ('debut', 'special') and 15 <= c['n'] <= 45,
]


def make(C, day, recent_specs):
    rng = random.Random(int(day.strftime('%Y%m%d')))
    out, teams, kinds = [], set(), set()
    for s, fits in enumerate(SLOTS):
        used = {o['spec'] for o in out}
        fresh = [c for c in C if fits(c) and c['spec'] not in recent_specs and c['spec'] not in used
                 and not set(c['teams']) & teams and c['kind'] not in kinds]
        if fresh:
            c = rng.choice(fresh)
        else:  # everything fitting was used recently: reuse whichever was used longest ago
            pool = [c for c in C if fits(c) and c['spec'] not in used and not set(c['teams']) & teams] or \
                   [c for c in C if fits(c) and c['spec'] not in used]
            c = min(pool, key=lambda c: (recent_specs.get(c['spec'], -1), rng.random()))
        out.append(c); teams |= set(c['teams']); kinds.add(c['kind'])
    return [{'spec': c['spec'], 'text': c['text'], 'valid': sorted([p['id'], p['gp']] for p in c['pool'])} for c in out]


def main():
    P = json.load(open(DB, encoding='utf-8'))
    puzzles = json.load(open(PZ, encoding='utf-8')) if os.path.exists(PZ) else []
    have = {p['date'] for p in puzzles}
    today = today_et()
    C = None
    for day in (today + datetime.timedelta(days=k) for k in range(3)):
        if day.isoformat() in have:
            continue
        C = C or candidates(P, day)
        recent = {pr['spec']: i for i, p in enumerate(puzzles) for pr in p['prompts'] if i >= len(puzzles) - 120}
        puzzles.append({'date': day.isoformat(), 'prompts': make(C, day, recent)})
        puzzles.sort(key=lambda p: p['date'])
        print(f'Made puzzle for {day}:')
        for pr in puzzles[-1]['prompts'] if puzzles[-1]['date'] == day.isoformat() else []:
            print(f"   {len(pr['valid']):>3} answers  {pr['text']}")
    for i, p in enumerate(puzzles, 1):
        p['n'] = i
    json.dump(puzzles, open(PZ, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
