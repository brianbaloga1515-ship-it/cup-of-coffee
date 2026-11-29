"""Shared rules for Cup of Coffee: team names, season math, and turning an NHL player page into a record."""
import datetime, collections
try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    ET = None

# Name changes of the same franchise count as one team. Relocations stay separate.
SAME = {'Mighty Ducks of Anaheim': 'Anaheim Ducks', 'Phoenix Coyotes': 'Arizona Coyotes',
        'Chicago Black Hawks': 'Chicago Blackhawks', 'Detroit Cougars': 'Detroit Red Wings',
        'Detroit Falcons': 'Detroit Red Wings', 'Toronto Arenas': 'Toronto Maple Leafs',
        'Toronto St. Patricks': 'Toronto Maple Leafs', 'Utah Hockey Club': 'Utah Mammoth',
        'Brooklyn Americans': 'New York Americans', 'Oakland Seals': 'California Golden Seals',
        'California Seals': 'California Golden Seals'}
# Non-NHL clubs that show up as Stanley Cup Final opponents in early NHL data.
NON_NHL = {'Seattle Metropolitans', 'Vancouver Millionaires', 'Vancouver Maroons', 'Victoria Cougars', 'Edmonton Eskimos'}
POS = {'C': 'C', 'L': 'LW', 'R': 'RW', 'D': 'D', 'G': 'G'}


def today_et():
    now = datetime.datetime.now(ET) if ET else datetime.datetime.utcnow() - datetime.timedelta(hours=5)
    return now.date()


def season_start(d):
    """Calendar year the current NHL season started (season 2026-27 -> 2026). Seasons roll over in September."""
    return d.year if d.month >= 9 else d.year - 1


def season_label(start):
    return f"{start}–{str(start + 1)[2:]}"


def record(d):
    """Turn a /v1/player/{id}/landing response into a compact record, or None if he never played an NHL regular-season game."""
    rows = [s for s in d.get('seasonTotals', []) if s.get('leagueAbbrev') == 'NHL' and s.get('gameTypeId') in (2, 3)]
    reg = [s for s in rows if s['gameTypeId'] == 2 and (s.get('gamesPlayed') or 0) > 0]
    T = collections.defaultdict(lambda: {'gp': 0, 'g': 0, 'pgp': 0, 'pg': 0, 's': set()})
    for s in rows:
        t = s['teamName']['default']
        t = SAME.get(t, t)
        if t in NON_NHL:
            continue
        x = T[t]
        if s['gameTypeId'] == 2:
            x['gp'] += s.get('gamesPlayed') or 0
            x['g'] += s.get('goals') or 0
            x['s'].add(s['season'] // 10000 + 1)
        else:
            x['pgp'] += s.get('gamesPlayed') or 0
            x['pg'] += s.get('goals') or 0
    reg = [s for s in reg if SAME.get(s['teamName']['default'], s['teamName']['default']) not in NON_NHL]
    if not reg:
        return None
    dd = d.get('draftDetails') or {}
    yrs = [s['season'] % 10000 for s in reg]
    return {'id': d['playerId'], 'name': f"{d['firstName']['default']} {d['lastName']['default']}",
            'pos': POS.get(d.get('position'), d.get('position')), 'shoots': d.get('shootsCatches'),
            'country': d.get('birthCountry'), 'prov': (d.get('birthStateProvince') or {}).get('default'),
            'dyear': dd.get('year'), 'dteam': dd.get('teamAbbrev'), 'dround': dd.get('round'), 'dpick': dd.get('overallPick'),
            'gp': sum(s['gamesPlayed'] for s in reg), 'from': min(yrs), 'to': max(yrs), 'active': bool(d.get('isActive')),
            'teams': {t: {'gp': v['gp'], 'g': v['g'], 'pgp': v['pgp'], 'pg': v['pg'], 'seasons': sorted(v['s'])}
                      for t, v in T.items() if v['gp'] or v['pgp']}}
