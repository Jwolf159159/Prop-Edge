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
