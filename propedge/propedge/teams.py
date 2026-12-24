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

