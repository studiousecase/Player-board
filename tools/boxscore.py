#!/usr/bin/env python3
"""Merge ESPN box-score text files into the game logs.

One box score covers every player in a game, so a night of NBA games needs about
10 fetches instead of one page per player. That is how the logs keep up.

  python3 tools/boxscore.py <folder>            show what would be added
  python3 tools/boxscore.py <folder> --write    append the rows

Each file in <folder> is one game. First line names the game, then one line per
player. Lines starting with # are ignored. Any player not already in the game
logs is skipped, so the tracked set never grows by accident.

NBA file:
  D,2026-12-27,nba,LAL,DEN,118,124    <- date, league, away, home, away pts, home pts
  B,LeBron James,LAL,34,28,7,9,1,0,3  <- player,team,MIN,PTS,REB,AST,STL,BLK,3PM

NFL file:
  D,2026-12-20,nfl,DET,MIN,24,27
  P,Jared Goff,DET,19,26,167,0,0      <- passing: CMP,ATT,YDS,TD,INT
  R,Jahmyr Gibbs,DET,26,133,2         <- rushing: CAR,YDS,TD
  C,Jameson Williams,DET,6,78,0,8     <- receiving: REC,YDS,TD,TGTS

THE FINAL SCORE IS NOT OPTIONAL. ESPN serves stored copies of box scores, and
for a recent game that copy is often a snapshot taken mid-game: the page says
"End of 1st" and every line is a fraction of the real total. Merging one of
those silently corrupts the logs. So each file carries the final score from the
recap, and a game is rejected unless its own player points add up to it. For
NFL the check is that each team's passing yards equal its receiving yards,
which is true of every completed box score.

A player with no line in a table he normally appears in gets 0 for those
columns, which is what the box score means. Columns he has never had a value
for stay blank. Nothing already logged is changed.
"""
import csv, collections, datetime, glob, os, sys, unicodedata, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
NBA_COLS = ['min', 'pts', 'reb', 'ast', 'stl', 'blk', 'tpm']
SEASON_START = datetime.date(2026, 9, 10)   # NFL week 1, for the week number


def key(s):
    s = unicodedata.normalize('NFD', str(s or ''))
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[.'\u2019]", '', s)
    s = re.sub(r'[^a-z ]', ' ', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def read_games(folder):
    """Each file becomes {date, sport, away, home, stats{player_key: {col: val}}, team{key: TEAM}}."""
    games = []
    for path in sorted(glob.glob(os.path.join(folder, '*.txt'))):
        lines = [l.strip() for l in open(path, encoding='utf-8') if l.strip() and not l.startswith('#')]
        if not lines or not lines[0].startswith('D,'):
            print('skipped %s: no D, header line' % os.path.basename(path))
            continue
        head = lines[0].split(',')
        if len(head) < 7:
            print('REJECTED %s: header needs D,date,sport,away,home,away_pts,home_pts'
                  % os.path.basename(path))
            continue
        _, date, sport, away, home = head[:5]
        g = dict(date=date, sport=sport.lower(), away=away, home=home,
                 score={away: head[5], home: head[6]},
                 stats=collections.defaultdict(dict), team={}, file=os.path.basename(path))
        bad = False
        for l in lines[1:]:
            f = l.split(',')
            k = key(f[1]); g['team'][k] = f[2]; s = g['stats'][k]
            try:
                if f[0] == 'B':
                    s.update(zip(NBA_COLS, f[3:10]))
                elif f[0] == 'P':
                    s.update(pass_cmp=f[3], pass_att=f[4], pass_yds=f[5], pass_td=f[6], pass_int=f[7])
                elif f[0] == 'R':
                    s.update(rush_att=f[3], rush_yds=f[4], rush_td=f[5])
                elif f[0] == 'C':
                    s.update(rec=f[3], rec_yds=f[4], rec_td=f[5], rec_tgt=f[6])
                else:
                    bad = True
            except IndexError:
                bad = True
        if bad:
            print('warning: %s has lines with too few fields; those players were skipped' % g['file'])
        why = check(g)
        if why:
            print('REJECTED %s: %s' % (g['file'], why))
            continue
        games.append(g)
    return games


def num(x):
    try:
        return float(str(x).replace('--', '0') or 0)
    except ValueError:
        return 0.0


def check(g):
    """Return a reason the box score looks partial, or '' if it adds up."""
    side = collections.defaultdict(lambda: collections.defaultdict(float))
    for k, s in g['stats'].items():
        t = g['team'].get(k)
        for c, v in s.items():
            side[t][c] += num(v)
    for t in (g['away'], g['home']):
        if t not in side:
            return 'no players listed for %s' % t
        try:
            final = float(g['score'][t])
        except (KeyError, ValueError):
            return 'final score for %s is missing or not a number' % t
        if g['sport'] == 'nba':
            got = side[t]['pts']
            if abs(got - final) > 0.5:
                return ('%s points add up to %g but the final score is %g '
                        '(partial or in-progress box score)' % (t, got, final))
        else:
            p, r = side[t]['pass_yds'], side[t]['rec_yds']
            if abs(p - r) > 0.5:
                return ('%s passing yards %g do not equal receiving yards %g '
                        '(incomplete table)' % (t, p, r))
    return ''


def merge(folder, write=False):
    games = read_games(folder)
    added, skipped = [], collections.Counter()
    for sport in ('nba', 'nfl'):
        mine = [g for g in games if g['sport'] == sport]
        if not mine:
            continue
        path = os.path.join(ROOT, '%s_gamelogs.csv' % sport)
        rows = list(csv.DictReader(open(path, newline='', encoding='utf-8')))
        fields = list(rows[0].keys())
        stat_cols = [c for c in fields if c not in ('player', 'pos', 'date', 'week', 'opp')]
        by = collections.defaultdict(list)
        for r in rows:
            by[key(r['player'])].append(r)
        new = []
        for g in mine:
            for k, s in g['stats'].items():
                if k not in by:
                    skipped['not tracked'] += 1
                    continue
                prev = sorted(by[k], key=lambda r: r['date'])
                if any(r['date'] == g['date'] for r in prev):
                    skipped['already logged'] += 1
                    continue
                t = g['team'][k]
                opp = ('vs ' + g['away']) if t == g['home'] else ('@ ' + g['home'])
                row = {'player': prev[-1]['player'], 'date': g['date'], 'opp': opp}
                if 'pos' in fields:
                    row['pos'] = prev[-1]['pos']
                if 'week' in fields:
                    d = datetime.date.fromisoformat(g['date'])
                    row['week'] = str((d - SEASON_START).days // 7 + 1)
                for c in stat_cols:
                    if c in s:
                        row[c] = s[c]
                    else:
                        # blank only if he has never had a value in this column
                        row[c] = '0' if any(r[c] not in ('', None) for r in prev) else ''
                new.append(row)
                added.append((sport, g['date'], row['player']))
        if new:
            new.sort(key=lambda r: (r['date'], r['player']))
            for r in new:
                print(','.join(r.get(c, '') for c in fields))
            if write:
                nl = '\r\n' if open(path, 'rb').read().endswith(b'\r\n') else '\n'
                with open(path, 'a', newline='', encoding='utf-8') as h:
                    w = csv.DictWriter(h, fields, lineterminator=nl)
                    for r in new:
                        w.writerow(r)
    print('%d rows %s from %d games' % (len(added), 'added' if write else 'ready to add', len(games)))
    for k, v in skipped.items():
        print('  skipped %d (%s)' % (v, k))
    return added


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    merge(sys.argv[1], '--write' in sys.argv)
