"""Predictions for upcoming games. Uses the same feature code as the backtest."""
import pickle

import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import CACHE, MIN_DEF_GAMES, PARAMS, STATS
from .data import load
from .features import _ewm_state, rank_table
from . import props, teams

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
        d = props.usable(props.frame(S["df"], S["hist"], st, sport, S["env"], S["hist_sp"]), st, sport)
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


def players(sport, day, include=None):
    """Projection for every stat for every active player on the slate."""
    games, logs = load(sport)
    M = get_model(sport)
    keep = logs[logs.season >= logs.season.max() - 1]
    fut = future_rows(keep, day, sport, include)
    both = pd.concat([keep, fut], ignore_index=True)
    both["future"] = both.missed_last.notna()
    allg = games
    new = day[~day.game_id.isin(games.game_id)]
    if len(new):
        allg = pd.concat([games, new], ignore_index=True)
    S = props.prepare(allg, both, sport)
    out = []
    for st in STATS[sport]:
        d = props.frame(S["df"], S["hist"], st, sport, S["env"], S["hist_sp"])
        d = d[d.future & (d.n_prev >= props.MIN_PREV[sport])].copy()
        m = M["models"][st]
        d["stat"], d["mean"] = st, props.mean_of(m, d)
        eff = np.zeros(len(d))
        for k in ("log_match", "log_sp"):
            if k in m["feats"]:
                eff += m["b"][1 + m["feats"].index(k)] * d[k].values
        d["matchup_effect"] = np.exp(eff) - 1
        out.append(d[["game_id", "date", "player_id", "player", "pos", "team", "opp", "home", "stat", "proj", "mean",
                      "matchup_effect", "missed_last", "n_prev"] + (["opp_sp"] if sport == "mlb" else [])])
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


def game_table(sport, day):
    games, _ = load(sport)
    M = get_model(sport)
    allg = games
    new = day[~day.game_id.isin(games.game_id)]
    if len(new):
        allg = pd.concat([games, new], ignore_index=True)
    g, _ = teams.run(allg, sport)
    g = g[g.game_id.isin(day.game_id)].copy()
    g["p_home"] = norm.cdf(g.exp_margin / M["sigma"])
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
