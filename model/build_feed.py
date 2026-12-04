"""J! Stumpers feed: Final Jeopardy clues where all three players missed.

Steps (in this order):
  daily     check the current season for new games, pick today's stumper, write feed/today.json
  backfill  pull one older season (oldest first missing), saving progress every few games
State lives in model/state/: state.json (progress) and stumpers.json (the pool).
"""
import datetime as dt
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.request

from parse import is_stumper, parse

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state", "state.json")
POOL = os.path.join(HERE, "state", "stumpers.json")
FEED = os.path.join(HERE, "..", "feed")
BASE = "https://j-archive.com/"
DELAY = 20  # J! Archive robots.txt crawl delay
UA = {"User-Agent": "Mozilla/5.0 (compatible; j-stumpers-feed; +https://github.com/cdav23/j-stumpers-data)"}
_last = [0.0]


def get(path):
    wait = DELAY - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        try:
            _last[0] = time.time()
            req = urllib.request.Request(BASE + path, headers=UA)
            return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        except Exception as e:
            print("fetch failed", path, e, flush=True)
            time.sleep(DELAY * (attempt + 2))
    return None


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
        f.write("\n")


def season_games(season):
    page = get("showseason.php?season=%s" % season)
    if page is None:
        return None
    return re.findall(r'showgame\.php\?game_id=(\d+)"[^>]*>&#35;(\d+), aired&#160;([\d-]+)', page)


def first_show(st, season, games):
    """Season's first show number (episode = show - first + 1), remembered in state."""
    firsts = st.setdefault("season_first", {})
    if games:
        firsts[str(season)] = min(int(sh) for _, sh, _ in games)
    return firsts.get(str(season))


def current_season():
    page = get("listseasons.php")
    nums = [int(s) for s in re.findall(r"showseason\.php\?season=(\d+)\"", page or "")]
    return max(nums) if nums else None


def check_game(gid, st, pool, season=None, first=None):
    """Fetch one game; False if its Final isn't archived yet, None if the
    page couldn't be fetched (left unseen, so a later run tries it again)."""
    page = get("showgame.php?game_id=%s" % gid)
    if page is None:
        return None
    g = parse(page)
    if g is None:
        return False
    st["seen"].append(int(gid))
    if is_stumper(g):
        g["game_id"] = int(gid)
        if season is not None:
            g["season"] = int(season)
            if first:
                g["ep"] = g["show"] - first + 1
        pool[str(gid)] = g
        print("STUMPER", g["aired"], g["category"], flush=True)
    return True


def fold(v):
    """Plain-ASCII copy for the LED fonts (accents dropped, curly quotes straightened)."""
    if isinstance(v, str):
        v = v.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
        v = v.replace("–", "-").replace("—", " - ").replace("…", "...")
        return unicodedata.normalize("NFKD", v).encode("ascii", "ignore").decode()
    if isinstance(v, list):
        return [fold(x) for x in v]
    if isinstance(v, dict):
        return {k: fold(x) for k, x in v.items()}
    return v


def fill_episodes(st, pool):
    """Give older pool entries their season/episode (one season page per season that needs it)."""
    if all("ep" in g for g in pool.values()):
        return
    oldest = 1 if st["backfill_next"] == "done" else st["backfill_next"] + 1
    for s in range(st["current_season"], oldest - 1, -1):
        need = [g for g in pool.values() if "ep" not in g]
        if not need:
            break
        games = season_games(s)
        if not games:
            continue
        first = first_show(st, s, games)
        ids = {gid for gid, _, _ in games}
        for g in need:
            if str(g["game_id"]) in ids:
                g["season"], g["ep"] = s, g["show"] - first + 1


def today_et():
    now = dt.datetime.now(dt.timezone.utc)
    y = now.year
    def nth_sunday(m, n):
        d = dt.date(y, m, 1)
        d += dt.timedelta((6 - d.weekday()) % 7)
        return d + dt.timedelta(7 * (n - 1))
    start = dt.datetime.combine(nth_sunday(3, 2), dt.time(7), dt.timezone.utc)
    end = dt.datetime.combine(nth_sunday(11, 1), dt.time(6), dt.timezone.utc)
    return (now - dt.timedelta(hours=4 if start <= now < end else 5)).date()


def daily():
    st = load(STATE, {})
    pool = load(POOL, {})
    seen = set(st["seen"])
    cur = current_season() or st["current_season"]
    if cur > st["current_season"]:
        print("new season", cur, flush=True)
    st["current_season"] = cur
    games = season_games(cur) or []
    first = first_show(st, cur, games)
    today = today_et()
    for gid, _, aired in sorted(games, key=lambda g: g[2]):
        if int(gid) in seen or aired >= today.isoformat():
            continue
        check_game(gid, st, pool, cur, first)
    fill_episodes(st, pool)
    # pick today's stumper (once per day)
    if (st.get("today") or {}).get("date") != today.isoformat() and pool:
        left = [k for k in pool if k not in set(st["shown"])]
        if not left:
            st["shown"] = []
            left = list(pool)
        pick = random.Random(today.toordinal()).choice(sorted(left))
        st["shown"].append(pick)
        st["today"] = {"date": today.isoformat(), "game_id": pick}
    if st.get("today") and st["today"]["game_id"] in pool:
        g = dict(pool[st["today"]["game_id"]])
        g.pop("comment", None)
        save(os.path.join(FEED, "today.json"), {
            "date": st["today"]["date"], "pool": len(pool),
            "seasons": "%s-%s" % (cur, st["backfill_next"] + 1 if st["backfill_next"] != "done" else 1),
            "stumper": fold(g), "source": "J! Archive (j-archive.com)",
        })
    save(STATE, st)
    save(POOL, pool)
    print("daily done: pool", len(pool), flush=True)


def backfill(budget_min=150):
    st = load(STATE, {})
    pool = load(POOL, {})
    s = st["backfill_next"]
    if s == "done":
        print("backfill done already", flush=True)
        return
    t0 = time.time()
    games = season_games(s)
    if games is None:
        return
    first = first_show(st, s, games)
    seen = set(st["seen"])
    todo = [g for g, _, _ in games if int(g) not in seen]
    print("season", s, len(games), "games,", len(todo), "to fetch", flush=True)
    missing = unreached = 0
    for n, gid in enumerate(todo, 1):
        if time.time() - t0 > budget_min * 60:
            print("time budget used; will resume next run", flush=True)
            break
        r = check_game(gid, st, pool, s, first)
        if r is None:
            unreached += 1
        elif not r:
            missing += 1
        if n % 20 == 0:
            save(STATE, st)
            save(POOL, pool)
            os.system("bash ../.github/save_state.sh 'Backfill season %s (%d/%d)'" % (s, n, len(todo)))
    else:
        if unreached:
            # some games couldn't be fetched: stay on this season next run
            print("season", s, "- %d game(s) unreachable, will retry next run" % unreached, flush=True)
        else:
            st["backfill_next"] = s - 1 if s > 1 else "done"
            print("season", s, "complete (%d without a Final)" % missing, flush=True)
    save(STATE, st)
    save(POOL, pool)


if __name__ == "__main__":
    {"daily": daily, "backfill": backfill}[sys.argv[1]]()
