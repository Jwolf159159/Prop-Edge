"""Download public data and put every sport in the same two tables: games and player logs."""
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

from .config import CACHE, RAW, SEASONS, STATS
from .mlb_events import parse_file

NFLV = "https://github.com/nflverse/nflverse-data/releases/download"
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
CFBG = "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/schedules/csv"
RETRO = "https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons"
ESPN = {"nba": ("espn_nba", "nba_schedule"), "cbb": ("espn_mens_college_basketball", "mbb_schedule")}


def fetch(url, name, refresh=False):
    """Download once; refresh=True gets it again. Returns None if the file doesn't exist upstream."""
    path = RAW / name
    if path.exists() and not refresh:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(7):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                blob = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (429, 500, 502, 503) or attempt == 6:
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(120, int(wait) if wait.isdigit() else 5 * 2 ** attempt))
        except urllib.error.URLError:
            if attempt == 6:
                raise
            time.sleep(2 * 2 ** attempt)
    path.write_bytes(blob)
    return path


def _newest(seasons, y):
    return y >= max(seasons)


def load_nfl(refresh):
    g = pd.read_csv(fetch(f"{NFLV}/schedules/games.csv", "nfl_games.csv", refresh), low_memory=False)
    g = g[g.season >= 2010]
    games = pd.DataFrame(dict(
        game_id=g.game_id, season=g.season, date=g.gameday, away=g.away_team, home=g.home_team,
        away_pts=g.away_score, home_pts=g.home_score, neutral=(g.location == "Neutral").astype(int),
        spread=g.spread_line, total=g.total_line, home_ml=g.home_moneyline, away_ml=g.away_moneyline))
    parts = []
    for y in SEASONS["nfl"]:
        p = fetch(f"{NFLV}/stats_player/stats_player_week_{y}.parquet", f"nfl_p_{y}.parquet",
                  refresh and _newest(SEASONS["nfl"], y))
        if p:
            parts.append(pd.read_parquet(p))
    d = pd.concat(parts, ignore_index=True)
    d = d[d.position.isin(["QB", "RB", "FB", "WR", "TE"])]
    dates = games.set_index("game_id")
    logs = pd.DataFrame(dict(
        game_id=d.game_id, season=d.season, player_id=d.player_id, player=d.player_display_name,
        pos=d.position.replace("FB", "RB"), team=d.team, opp=d.opponent_team, pass_yds=d.passing_yards,
        pass_tds=d.passing_tds, completions=d.completions, interceptions=d.passing_interceptions,
        pass_att=d.attempts, rush_yds=d.rushing_yards, rush_tds=d.rushing_tds, carries=d.carries,
        receptions=d.receptions, targets=d.targets, rec_yds=d.receiving_yards, rec_tds=d.receiving_tds))
    logs["date"] = logs.game_id.map(dates.date)
    logs["home"] = (logs.team == logs.game_id.map(dates.home)).astype(int)
    return games, logs


def load_espn(sport, refresh):
    tag, sname = ESPN[sport]
    seasons = SEASONS[sport]
    P, T = [], []
    for y in seasons:
        new = refresh and _newest(seasons, y)
        p = fetch(f"{SDV}/{tag}_player_boxscores/player_box_{y}.parquet", f"{sport}_p_{y}.parquet", new)
        t = fetch(f"{SDV}/{tag}_team_boxscores/team_box_{y}.parquet", f"{sport}_t_{y}.parquet", new)
        if p and t:
            P.append(pd.read_parquet(p))
            T.append(pd.read_parquet(t))
    t = pd.concat(T, ignore_index=True)
    h = t[t.team_home_away == "home"]
    games = pd.DataFrame(dict(game_id=h.game_id, season=h.season, date=h.game_date.astype(str),
                              home=h.team_display_name, away=h.opponent_team_display_name,
                              home_pts=h.team_score, away_pts=h.opponent_team_score))
    s = fetch(f"{SDV}/{tag}_schedules/{sname}_{max(seasons)}.parquet", f"{sport}_s_{max(seasons)}.parquet", refresh)
    games["neutral"] = 0
    if s:
        s = pd.read_parquet(s)
        neutral = s.set_index("game_id").neutral_site
        games["neutral"] = games.game_id.map(neutral[~neutral.index.duplicated()]).fillna(False).astype(int)
        up = s[(s.status_type_state == "pre") & ~s.game_id.isin(games.game_id)]
        up = pd.DataFrame(dict(game_id=up.game_id, season=up.season, date=up.game_date.astype(str),
                               home=up.home_display_name, away=up.away_display_name,
                               neutral=up.neutral_site.astype(int)))
        games = pd.concat([games, up], ignore_index=True)
    d = pd.concat(P, ignore_index=True)
    d = d[d.minutes.fillna(0) > 0]
    pos = d.athlete_position_abbreviation.replace({"PG": "G", "SG": "G", "SF": "F", "PF": "F"})
    logs = pd.DataFrame(dict(
        game_id=d.game_id, season=d.season, date=d.game_date.astype(str), player_id=d.athlete_id,
        player=d.athlete_display_name, pos=pos, team=d.team_display_name, opp=d.opponent_team_display_name,
        home=(d.home_away == "home").astype(int), minutes=d.minutes, points=d.points, rebounds=d.rebounds,
        assists=d.assists, threes=d.three_point_field_goals_made, steals=d.steals, blocks=d.blocks,
        turnovers=d.turnovers))
    logs["pra"] = logs.points + logs.rebounds + logs.assists
    return games, logs[logs.pos.isin(["G", "F", "C"])]


def load_cfb(refresh):
    G, P = [], []
    for y in SEASONS["cfb"]:
        new = refresh and _newest(SEASONS["cfb"], y)
        g = fetch(f"{CFBG}/cfb_schedules_{y}.csv", f"cfb_g_{y}.csv", new)
        p = fetch(f"{SDV}/espn_cfb_player_box/player_box_{y}.parquet", f"cfb_p_{y}.parquet", new)
        if g:
            G.append(pd.read_csv(g, low_memory=False))
        if p:
            P.append(pd.read_parquet(p))
    g = pd.concat(G, ignore_index=True)
    date = pd.to_datetime(g.start_date, utc=True, format="mixed").dt.tz_convert("America/New_York")
    done = g.completed.astype(str).str.lower() == "true"
    games = pd.DataFrame(dict(game_id=g.game_id, season=g.season, date=date.dt.strftime("%Y-%m-%d"),
                              away=g.away_team, home=g.home_team, away_pts=g.away_points.where(done),
                              home_pts=g.home_points.where(done), neutral=g.neutral_site.astype(bool).astype(int),
                              home_div=g.home_division, away_div=g.away_division))
    name = {**dict(zip(g.home_id, g.home_team)), **dict(zip(g.away_id, g.away_team))}
    d = pd.concat(P, ignore_index=True)
    d = d[d.category.isin(["passing", "rushing", "receiving"])]
    att = d["completions/passingAttempts"].astype("string").str.split("/", expand=True)
    d = d.assign(completions=pd.to_numeric(att[0], errors="coerce"), pass_att=pd.to_numeric(att[1], errors="coerce"))
    ren = {"passingYards": "pass_yds", "passingTouchdowns": "pass_tds", "interceptions": "interceptions",
           "rushingAttempts": "carries", "rushingYards": "rush_yds", "rushingTouchdowns": "rush_tds",
           "receptions": "receptions", "receivingYards": "rec_yds", "receivingTouchdowns": "rec_tds"}
    d = d.rename(columns=ren)
    cols = ["completions", "pass_att"] + list(ren.values())
    for c in cols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    key = ["game_id", "season", "athlete_id", "athlete_name", "team_id"]
    d = d.dropna(subset=["athlete_id"]).groupby(key, as_index=False)[cols].sum()
    # The feed has no positions, so infer one from how each player is used that season.
    use = d.groupby(["season", "athlete_id"])[["pass_att", "carries", "receptions"]].transform("sum")
    pos = np.where(use.pass_att >= use.carries.clip(lower=8), "QB",
                   np.where(use.carries > use.receptions, "RB", "REC"))
    gm = games.drop_duplicates("game_id").set_index("game_id")
    logs = d.rename(columns={"athlete_id": "player_id", "athlete_name": "player"}).assign(pos=pos)
    logs["team"] = logs.team_id.map(name)
    logs["home"] = (logs.team == logs.game_id.map(gm.home)).astype(int)
    logs["opp"] = np.where(logs.home == 1, logs.game_id.map(gm.away), logs.game_id.map(gm.home))
    logs["date"] = logs.game_id.map(gm.date)
    logs = logs[logs.date.notna() & logs.team.notna()]
    return games.drop_duplicates("game_id"), logs.drop(columns="team_id")


def load_mlb(refresh):
    G, B = [], []
    for y in SEASONS["mlb"]:
        t = fetch(f"{RETRO}/{y}/TEAM{y}", f"mlb/{y}/TEAM{y}", refresh and _newest(SEASONS["mlb"], y))
        if not t:
            continue
        teams = [ln.split(",")[:2] for ln in t.read_text().splitlines() if ln and ln.split(",")[1] in "AN"]
        hands, texts = {}, []
        for code, lg in teams:
            r = fetch(f"{RETRO}/{y}/{code}{y}.ROS", f"mlb/{y}/{code}.ROS")
            e = fetch(f"{RETRO}/{y}/{y}{code}.EV{lg}", f"mlb/{y}/{code}.EV{lg}")
            if r:
                for ln in r.read_text(encoding="latin-1").splitlines():
                    q = ln.split(",")
                    if len(q) >= 5:
                        hands[q[0]] = (q[3], q[4])
            if e:
                texts.append(e.read_text(encoding="latin-1"))
        for txt in texts:
            for game, b, p in parse_file(txt, hands):
                game["season"] = y
                G.append(game)
                for r in b + p:
                    B.append({**r, "game_id": game["game_id"], "season": y, "date": game["date"]})
    games = pd.DataFrame(G).assign(neutral=0)
    games.loc[games.home_pts == games.away_pts, ["home_pts", "away_pts"]] = np.nan
    return games, pd.DataFrame(B)


def load(sport, refresh=False, rebuild=False):
    gp, lp = CACHE / f"{sport}_games.parquet", CACHE / f"{sport}_logs.parquet"
    if gp.exists() and lp.exists() and not (refresh or rebuild):
        return pd.read_parquet(gp), pd.read_parquet(lp)
    fn = {"nfl": load_nfl, "cfb": load_cfb, "mlb": load_mlb}.get(sport)
    games, logs = fn(refresh) if fn else load_espn(sport, refresh)
    need = {c for s in STATS[sport].values() for c in s[:2] if c}
    for c in need:
        logs[c] = pd.to_numeric(logs[c], errors="coerce").fillna(0).astype(float)
    logs["player_id"] = logs.player_id.astype(str)
    for df in (games, logs):
        df["game_id"] = df.game_id.astype(str)
        df["date"] = pd.to_datetime(df.date)
    games = games.sort_values(["date", "game_id"]).reset_index(drop=True)
    logs = logs.sort_values(["date", "game_id", "player_id"]).reset_index(drop=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    games.to_parquet(gp)
    logs.to_parquet(lp)
    return games, logs
