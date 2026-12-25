# propedge: the model in one file

Two models share the same data. One estimates how likely a team is to win. The other estimates how likely a player is to go over a line.

## How a prop prediction is made

1. **Baseline.** Expected opportunity (minutes, attempts, targets) times the player's rate per opportunity. Recent games count more.
2. **Matchup.** What this defense allows to that position, compared with what those same players normally do.
3. **Game environment.** How many points the team model expects his team to score (the betting line for the NFL), plus home or away. Teammates being out raises the players who are left.  NFL rain, snow and wind also lower passing and receiving.
4. **Combine.** `projection = exp(a + b1*log(baseline) + b2*log(matchup) + b3*log(team scoring) + b4*home + b5*weather + b6*teammates out)`. The weights are learned from past seasons, one set per stat.
5. **Chance.** Past results show how widely players scatter around their projection. That turns a projection into a chance of clearing the line.
6. **Bet check.** `final chance = market + weight x (model - market)`, then `EV = final chance / cost - 1`.

## Worked example: C.J. Stroud over 20.5 completions at +100, rain and 12 mph wind

| Step | Number |
|---|---|
| Baseline completions | 24.0 |
| Matchup effect (Eagles defense) | +2.0% |
| Weather effect | -11.3% |
| Projection | 21.3 |
| Model chance of 21 or more | 52.1% |
| Market chance, vig removed | 47.1% |
| Final chance (halfway between) | 49.6% |
| Cost at +100 | 0.500 |
| EV | -0.8% |
| EV if the weather had been left out | +16.4% |

The forecast has to be typed in, and so do basketball injuries.

### Learned weights for NFL completions

| Input | Weight |
|---|---|
| Player baseline | 1.040 |
| Matchup (defense) | 0.459 |
| Expected team scoring | -0.016 |
| Home game | 0.030 |
| Weather | 1.048 |

A weight of 1 on the baseline would mean trusting it fully. Below 1 pulls extreme players back toward average.

## How a team prediction is made

Every team has a scoring rating and a points-allowed rating, updated after each game and partly reset each season. The gap between expected scores, divided by how much real margins vary, gives the win chance. MLB also rates the starting pitchers.

| Sport | How fast ratings move | Kept into new season | Home edge |
|---|---|---|---|
| NFL | 0.044 | 70% | 2.1 |
| College football | 0.108 | 85% | 3.4 |
| NBA | 0.036 | 70% | 1.7 |
| College basketball | 0.09 | 85% | 4.2 |
| MLB | 0.006 | 85% | 0.16 |

## How it tested

Scored on recent seasons the model was not fit on.

| Sport | Games | Winners picked | Props that beat the no-matchup version |
|---|---|---|---|
| NFL | 506 | 62.8% | 6 of 10 stats |
| College football | 4,743 | 75.2% | 5 of 8 stats |
| NBA | 1,779 | 67.3% | 8 of 8 stats |
| College basketball | 9,055 | 75.1% | 8 of 8 stats |
| MLB | 4,856 | 56.0% | 9 of 9 stats |

**Your matchup idea:** top players against the defenses that allow the most and the fewest, compared with their projection. This covers all seasons of data.

| Sport | vs most allowed | vs fewest allowed |
|---|---|---|
| NFL | +1.8% | -7.9% |
| College football | +3.2% | -5.9% |
| NBA | +2.3% | -2.3% |
| College basketball | +4.3% | -5.9% |
| MLB | +3.0% | -4.2% |

**What each input is worth.** Higher means predictions get worse without it.

| Sport | Teammates out | Weather | Matchup | Team scoring | Home |
|---|---|---|---|---|---|
| NFL | 40 | 23 | 9 | 13 | 0 |
| College football | not used | not used | 5 | 36 | 3 |
| NBA | 46 | not used | 10 | 3 | 0 |
| College basketball | 18 | not used | 14 | 7 | 2 |
| MLB | not used | not used | 11 | -0 | 3 |

**Against real closing lines (NFL team bets, 2012 on):** -7.5% ROI over 2,410 simulated bets with the model at half weight. The NFL team weight is 0 in this code for that reason. No past prop prices were available, so prop profit is untested.

## Code

### config.py

Stats tracked, settings and betting rules.

```python
"""What each sport tracks. Edit here to add a stat or change a setting."""
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CACHE = ROOT / "data" / "cache"
RESULTS = ROOT / "results"

# stat: (column, opportunity column or None, positions, kind)
# kind "count" uses a negative binomial, "yards" uses the observed spread of results
_BALL = {s: (s, "minutes", ["G", "F", "C"], "count")
         for s in ["points", "rebounds", "assists", "threes", "steals", "blocks", "turnovers", "pra"]}

STATS = {
    "nfl": {
        "pass_yds": ("pass_yds", "pass_att", ["QB"], "yards"),
        "pass_tds": ("pass_tds", "pass_att", ["QB"], "count"),
        "completions": ("completions", "pass_att", ["QB"], "count"),
        "interceptions": ("interceptions", "pass_att", ["QB"], "count"),
        "rush_yds": ("rush_yds", "carries", ["QB", "RB"], "yards"),
        "rush_tds": ("rush_tds", "carries", ["QB", "RB"], "count"),
        "carries": ("carries", None, ["QB", "RB"], "count"),
        "receptions": ("receptions", "targets", ["RB", "WR", "TE"], "count"),
        "rec_yds": ("rec_yds", "targets", ["RB", "WR", "TE"], "yards"),
        "rec_tds": ("rec_tds", "targets", ["RB", "WR", "TE"], "count"),
    },
    "cfb": {
        "pass_yds": ("pass_yds", "pass_att", ["QB"], "yards"),
        "pass_tds": ("pass_tds", "pass_att", ["QB"], "count"),
        "interceptions": ("interceptions", "pass_att", ["QB"], "count"),
        "rush_yds": ("rush_yds", "carries", ["QB", "RB"], "yards"),
        "rush_tds": ("rush_tds", "carries", ["QB", "RB"], "count"),
        "receptions": ("receptions", None, ["RB", "REC"], "count"),
        "rec_yds": ("rec_yds", None, ["RB", "REC"], "yards"),
        "rec_tds": ("rec_tds", None, ["RB", "REC"], "count"),
    },
    "nba": dict(_BALL),
    "cbb": dict(_BALL),
    "mlb": {
        # Batters are grouped by the side they hit from against that day's starter.
        "hits": ("hits", "pa", ["LHB", "RHB"], "count"),
        "total_bases": ("total_bases", "pa", ["LHB", "RHB"], "count"),
        "home_runs": ("home_runs", "pa", ["LHB", "RHB"], "count"),
        "bat_strikeouts": ("bat_strikeouts", "pa", ["LHB", "RHB"], "count"),
        "bat_walks": ("bat_walks", "pa", ["LHB", "RHB"], "count"),
        # Starting pitchers: the "defense" is the lineup they face.
        "pit_strikeouts": ("pit_strikeouts", "bf", ["SP"], "count"),
        "pit_walks": ("pit_walks", "bf", ["SP"], "count"),
        "pit_hits": ("pit_hits", "bf", ["SP"], "count"),
        "pit_outs": ("pit_outs", None, ["SP"], "count"),
    },
}

# hl_opp / hl_rate: half-life in games for playing time and for per-chance rate
# k_rate: how many average games of league-typical play a player is blended with
# hl_def / k_def: the same two ideas for what a defense allows
PARAMS = {
    "nfl": dict(hl_opp=4, hl_rate=12, k_rate=3, hl_def=10, k_def=6, active_days=16),
    "cfb": dict(hl_opp=3, hl_rate=10, k_rate=3, hl_def=8, k_def=5, active_days=40),
    "nba": dict(hl_opp=6, hl_rate=30, k_rate=4, hl_def=30, k_def=12, active_days=10),
    "cbb": dict(hl_opp=5, hl_rate=20, k_rate=4, hl_def=20, k_def=8, active_days=14),
    "mlb": dict(hl_opp=8, hl_rate=90, k_rate=25, hl_def=60, k_def=25, active_days=14),
}

_now = dt.date.today()
_fall = _now.year if _now.month >= 8 else _now.year - 1        # football season is named for its first year
_hoops = _now.year + 1 if _now.month >= 10 else _now.year      # basketball for its last
SEASONS = {"nfl": range(2021, _fall + 1), "cfb": range(2023, _fall + 1), "nba": range(2023, _hoops + 1),
           "cbb": range(2023, _hoops + 1), "mlb": range(2023, _now.year + 1)}
SPORTS = list(STATS)
# A defense is only ranked after this many games (also drops small-school one-off opponents)
MIN_DEF_GAMES = {"nfl": 4, "cfb": 4, "nba": 10, "cbb": 6, "mlb": 20}

# Betting rules, matching Justin's existing daily check
MIN_EV_TEAM, MIN_EV_PROP = 0.02, 0.03
# final chance = market fair + weight * (model - market fair)
PROP_WEIGHT = 0.5
# NFL is 0 because the backtest found any weight on this model made closing-line bets worse.
# The other sports have no price history here, so 0.5 is the existing rule, not a tested number.
TEAM_WEIGHT = {"nfl": 0.0, "cfb": 0.5, "nba": 0.5, "cbb": 0.5, "mlb": 0.5}
KELLY_FRACTION, UNIT, MAX_UNITS = 0.25, 0.02, 1.0
```

### features.py

Player baselines and the matchup engine.

```python
"""Pre-game numbers for every player and every defense. Each row only uses earlier dates."""
import numpy as np
import pandas as pd

from .config import MIN_DEF_GAMES, PARAMS, STATS


def _ewm_state(df, keys, cols, hl):
    """Decayed mean and decayed game count of earlier rows within each group, plus the current values."""
    g = df.groupby(keys, sort=False, observed=True)
    mean = g[cols].ewm(halflife=hl, adjust=True).mean()
    mean.index = mean.index.get_level_values(-1)
    mean = mean.reindex(df.index)
    n = g.cumcount() + 1
    a = 0.5 ** (1 / hl)
    w = (1 - a ** n) / (1 - a)
    return mean, w, n


def player_state(logs, sport):
    """Per-player rolling opportunity and rate, as they stood after each game."""
    P = PARAMS[sport]
    logs = logs.sort_values(["date", "game_id", "player_id"]).reset_index(drop=True)
    cols = sorted({c for s in STATS[sport].values() for c in s[:2] if c})
    logs["one"] = 1.0
    if sport == "mlb":   # a hitter keeps one history no matter which side he hits from
        logs["role"] = np.where(logs.pos == "SP", "SP", "BAT")
        keys = ["player_id", "role"]
    else:
        keys = ["player_id"]
    fast, _, n = _ewm_state(logs, keys, cols, P["hl_opp"])
    slow, w, _ = _ewm_state(logs, keys, cols, P["hl_rate"])
    return logs, keys, fast, slow, w, n


def pos_means(logs, cols):
    """League average per game by position using only earlier dates."""
    d = logs.groupby(["pos", "date"], observed=True)[cols + ["one"]].sum().sort_index()
    c = d.groupby(level=0).cumsum()
    prev = c.groupby(level=0).shift(1)
    prev = prev.groupby(level=0).bfill()     # first day of data only
    return prev[cols].div(prev.one, axis=0)


def project(stat, sport, fast, slow, w, pm):
    """Expected stat = expected opportunity x blended rate."""
    col, opp, _, _ = STATS[sport][stat]
    k = PARAMS[sport]["k_rate"]
    if opp is None:
        # Weight recent games, then blend with the position average while the sample is small.
        m = 0.5 * fast[col] + 0.5 * slow[col]
        return (w * m + k * 0.5 * pm[col]) / (w + k * 0.5), pd.Series(1.0, index=w.index)
    rate = (w * slow[col] + k * pm[col]) / (w * slow[opp] + k * pm[opp])
    n0 = 1.0
    o = (w * fast[opp] + n0 * pm[opp]) / (w + n0)
    return o * rate, o


def build(logs, sport):
    """Baseline projection for each past player-game (column b_<stat>)."""
    logs, keys, fast, slow, w, n = player_state(logs, sport)
    cols = list(fast.columns)
    g = logs.groupby(keys, sort=False, observed=True)
    pf = fast.groupby([logs[k] for k in keys], sort=False).shift(1)
    ps = slow.groupby([logs[k] for k in keys], sort=False).shift(1)
    pw = w.groupby([logs[k] for k in keys], sort=False).shift(1).fillna(0)
    pm = pos_means(logs, cols)
    pm = pm.reindex(pd.MultiIndex.from_frame(logs[["pos", "date"]]))
    pm.index = logs.index
    pf, ps = pf.fillna(pm), ps.fillna(pm)
    out = logs.copy()
    out["n_prev"] = g.cumcount()
    for st in STATS[sport]:
        out["b_" + st], out["o_" + st] = project(st, sport, pf, ps, pw, pm)
    return out


def _allowed(df, key, sport):
    """After each game: how much each defense allows vs what those players normally produce."""
    P = PARAMS[sport]
    recs = []
    for st, (col, _, positions, _) in STATS[sport].items():
        d = df[df.pos.isin(positions) & (df[key] != "")]
        t = d.groupby([key, "season", "pos", "date"], observed=True).agg(y=(col, "sum"), b=("b_" + st, "sum")).reset_index()
        t["stat"] = st
        recs.append(t.rename(columns={key: "team"}))
    t = pd.concat(recs, ignore_index=True).sort_values(["stat", "team", "season", "pos", "date"]).reset_index(drop=True)
    grp = ["stat", "team", "season", "pos"]
    m, w, n = _ewm_state(t, grp, ["y", "b"], P["hl_def"])
    t["per_game"] = t.groupby(grp, sort=False).y.cumsum() / n
    t["games"] = n
    t["adj"] = (w * m.y + P["k_def"] * m.b) / (w * m.b + P["k_def"] * m.b).clip(lower=1e-6)
    return t


def rank_table(t, sport, asof=None, min_games=None):
    """Latest value per team, ranked. rank_most 1 = allows the most."""
    if asof is not None:
        t = t[t.date < pd.Timestamp(asof)]
    last = t[t.season == t.season.max()].groupby(["stat", "pos", "team"], observed=True).tail(1).copy()
    need = MIN_DEF_GAMES[sport] if min_games is None else min_games
    last = last[last.games >= need].copy()
    g = last.groupby(["stat", "pos"], observed=True)
    last["factor"] = last.adj / g.adj.transform("mean")
    last["rank_most"] = g.per_game.rank(ascending=False, method="min").astype(int)
    last["adj_rank_most"] = g.factor.rank(ascending=False, method="min").astype(int)
    last["teams"] = g.per_game.transform("size")
    return last


def matchup_history(df, sport, key="opp", min_games=None):
    """Pre-game factor and rank of the opposing defense for every past player-game."""
    t = _allowed(df, key, sport)
    need = MIN_DEF_GAMES[sport] if min_games is None else min_games
    out = {}
    for st, (_, _, positions, _) in STATS[sport].items():
        s = t[t.stat == st]
        for pos in positions:
            for season, q in s[s.pos == pos].groupby("season"):
                dates = pd.DatetimeIndex(sorted(q.date.unique()))
                sh = lambda c: q.pivot_table(index="date", columns="team", values=c).reindex(dates).ffill().shift(1)
                adj, raw, gm = sh("adj"), sh("per_game"), sh("games")
                ok = gm >= need
                fac = adj.div(adj.where(ok).mean(axis=1), axis=0)
                rk = raw.where(ok).rank(axis=1, pct=True)          # 1.0 = allows the most
                z = pd.DataFrame({"f": fac.stack(future_stack=True), "r": rk.stack(future_stack=True),
                                  "g": gm.stack(future_stack=True)})
                z.index.names = ["date", "team"]
                out[(st, pos, season)] = z
    frames = []
    for (st, pos, season), z in out.items():
        frames.append(z.reset_index().assign(stat=st, pos=pos))
    h = pd.concat(frames, ignore_index=True)
    return h, t


def attach(df, hist, stat, key="opp", sfx=""):
    h = hist[hist.stat == stat][["date", "team", "pos", "f", "r", "g"]]
    h = h.rename(columns={"team": key, "f": "f" + sfx, "r": "r" + sfx, "g": "g" + sfx})
    return df.merge(h, on=["date", key, "pos"], how="left")
```

### absences.py

Teammates who are out.

```python
"""Teammates who are out: how much of a team's usual production has to come from someone else."""
import numpy as np
import pandas as pd

BACK = {"nfl": 3, "nba": 4, "cbb": 4}       # a teammate counts if he played in the team's last few games
MIN_MINUTES = {"nba": 12, "cbb": 10}        # bench players sitting out is noise
SKILL = ["RB", "WR", "TE"]
NFL_USE = {"rush_yds": ("carries", ["RB"]), "rush_tds": ("carries", ["RB"]), "carries": ("carries", ["RB"]),
           "receptions": ("receptions", SKILL), "rec_yds": ("receptions", SKILL), "rec_tds": ("receptions", SKILL)}
HOOPS_USE = {"steals": "minutes", "blocks": "minutes", "turnovers": "minutes"}


def source(stat, sport):
    """Which production going missing matters for this stat, or None."""
    if sport == "nfl":
        return NFL_USE.get(stat, (None,))[0]
    return HOOPS_USE.get(stat, stat) if sport in BACK else None


def vacancy(df, sport, ruled_out=None):
    """For each team and game, the share of usual production that is missing.

    NFL uses the official Out and Doubtful list. Basketball uses who did not play, limited to rotation players.
    """
    if sport not in BACK:
        return None
    if sport == "nfl":
        cols = {"carries": df.b_carries.where(df.pos == "RB", 0), "receptions": df.b_receptions.where(df.pos.isin(SKILL), 0)}
    else:
        cols = {s: df["b_" + s].where(df.o_points >= MIN_MINUTES[sport], 0) for s in
                ["points", "rebounds", "assists", "threes", "pra"]}
        cols["minutes"] = df.o_points.where(df.o_points >= MIN_MINUTES[sport], 0)
    names = list(cols)
    val = np.column_stack([cols[c].fillna(0).values for c in names])
    outs = {}
    if ruled_out is not None:
        for gid, team, pid in ruled_out[["game_id", "team", "player_id"]].itertuples(index=False):
            outs.setdefault((gid, team), set()).add(pid)
    d = pd.DataFrame(dict(team=df.team.values, season=df.season.values, date=df.date.values, game_id=df.game_id.values,
                          pid=df.player_id.values, row=np.arange(len(df))))
    d = d.sort_values(["team", "season", "date", "game_id"], kind="stable")
    rec = []
    for (team, _), t in d.groupby(["team", "season"], sort=False):
        recent = []                                       # one dict of player -> row for each of the last few games
        for gid, q in t.groupby("game_id", sort=False):
            now = dict(zip(q.pid, q.row))
            if recent:
                last = {}
                for g in recent:
                    last.update(g)
                gone = outs.get((gid, team), set()) if sport == "nfl" else set(last) - set(now)
                gone = [last[p] for p in gone if p in last]
                if gone:
                    total = val[list(last.values())].sum(0)
                    share = np.divide(val[gone].sum(0), total, out=np.zeros(len(names)), where=total > 0)
                    rec.append((gid, team, *np.minimum(share, .8)))
            recent = (recent + [now])[-BACK[sport]:]
    return pd.DataFrame(rec, columns=["game_id", "team"] + ["v_" + n for n in names])
```

### weather.py

NFL weather effects and forecasts.

```python
"""NFL weather: past conditions for fitting, and forecasts passed in for upcoming games."""
from pathlib import Path

import pandas as pd

HISTORY = Path(__file__).with_name("nfl_weather.csv")
WIND_FROM = 8           # mph; lighter wind made no difference

# Change in log(stat) for a wet game, and for each 10 mph of wind above WIND_FROM.
# Measured on 2013-2024 games. Rushing and interceptions are left out: weather did not improve them in testing.
EFFECTS = {"pass_yds": (-.098, -.111), "pass_tds": (-.148, -.167), "completions": (-.087, -.068),
           "receptions": (-.122, -.045), "rec_yds": (-.134, -.090), "rec_tds": (-.178, -.159)}
TOTAL_POINTS = (-4.5, -4.9)     # the same two effects on both teams' combined score

WET = r"rain|shower|snow|drizzl|sleet|flurr|storm|wintry"
NOT_WET = r"chance|threat|possible|no rain|forecast|expected|indoor|ended|stopped"


def from_pbp(path):
    """One row per game from an nflverse play-by-play file."""
    d = pd.read_parquet(path, columns=["game_id", "season", "weather", "temp", "wind", "roof"]).drop_duplicates("game_id")
    text = d.weather.fillna("")
    desc = text.str.extract(r"^(.*?)\s*(?:Temp:|$)")[0].str.lower()
    inside = d.roof.isin(["dome", "closed"])
    wind = pd.to_numeric(text.str.extract(r"Wind:.*?(\d+)")[0]).fillna(d.wind)
    temp = pd.to_numeric(text.str.extract(r"Temp:\s*(-?\d+)")[0]).fillna(d.temp)
    wet = desc.str.contains(WET) & ~desc.str.contains(NOT_WET) & ~inside
    return pd.DataFrame(dict(game_id=d.game_id, season=d.season, indoor=inside.astype(int), temp=temp.where(~inside),
                             wind=wind.where(~inside & (wind <= 45)), wet=wet.astype(int)))


def windy(mph):
    return (pd.Series(mph, dtype=float).fillna(0) - WIND_FROM).clip(lower=0) / 10


def add_history(games, newest=None):
    h = pd.read_csv(HISTORY)
    if newest is not None:
        n = from_pbp(newest)
        h = pd.concat([h[~h.game_id.isin(n.game_id)], n])
    h = h.drop_duplicates("game_id").set_index("game_id")
    x = h.reindex(games.game_id)
    return games.assign(wet=x.wet.fillna(0).values, windy=windy(x.wind.values).values)


def parse(items):
    """['PHI=rain,12', 'CHI=clear,18'] -> {home team: (wet, windy)}"""
    out = {}
    for it in items or []:
        try:
            team, rest = it.split("=", 1)
            sky, mph = (rest.split(",") + ["0"])[:2]
            mph = float(mph)
        except ValueError:
            raise SystemExit(f"Can't read --weather {it!r}. Use HOME=conditions,wind such as PHI=rain,12")
        if not 0 <= mph <= 80:
            raise SystemExit("Wind should be in mph, between 0 and 80")
        is_wet = pd.Series([sky.lower()]).str.contains(WET)[0]
        out[team.strip()] = (float(is_wet), float(windy([mph])[0]))
    return out


def apply(games, forecast, ids):
    """Put a forecast on the upcoming games being priced."""
    games = games.copy()
    for team, (w, v) in (forecast or {}).items():
        m = games.game_id.isin(ids) & (games.home == team)
        if not m.any():
            raise SystemExit(f"--weather: {team} is not a home team on this slate")
        games.loc[m, ["wet", "windy"]] = [w, v]
    return games
```

### props.py

Prop model: weights, scatter and chances.

```python
"""Player prop model: projection x matchup x game environment, then a chance for any line."""
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

from .config import STATS
from .features import attach, build, matchup_history, rank_table
from . import teams
from .weather import EFFECTS
from . import absences
from .data import ruled_out

FEATS = ["log_proj", "log_match", "log_sp", "log_env", "home", "log_wx", "log_vac"]
AVG_POINTS = 22.5       # average NFL team total
# Only players with a real role get a prop, so fit and test on those rows
MIN_PROJ = {"points": 6, "rebounds": 2.5, "assists": 1.5, "threes": .7, "steals": .5, "blocks": .4, "turnovers": .8,
            "pra": 10, "pass_yds": 120, "pass_tds": .6, "completions": 10, "interceptions": .3, "rush_yds": 15,
            "rush_tds": .15, "carries": 4, "receptions": 1.5, "rec_yds": 15, "rec_tds": .1, "hits": .6,
            "total_bases": .9, "home_runs": .06, "bat_strikeouts": .5, "bat_walks": .2, "pit_strikeouts": 2.5,
            "pit_walks": .8, "pit_hits": 2.5, "pit_outs": 9}
MIN_PREV = {"nfl": 4, "cfb": 3, "nba": 8, "cbb": 5, "mlb": 10}


def env_table(games, sport):
    """Expected team score for each game, as a share of the league average that day."""
    g, _ = teams.run(games, sport)
    e = pd.concat([g[["game_id", "home"]].set_axis(["game_id", "team"], axis=1).assign(env=g.exp_home / g.mu),
                   g[["game_id", "away"]].set_axis(["game_id", "team"], axis=1).assign(env=g.exp_away / g.mu)])
    e = e.drop_duplicates(["game_id", "team"])
    if "total" in games:       # NFL: betting-market points replace the ratings where a line exists
        x = games.drop_duplicates("game_id").set_index("game_id")
        r, home = x.reindex(e.game_id), e.team.values == x.home.reindex(e.game_id).values
        pts = (r.total.values + np.where(home, 1, -1) * r.spread.values) / 2
        e["env"] = np.where(np.isfinite(pts), pts / AVG_POINTS, e.env)
    if "wet" in games:
        e = e.merge(games.drop_duplicates("game_id")[["game_id", "wet", "windy"]], on="game_id", how="left")
    return e, g


def frame(df, hist, stat, sport, env, hist_sp=None, vac=None):
    col, _, positions, _ = STATS[sport][stat]
    d = df[df.pos.isin(positions)]
    d = attach(d, hist, stat)
    d = d.merge(env, on=["game_id", "team"], how="left")
    src = absences.source(stat, sport)
    d["vac"] = 0.0
    if vac is not None and src:
        v = vac[["game_id", "team", "v_" + src]].rename(columns={"v_" + src: "vac"})
        d = d.drop(columns="vac").merge(v, on=["game_id", "team"], how="left")
        d["vac"] = d.vac.fillna(0).where(d.pos != "QB", 0)
    d["f_sp"] = np.nan
    if hist_sp is not None and stat in hist_sp.stat.unique():
        d = attach(d.drop(columns="f_sp"), hist_sp, stat, key="opp_sp", sfx="_sp")
    d["y"], d["proj"] = d[col], d["b_" + stat].clip(lower=1e-3)
    return add_feats(d, stat)


def add_feats(d, stat):
    d["log_proj"] = np.log(d.proj)
    d["log_match"] = np.log(d.f.fillna(1).clip(.4, 2.5))
    d["log_sp"] = np.log(d.f_sp.fillna(1).clip(.4, 2.5))
    d["log_env"] = np.log(d.env.fillna(1).clip(.4, 2))
    d["log_vac"] = -np.log(1 - d.vac) if "vac" in d else 0.0
    a, b = EFFECTS.get(stat, (0, 0)) if "wet" in d else (0, 0)
    d["log_wx"] = a * d.wet.fillna(0) + b * d.windy.fillna(0) if a else 0.0
    return d


def usable(d, stat, sport):
    return d[(d.proj >= MIN_PROJ[stat]) & (d.n_prev >= MIN_PREV[sport])]


def fit_glm(d, feats=FEATS, ridge=1.0):
    """Poisson regression of the stat on the features (Newton steps, light ridge)."""
    X = np.column_stack([np.ones(len(d))] + [d[f].values for f in feats])
    y = d.y.clip(lower=0).values
    b = np.zeros(X.shape[1])
    b[1] = 1.0
    b[0] = np.log(y.mean() / np.exp(X @ b).mean())
    prior = np.zeros(X.shape[1])
    prior[1] = 1.0
    if "log_wx" in feats:
        prior[1 + feats.index("log_wx")] = b[1 + feats.index("log_wx")] = 1.0    # start from the measured effect
    R = np.eye(X.shape[1]) * ridge
    R[0, 0] = 0
    for _ in range(25):
        mu = np.exp((X @ b).clip(-8, 8))
        scale = max(1.0, (((y - mu) ** 2) / mu).mean())
        H = (X.T * mu) @ X / scale + R
        step = np.linalg.solve(H, X.T @ (y - mu) / scale - R @ (b - prior))
        b += step
        if np.abs(step).max() < 1e-7:
            break
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return dict(feats=list(feats), b=b, se=se)


def mean_of(m, d):
    X = np.column_stack([np.ones(len(d))] + [d[f].values for f in m["feats"]])
    return np.exp((X @ m["b"]).clip(-8, 8))


def fit_spread(y, mu, kind, bins=4):
    """How widely results scatter around the projection, by size of projection."""
    q = np.quantile(mu, np.linspace(0, 1, bins + 1))[1:-1]
    k = np.searchsorted(q, mu)
    centers = [float(mu[k == i].mean()) for i in range(bins)]
    if kind == "count":
        a = [max(1e-4, float((((y - mu) ** 2 - mu)[k == i]).mean() / (mu[k == i] ** 2).mean())) for i in range(bins)]
        return dict(kind=kind, centers=centers, alpha=a)
    grid = np.linspace(.002, .998, 250)
    return dict(kind=kind, centers=centers, q=[np.quantile((y / mu)[k == i], grid) for i in range(bins)], grid=grid)


def p_over(line, mu, sp):
    """Chance of finishing above the line. At a whole-number line a tie is a push, not a win."""
    line, mu = np.broadcast_arrays(np.asarray(line, float), np.asarray(mu, float))
    c = np.array(sp["centers"])
    if sp["kind"] == "count":
        a = np.interp(mu, c, sp["alpha"])
        n = 1 / a
        return np.where(a < 1e-3, poisson.sf(np.floor(line), mu), nbinom.sf(np.floor(line), n, n / (n + mu)))
    each = np.stack([1 - np.interp((line + .001) / mu, q, sp["grid"], left=0, right=1) for q in sp["q"]])
    pos = np.interp(mu, c, np.arange(len(c)))
    lo = np.floor(pos).astype(int)
    hi = np.minimum(lo + 1, len(c) - 1)
    t = pos - lo
    idx = np.arange(mu.size)
    e = each.reshape(len(c), -1)
    return ((1 - t.ravel()) * e[lo.ravel(), idx] + t.ravel() * e[hi.ravel(), idx]).reshape(mu.shape)


def fit(d, stat, sport, feats=FEATS):
    kind = STATS[sport][stat][3]
    feats = [f for f in feats if f not in ("log_wx", "log_vac") or d[f].any()]
    m = fit_glm(d, feats)
    for f in ("log_match", "log_sp"):       # a matchup that points the wrong way is noise: leave it out
        if f in m["feats"] and m["b"][1 + m["feats"].index(f)] < 0:
            feats = [x for x in feats if x != f]
            m = fit_glm(d, feats)
    mu = mean_of(m, d)
    m["spread"] = fit_spread(d.y.values, mu, kind)
    m["match_exp"] = float(m["b"][1 + feats.index("log_match")]) if "log_match" in feats else 0.0
    return m


def prepare(games, logs, sport, out_now=None):
    df = build(logs, sport)
    env, g = env_table(games, sport)
    hist, allowed = matchup_history(df, sport)
    hist_sp = allowed_sp = None
    if sport == "mlb":
        b = df[df.pos != "SP"]
        hist_sp, allowed_sp = matchup_history(b.assign(pos=b.pos), sport, key="opp_sp", min_games=6)
    out = ruled_out(sport)
    if out_now is not None and out is not None:
        out = pd.concat([out, out_now], ignore_index=True)
    vac = absences.vacancy(df, sport, out)
    return dict(df=df, vac=vac, env=env, games=g, hist=hist, allowed=allowed,
                hist_sp=hist_sp, allowed_sp=allowed_sp)
```

### teams.py

Team ratings and win chances.

```python
"""Team ratings: each team has a scoring strength and a scoring-allowed strength, updated game by game."""
import numpy as np
import pandas as pd
from scipy.stats import norm

# lr: how fast ratings move, carry: share kept into a new season, sp: starting pitcher learning rate
SETTINGS = {   # chosen on seasons before the test season only (see README)
    "nfl": dict(lr=.044, carry=.70, hfa=2.1, sp=0),
    "cfb": dict(lr=.108, carry=.85, hfa=3.4, sp=0),
    "nba": dict(lr=.036, carry=.70, hfa=1.7, sp=0),
    "cbb": dict(lr=.090, carry=.85, hfa=4.2, sp=0),
    "mlb": dict(lr=.006, carry=.85, hfa=.16, sp=.02),
}


def run(games, sport, **over):
    """Walk through games in order. Returns games with pre-game expected scores, and final ratings."""
    S = {**SETTINGS[sport], **over}
    g = games.sort_values(["date", "game_id"]).reset_index(drop=True)
    played = g.home_pts.notna() & g.away_pts.notna()
    off, dfn, sp, seen = {}, {}, {}, {}
    mu = float(g.loc[played, ["home_pts", "away_pts"]].head(500).mean().mean())
    eh, ea, ng, mus = np.zeros(len(g)), np.zeros(len(g)), np.zeros(len(g), int), np.zeros(len(g))
    dates, pending = g.date.values, 0.0
    has_sp = S["sp"] > 0 and "home_sp" in g
    season = None
    cols = ["home", "away", "home_pts", "away_pts", "season", "neutral"]
    for i, (h, a, hp, ap, yr, neu) in enumerate(g[cols].itertuples(index=False)):
        if i and dates[i] != dates[i - 1]:      # league average only moves once a day is over
            mu, pending = mu + pending, 0.0
        mus[i] = mu
        if yr != season:
            for d in (off, dfn):
                for t in d:
                    d[t] *= S["carry"]
            seen, season = {}, yr
        hf = 0 if neu else S["hfa"]
        oh, oa, dh, da = off.get(h, 0), off.get(a, 0), dfn.get(h, 0), dfn.get(a, 0)
        sh = sa = 0
        if has_sp:
            ph, pa = g.at[i, "home_sp"], g.at[i, "away_sp"]
            sh, sa = sp.get(ph, 0), sp.get(pa, 0)
        eh[i], ea[i] = mu + oh + da + hf / 2 + sa, mu + oa + dh - hf / 2 + sh
        ng[i] = min(seen.get(h, 0), seen.get(a, 0))
        if not played[i]:
            continue
        e1, e2 = hp - eh[i], ap - ea[i]
        # learn faster early in a season, slower once a team has a track record
        kh = S["lr"] * (1 + 1.5 / (1 + seen.get(h, 0) / 3))
        ka = S["lr"] * (1 + 1.5 / (1 + seen.get(a, 0) / 3))
        off[h], dfn[a] = oh + kh * e1, da + ka * e1
        off[a], dfn[h] = oa + ka * e2, dh + kh * e2
        if has_sp:
            sp[pa] = sa * .995 + S["sp"] * e1
            sp[ph] = sh * .995 + S["sp"] * e2
        pending += 0.0008 * (e1 + e2) / 2
        seen[h], seen[a] = seen.get(h, 0) + 1, seen.get(a, 0) + 1
    g["exp_home"], g["exp_away"], g["min_games"], g["mu"] = eh, ea, ng, mus
    g["exp_margin"] = eh - ea
    return g, dict(off=off, dfn=dfn, sp=sp, mu=mu + pending, hfa=S["hfa"])


def fit_sigma(g):
    """Best spread of real margins around the expected margin, for win chances."""
    d = g[g.home_pts.notna() & (g.home_pts != g.away_pts)]
    m, w = d.exp_margin.values, (d.home_pts > d.away_pts).values
    grid = np.linspace(.5, 2.5, 81) * np.std(d.home_pts - d.away_pts)
    ll = [np.log(np.where(w, norm.cdf(m / s), norm.cdf(-m / s)).clip(1e-6)).mean() for s in grid]
    return float(grid[int(np.argmax(ll))])
```

### betting.py

Fees, EV and stake size.

```python
"""Prices, expected value and stake size."""
from .config import KELLY_FRACTION, MAX_UNITS, UNIT


def cost_kalshi(cents):
    """All-in cost of a $1 contract, trading fee included. Price in cents."""
    c = cents / 100
    return c + 0.07 * c * (1 - c)


def price_from_cost(cost, venue):
    """Worst price to accept for a given all-in cost."""
    if venue == "kalshi":
        return ((1.07 - (1.07 ** 2 - 0.28 * cost) ** .5) / 0.14) * 100
    return -100 * cost / (1 - cost) if cost >= .5 else 100 * (1 - cost) / cost


def cost_american(odds):
    return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)


def fair_prob(price, other, venue):
    """Market's chance for our side with the bookmaker's cut removed."""
    imp = (lambda x: x / 100) if venue == "kalshi" else cost_american
    if other is not None:
        a, b = imp(price), imp(other)
        return a / (a + b)
    # Only one side known: assume a typical 4.5% sportsbook cut, none on an exchange price
    return imp(price) if venue == "kalshi" else imp(price) / 1.045


def evaluate(p_model, price, other=None, venue="kalshi", weight=0.5, min_ev=0.03, fair=None):
    if venue == "kalshi" and not 0 < price < 100:
        raise ValueError("Kalshi prices are in cents, between 1 and 99")
    if venue == "american" and abs(price) < 100:
        raise ValueError("American odds are +100 or more, or -100 or less")
    fair = fair_prob(price, other, venue) if fair is None else fair
    cost = cost_kalshi(price) if venue == "kalshi" else cost_american(price)
    p = fair + weight * (p_model - fair)
    ev = p / cost - 1
    stake = max(0.0, KELLY_FRACTION * (p - cost) / (1 - cost)) / UNIT
    ok = ev >= min_ev
    return dict(model=p_model, market_fair=fair, final=p, cost=cost, ev=ev, qualifies=ok,
                units=min(stake, MAX_UNITS) if ok else 0.0, max_price=price_from_cost(p / (1 + min_ev), venue), venue=venue)
```

### predict.py

Upcoming games.

```python
"""Predictions for upcoming games. Uses the same feature code as the backtest."""
import pickle

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import CACHE, MIN_DEF_GAMES, PARAMS, STATS
from .data import load, ruled_out
from .features import _ewm_state, rank_table
from . import absences, props, teams, weather as wx

LABEL = {"rec_yds": "receiving yards", "rec_tds": "receiving TDs", "rush_yds": "rushing yards", "rush_tds": "rushing TDs",
         "pass_yds": "passing yards", "pass_tds": "passing TDs", "pra": "pts+reb+ast"}


def label(st):
    return LABEL.get(st, st.replace("bat_", "").replace("pit_", "").replace("_", " "))


def train(sport):
    """Fit on every finished season and save."""
    games, logs = load(sport)
    S = props.prepare(games, logs, sport)
    models = {}
    for st in STATS[sport]:
        d = props.usable(props.frame(S["df"], S["hist"], st, sport, S["env"], S["hist_sp"], S["vac"]), st, sport)
        models[st] = props.fit(d[d.f.notna()], st, sport)
    sigma = teams.fit_sigma(S["games"][S["games"].season > S["games"].season.min()])
    with open(CACHE / f"{sport}_model.pkl", "wb") as f:
        pickle.dump(dict(models=models, sigma=sigma), f)
    return dict(models=models, sigma=sigma)


def get_model(sport):
    p = CACHE / f"{sport}_model.pkl"
    if p.exists():
        with open(p, "rb") as f:
            return pickle.load(f)
    return train(sport)


def slate(games, date=None):
    up = games[games.home_pts.isna()]
    if date is None:
        last = games[games.home_pts.notna()].date.max()
        up = up[up.date > last - pd.Timedelta(days=1)]
        date = up.date.min()
    return up[up.date == pd.Timestamp(date)].drop_duplicates(["home", "away"])


def future_rows(logs, day, sport, include=None):
    """One blank row per recently active player for each game on the slate."""
    win = PARAMS[sport]["active_days"]
    last = logs.groupby("player_id").tail(1)
    team_last = logs.groupby("team").date.max()
    out = []
    for g in day.itertuples():
        for team, opp, home in ((g.home, g.away, 1), (g.away, g.home, 0)):
            p = last[last.team == team].copy()
            recent = p.date >= p.team.map(team_last) - pd.Timedelta(days=win)
            if include:
                recent |= p.player.str.lower().str.contains(include.lower(), regex=False)
            p = p[recent]
            p["missed_last"] = p.date < p.team.map(team_last)
            p = p.assign(game_id=g.game_id, date=g.date, season=g.season, opp=opp, home=home)
            if sport == "mlb":
                sp, own = (g.away_sp, g.home_sp) if home else (g.home_sp, g.away_sp)
                p = p[(p.pos != "SP") | (p.player_id == own)].assign(opp_sp=sp)
                p.loc[p.pos == "SP", "opp_sp"] = ""
            out.append(p)
    f = pd.concat(out, ignore_index=True)
    stats = {c for s in STATS[sport].values() for c in s[:2] if c}
    f[list(stats)] = 0.0
    return f


def resolve(names, fut, what):
    """Match typed names to one player on the slate."""
    ids = []
    for n in names or []:
        q = fut[fut.player.str.lower().str.contains(n.lower(), regex=False)].drop_duplicates("player_id")
        if len(q) != 1:
            raise SystemExit(f"{what} {n!r}: " + ("not found on this slate" if q.empty else "matches " + ", ".join(q.player)))
        ids.append(q.player_id.iloc[0])
    return ids


def players(sport, day, include=None, forecast=None, out=None, playing=None):
    """Projection for every stat for every active player on the slate."""
    games, logs = load(sport)
    M = get_model(sport)
    keep = logs[logs.season >= logs.season.max() - 1]
    fut = future_rows(keep, day, sport, include)
    gone, back = resolve(out, fut, "--out"), resolve(playing, fut, "--in")
    if sport == "nfl":
        rep = ruled_out("nfl")
        rep = rep[rep.game_id.isin(day.game_id) & ~rep.player_id.isin(back)]
        gone += [p for p in rep.player_id if p not in gone]
    out_now = fut[fut.player_id.isin(gone)][["game_id", "team", "player_id", "player"]]
    fut = fut[~fut.player_id.isin(gone)]
    both = pd.concat([keep, fut], ignore_index=True)
    both["future"] = both.missed_last.notna()
    allg = games
    new = day[~day.game_id.isin(games.game_id)]
    if len(new):
        allg = pd.concat([games, new], ignore_index=True)
    if forecast:
        allg = wx.apply(allg, forecast, set(day.game_id))
    S = props.prepare(allg, both, sport, out_now)
    out = []
    for st in STATS[sport]:
        d = props.frame(S["df"], S["hist"], st, sport, S["env"], S["hist_sp"], S["vac"])
        d = d[d.future & (d.n_prev >= props.MIN_PREV[sport])].copy()
        m = M["models"][st]
        d["stat"], d["mean"] = st, props.mean_of(m, d)
        eff = np.zeros(len(d))
        for k in ("log_match", "log_sp"):
            if k in m["feats"]:
                eff += m["b"][1 + m["feats"].index(k)] * d[k].values
        d["matchup_effect"] = np.exp(eff) - 1
        d["weather_effect"] = np.exp(m["b"][1 + m["feats"].index("log_wx")] * d.log_wx) - 1 if "log_wx" in m["feats"] else 0.0
        d["absence_effect"] = np.exp(m["b"][1 + m["feats"].index("log_vac")] * d.log_vac) - 1 if "log_vac" in m["feats"] else 0.0
        out.append(d[["game_id", "date", "player_id", "player", "pos", "team", "opp", "home", "stat", "proj", "mean",
                      "matchup_effect", "weather_effect", "absence_effect", "missed_last", "n_prev"] + (["opp_sp"] if sport == "mlb" else [])])
    o = pd.concat(out, ignore_index=True)
    # Where he ranks at his position, among everyone who has played in the last few weeks
    past = S["df"][~S["df"].future]
    cutoff = past.date.max() - pd.Timedelta(days=PARAMS[sport]["active_days"] * 2)
    lastp = past[past.date >= cutoff].groupby("player_id").tail(1)
    ranks = []
    for st, (_, _, positions, _) in STATS[sport].items():
        q = lastp[lastp.pos.isin(positions) & (lastp.n_prev >= props.MIN_PREV[sport])]
        ranks.append(pd.DataFrame(dict(player_id=q.player_id, stat=st,
                                       p_rank=q.groupby("pos")["b_" + st].rank(ascending=False, method="min"),
                                       p_pct=q.groupby("pos")["b_" + st].rank(pct=True))))
    o = o.merge(pd.concat(ranks), on=["player_id", "stat"], how="left")
    t = S["allowed"]
    t = t[t.date < day.date.min()]
    cur = rank_table(t[t.season == day.season.max()], sport) if (t.season == day.season.max()).any() else None
    if cur is not None and len(cur):
        o = o.merge(cur[["stat", "pos", "team", "per_game", "rank_most", "teams"]].rename(columns={"team": "opp"}),
                    on=["stat", "pos", "opp"], how="left")
    else:
        o["per_game"], o["rank_most"], o["teams"] = np.nan, np.nan, np.nan
    o["ranked_team"] = o.team.isin(cur.team) if cur is not None else False
    o.attrs["out"] = out_now[["team", "player"]].values.tolist()
    f = S["df"][S["df"].future]
    if sport in ("nba", "cbb"):        # rotation players who sat last time: someone has to say if they play tonight
        q = f[f.missed_last.astype(bool) & (f.o_points >= absences.MIN_MINUTES[sport]) & ~f.player_id.isin(back)]
        o.attrs["unknown"] = q[["team", "player"]].values.tolist()
    else:
        o.attrs["unknown"] = []
    return o, M


def spots(o, sport):
    """Strong player meets weak defense (helps) or stingy defense (hurts)."""
    floor = o.stat.map({**props.MIN_PROJ, "rec_tds": .3, "rush_tds": .35, "home_runs": .15})
    d = o[o.p_pct.ge(.8) & (o["mean"] >= floor) & o.ranked_team.astype(bool) & ~o.missed_last.astype(bool)].copy()
    cut = (d.teams / 6).round().clip(lower=5)
    over = (d.rank_most <= cut) & (d.matchup_effect > .01)
    under = (d.teams - d.rank_most < cut) & (d.matchup_effect < -.01)
    d["matchup"] = np.where(over, "helps", np.where(under, "hurts", ""))
    d = d[d.matchup != ""]
    return d.reindex(d.matchup_effect.abs().sort_values(ascending=False).index)


def chance(o_row, M, line):
    return float(props.p_over(line, o_row["mean"], M["models"][o_row["stat"]]["spread"]))


def game_table(sport, day, forecast=None):
    games, _ = load(sport)
    M = get_model(sport)
    allg = games
    new = day[~day.game_id.isin(games.game_id)]
    if len(new):
        allg = pd.concat([games, new], ignore_index=True)
    g, _ = teams.run(allg, sport)
    g = g[g.game_id.isin(day.game_id)].copy()
    g["p_home"] = norm.cdf(g.exp_margin / M["sigma"])
    for team, (w, v) in (forecast or {}).items():       # bad weather lowers scoring, not who wins
        cut = (wx.TOTAL_POINTS[0] * w + wx.TOTAL_POINTS[1] * v) / 2
        g.loc[g.home == team, ["exp_home", "exp_away"]] += cut
    g["exp_total"] = g.exp_home + g.exp_away
    return g


def team_ranks(sport, before=None):
    """For each team and stat: rank in producing it and rank in allowing it (1 = most)."""
    _, logs = load(sport)
    d = logs[logs.season == logs.season.max()]
    if before is not None:
        d = d[d.date < pd.Timestamp(before)]
    d = d[d.pos != "SP"]
    cols = sorted({v[0] for k, v in STATS[sport].items() if not k.startswith("pit_") and k != "pra"})
    t = d.groupby(["date", "game_id", "team", "opp"], as_index=False)[cols].sum().sort_values("date").reset_index(drop=True)
    out = {}
    for key, name in (("team", "makes"), ("opp", "allows")):
        m, _, n = _ewm_state(t, [key], cols, PARAMS[sport]["hl_def"])
        z = m.assign(team=t[key], n=n).groupby("team").tail(1).set_index("team")
        z = z[z.n >= MIN_DEF_GAMES[sport]]
        out[name] = z[cols].rank(ascending=False, method="min").astype(int)
    return out


def team_edges(sport, home, away, ranks=None):
    r = ranks or team_ranks(sport)
    out = []
    for a, b in ((home, away), (away, home)):
        if a not in r["makes"].index or b not in r["allows"].index:
            continue
        cut = max(5, round(len(r["makes"]) / 6))
        for st in r["makes"].columns:
            x, y = r["makes"].at[a, st], r["allows"].at[b, st]
            if x <= cut and y <= cut:
                out.append(f"{a} rank #{x} in {label(st)}; {b} allows #{y} most")
    return out
```

The full project also has the data downloader, baseball parser, backtest, command line and tests. Those are in `propedge.zip`.
