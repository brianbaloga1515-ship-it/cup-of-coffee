"""Nightly refresh: re-download every current player from the NHL's data feed and update data/players.json.

  python scripts/refresh.py         # active players + anyone who played this season or last (a few minutes)
  python scripts/refresh.py --all   # every player in NHL history (about an hour; use to repair the database)

If too many downloads fail, nothing is written, so the last good data stays in place.
"""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__))
from common import record, today_et, season_start

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, 'data', 'players.json')
META = os.path.join(ROOT, 'data', 'meta.json')
UA = 'cup-of-coffee/1.0 (daily hockey trivia)'


def get(url):
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 ** i)
        except Exception:
            time.sleep(2 ** i)
    raise RuntimeError(f'Gave up on {url}')


def player_ids(cayenne):
    ids = set()
    for kind in ('skater', 'goalie'):
        start, total = 0, 1
        while start < total:
            exp = urllib.parse.quote(cayenne)
            j = get(f'https://api.nhle.com/stats/rest/en/{kind}/summary?isAggregate=true&isGame=false'
                    f'&sort=playerId&start={start}&limit=100&cayenneExp={exp}')
            ids |= {int(r['playerId']) for r in j['data']}
            total, start = int(j['total']), start + 100
    return ids


def main(full=False):
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    db = {p['id']: p for p in json.load(open(DB, encoding='utf-8'))} if os.path.exists(DB) else {}
    start = season_start(today_et())
    if full or not db:
        ids = player_ids(f'gameTypeId=2 and seasonId>=19171918 and seasonId<={start}{start + 1}')
    else:
        ids = player_ids(f'gameTypeId=2 and seasonId={start}{start + 1}')          # this season, incl. new debuts
        ids |= {i for i, p in db.items() if p.get('active') or p['to'] >= start}  # active, or played last season
    ids = sorted(ids)
    print(f'Refreshing {len(ids)} players...', flush=True)

    def fetch(i):
        try:
            d = get(f'https://api-web.nhle.com/v1/player/{i}/landing')
            return i, (record(d) if d else None), d is not None
        except Exception:
            return i, None, False

    ok = fail = 0
    with cf.ThreadPoolExecutor(8) as ex:
        for n, (i, rec, got) in enumerate(ex.map(fetch, ids), 1):
            if not got:
                fail += 1
            else:
                ok += 1
                if rec:
                    db[i] = rec
            if n % 250 == 0:
                print(f'  {n}/{len(ids)}', flush=True)
    if fail > max(25, 0.03 * len(ids)):
        sys.exit(f'Too many failed downloads ({fail} of {len(ids)}). Keeping yesterday\'s data.')
    json.dump(sorted(db.values(), key=lambda p: p['id']), open(DB, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump({'updated': today_et().isoformat(), 'refreshed': ok, 'failed': fail, 'players': len(db)},
              open(META, 'w', encoding='utf-8'), indent=1)
    print(f'Done. Updated {ok} players ({fail} failed). Database: {len(db)} players.')


if __name__ == '__main__':
    main(full='--all' in sys.argv)
