"""Player prop model: projection x matchup x game environment, then a chance for any line."""
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

from .config import STATS
from .features import attach, build, matchup_history, rank_table
from . import teams

FEATS = ["log_proj", "log_match", "log_sp", "log_env", "home"]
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
    return e.drop_duplicates(["game_id", "team"]), g


def frame(df, hist, stat, sport, env, hist_sp=None):
    col, _, positions, _ = STATS[sport][stat]
    d = df[df.pos.isin(positions)]
    d = attach(d, hist, stat)
    d = d.merge(env, on=["game_id", "team"], how="left")
    d["f_sp"] = np.nan
    if hist_sp is not None and stat in hist_sp.stat.unique():
        d = attach(d.drop(columns="f_sp"), hist_sp, stat, key="opp_sp", sfx="_sp")
    d["y"], d["proj"] = d[col], d["b_" + stat].clip(lower=1e-3)
    return add_feats(d)


def add_feats(d):
    d["log_proj"] = np.log(d.proj)
    d["log_match"] = np.log(d.f.fillna(1).clip(.4, 2.5))
    d["log_sp"] = np.log(d.f_sp.fillna(1).clip(.4, 2.5))
    d["log_env"] = np.log(d.env.fillna(1).clip(.4, 2))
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
    m = fit_glm(d, feats)
    for f in ("log_match", "log_sp"):       # a matchup that points the wrong way is noise: leave it out
        if f in m["feats"] and m["b"][1 + m["feats"].index(f)] < 0:
            feats = [x for x in feats if x != f]
            m = fit_glm(d, feats)
    mu = mean_of(m, d)
    m["spread"] = fit_spread(d.y.values, mu, kind)
    m["match_exp"] = float(m["b"][1 + feats.index("log_match")]) if "log_match" in feats else 0.0
    return m


def prepare(games, logs, sport):
    df = build(logs, sport)
    env, g = env_table(games, sport)
    hist, allowed = matchup_history(df, sport)
    hist_sp = allowed_sp = None
    if sport == "mlb":
        b = df[df.pos != "SP"]
        hist_sp, allowed_sp = matchup_history(b.assign(pos=b.pos), sport, key="opp_sp", min_games=6)
    return dict(df=df, env=env, games=g, hist=hist, allowed=allowed,
                hist_sp=hist_sp, allowed_sp=allowed_sp)
