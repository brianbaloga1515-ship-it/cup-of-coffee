"""Build the website into site/: the game page, the player list, and puzzles from the last 60 days through two days ahead."""
import json, os, sys, shutil, datetime
sys.path.insert(0, os.path.dirname(__file__))
from common import today_et

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
os.makedirs(SITE, exist_ok=True)
P = json.load(open(os.path.join(ROOT, 'data', 'players.json'), encoding='utf-8'))
meta = json.load(open(os.path.join(ROOT, 'data', 'meta.json'), encoding='utf-8'))
puzzles = json.load(open(os.path.join(ROOT, 'data', 'puzzles.json'), encoding='utf-8'))
first = (today_et() - datetime.timedelta(days=60)).isoformat()   # archive shown on the site
last = (today_et() + datetime.timedelta(days=2)).isoformat()     # ready ahead, in case a night's run is late
P.sort(key=lambda p: -p['gp'])
json.dump({'updated': meta['updated'], 'players': [[p['id'], p['name'], p['pos'], p['from'], p['to'], p['gp']] for p in P]},
          open(os.path.join(SITE, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
json.dump([{'date': p['date'], 'n': p['n'], 'prompts': [{'text': q['text'], 'label': q.get('label', 'career GP'), 'valid': q['valid']} for q in p['prompts']]}
           for p in puzzles if first <= p['date'] <= last],
          open(os.path.join(SITE, 'puzzles.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
shutil.copy(os.path.join(ROOT, 'web', 'index.html'), os.path.join(SITE, 'index.html'))
open(os.path.join(SITE, '.nojekyll'), 'w').close()
print(f'Built site/ with {len(P)} players and {sum(first <= p["date"] <= last for p in puzzles)} puzzles.')
