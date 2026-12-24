"""Honest test: fit on earlier seasons, score on seasons the model never saw."""
import numpy as np
import pandas as pd
from scipy.stats import norm

from .config import MIN_DEF_GAMES, MIN_EV_TEAM, RESULTS, SPORTS, STATS
from .data import load
from . import props, teams

TEST_FROM = {"nfl": 2025, "cfb": 2025, "nba": 2026, "cbb": 2026, "mlb": 2025}


def ll(p, w):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.where(w, np.log(p), np.log(1 - p)).mean())


def novig(h, a):
    dec = lambda m: np.where(m > 0, m / 100, 100 / np.abs(m)) + 1
    x, y = 1 / dec(h), 1 / dec(a)
    return x / (x + y)


def team_test(g, sport):
    g = g[g.home_pts.notna()]
    tr = g[g.season < TEST_FROM[sport]]
    te = g[(g.season >= TEST_FROM[sport]) & (g.home_pts != g.away_pts)].copy()
    sig = teams.fit_sigma(tr[tr.season > g.season.min()])
    te["p"], te["w"] = norm.cdf(te.exp_margin / sig), te.home_pts > te.away_pts
    row = dict(sport=sport, games=len(te), accuracy=((te.p > .5) == te.w).mean(), log_loss=ll(te.p, te.w),
               home_only_log_loss=ll(np.full(len(te), (tr.home_pts > tr.away_pts).mean()), te.w))
    if "home_ml" in te:
        q = te.dropna(subset=["home_ml", "away_ml"])
        m = novig(q.home_ml, q.away_ml)
        row.update(market_accuracy=((m > .5) == q.w).mean(), market_log_loss=ll(m, q.w),
                   model_log_loss_same_games=ll(q.p, q.w), blend_log_loss=ll((m + q.p) / 2, q.w))
    te["bin"] = pd.cut(np.maximum(te.p, 1 - te.p), [.5, .55, .6, .65, .7, .8, .9, 1])
    te["fav_won"], te["fav_p"] = (te.p > .5) == te.w, np.maximum(te.p, 1 - te.p)
    cal = te.groupby("bin", observed=True).agg(games=("w", "size"), predicted=("fav_p", "mean"),
                                              actual=("fav_won", "mean")).reset_index().assign(sport=sport)
    return row, cal


def market_test(g):
    """NFL only: does the model beat closing moneylines? Every season from 2012."""
    q = g[g.home_pts.notna() & (g.home_pts != g.away_pts) & (g.season >= 2012)].dropna(subset=["home_ml", "away_ml"])
    sig = teams.fit_sigma(g[(g.season < 2025) & g.home_pts.notna()])
    p, w = norm.cdf(q.exp_margin / sig), (q.home_pts > q.away_pts).values
    m = np.asarray(novig(q.home_ml, q.away_ml))
    dec = lambda x: np.where(x > 0, x / 100, 100 / np.abs(x)) + 1
    rows = []
    for k in (0, .1, .25, .5, 1):
        f = m + k * (p - m)
        evh, eva = f * dec(q.home_ml) - 1, (1 - f) * dec(q.away_ml) - 1
        side = np.where(evh >= eva, 1, 0)
        bet = np.maximum(evh, eva) >= MIN_EV_TEAM
        pay = np.where(side == 1, np.where(w, dec(q.home_ml) - 1, -1), np.where(w, -1, dec(q.away_ml) - 1))
        n = bet.sum()
        rows.append(dict(weight_on_model=k, games=len(q), log_loss=ll(f, w), bets=n,
                         roi=pay[bet].mean() if n else np.nan, roi_se=pay[bet].std() / np.sqrt(n) if n else np.nan))
    return pd.DataFrame(rows)


def mismatch_test(S, sport):
    """Does strong-offense-vs-weak-defense, stat by stat, improve the TEAM win model?"""
    from .features import _ewm_state
    from .config import PARAMS
    cols = sorted({c for s, (c, _, _, _) in STATS[sport].items() if s not in ("pra",) and not s.startswith("pit_")})
    d = S["df"][S["df"].pos != "SP"]
    t = d.groupby(["season", "date", "game_id", "team", "opp"], as_index=False)[cols].sum().sort_values(["date", "game_id"])
    t = t.reset_index(drop=True)
    z = {}
    for key in ("team", "opp"):
        m, _, n = _ewm_state(t, [key, "season"], cols, PARAMS[sport]["hl_def"])
        m = m.groupby([t[key], t.season]).shift(1).where(n > MIN_DEF_GAMES[sport])
        mo = t.date.dt.to_period("M")
        z[key] = (m - m.groupby(mo).transform("mean")) / m.groupby(mo).transform("std")
    x = (z["team"] * z["opp"]).assign(game_id=t.game_id, team=t.team)
    g = S["games"][S["games"].home_pts.notna()]
    h = g.merge(x, left_on=["game_id", "home"], right_on=["game_id", "team"])
    h = h.merge(x, left_on=["game_id", "away"], right_on=["game_id", "team"], suffixes=("", "_a"))
    h = h.replace([np.inf, -np.inf], np.nan).dropna(subset=cols + [c + "_a" for c in cols])
    X = h[cols].values - h[[c + "_a" for c in cols]].values
    r = (h.home_pts - h.away_pts - h.exp_margin).values
    tr = (h.season < TEST_FROM[sport]).values
    b = np.linalg.solve(X[tr].T @ X[tr] + 50 * np.eye(len(cols)), X[tr].T @ r[tr])
    sig = teams.fit_sigma(h[tr])
    te = h[~tr]
    w = (te.home_pts > te.away_pts).values
    return dict(sport=sport, test_games=len(te), log_loss_ratings=ll(norm.cdf(te.exp_margin / sig), w),
                log_loss_with_mismatches=ll(norm.cdf((te.exp_margin + X[~tr] @ b) / sig), w),
                accuracy_ratings=((te.exp_margin > 0) == w).mean(),
                accuracy_with_mismatches=((te.exp_margin + X[~tr] @ b > 0) == w).mean())


def prop_test(S, sport):
    rows, spots, cal = [], [], []
    for st, (col, _, _, kind) in STATS[sport].items():
        d = props.usable(props.frame(S["df"], S["hist"], st, sport, S["env"], S["hist_sp"]), st, sport)
        d = d[d.f.notna() & (d.g >= MIN_DEF_GAMES[sport])].copy()
        tr, te = d[d.season < TEST_FROM[sport]], d[d.season >= TEST_FROM[sport]].copy()
        full = props.fit(tr, st, sport)
        base = props.fit(tr, st, sport, ["log_proj", "log_env", "home"])
        mu1, mu0 = props.mean_of(full, te), props.mean_of(base, te)
        line = np.floor(mu0) + .5
        over = te.y.values > line
        p1, p0 = props.p_over(line, mu1, full["spread"]), props.p_over(line, mu0, base["spread"])
        raw = props.fit_glm(tr)             # keep the unfloored strength for the report
        rows.append(dict(sport=sport, stat=st, player_games=len(te), mae_model=np.abs(te.y - mu1).mean(),
                         mae_no_matchup=np.abs(te.y - mu0).mean(), log_loss_model=ll(p1, over),
                         log_loss_no_matchup=ll(p0, over), constant_log_loss=ll(np.full(len(te), over.mean()), over),
                         matchup_strength=raw["b"][2], matchup_z=raw["b"][2] / raw["se"][2],
                         pitcher_strength=raw["b"][3], pitcher_z=raw["b"][3] / raw["se"][3]))
        cal.append(pd.DataFrame(dict(sport=sport, stat=st, p=p1, over=over)))
        # The idea under test: strong player x defense that allows the most. All seasons, pre-game info only.
        d["mu0"] = props.mean_of(base, d)
        d["month"] = d.date.dt.to_period("M")
        d["prank"] = d.groupby(["season", "month", "pos"]).proj.rank(pct=True)
        rk = d.r if d.f_sp.isna().all() else d.r_sp.fillna(d.r)
        hi, lo = (rk >= 5 / 6), (rk <= 1 / 6)     # top 5 of 30
        for name, mask in {"elite player vs most allowed (top sixth)": (d.prank >= .8) & hi,
                           "elite player vs fewest allowed (top sixth)": (d.prank >= .8) & lo,
                           "any player vs most allowed (top sixth)": hi, "any player vs fewest allowed (top sixth)": lo}.items():
            q = d[mask]
            if len(q) < 30:
                continue
            # spread of the average, grouping teammates in one game together
            r = (q.y - q.mu0).groupby([q.game_id, q.team]).sum()
            se = np.sqrt((r ** 2).sum()) / q.mu0.sum()
            line = np.floor(q.mu0) + .5
            spots.append(dict(sport=sport, stat=st, spot=name, player_games=len(q), expected=q.mu0.mean(),
                              actual=q.y.mean(), lift=q.y.sum() / q.mu0.sum() - 1, se=se,
                              over_rate=(q.y > line).mean(),
                              expected_over=props.p_over(line, q.mu0, base["spread"]).mean()))
    return rows, spots, cal


def run(sports=SPORTS):
    RESULTS.mkdir(exist_ok=True)
    T, C, R, S_, K, M = [], [], [], [], [], []
    market = None
    for sport in sports:
        games, logs = load(sport)
        S = props.prepare(games, logs, sport)
        row, cal = team_test(S["games"], sport)
        T.append(row)
        C.append(cal)
        M.append(mismatch_test(S, sport))
        if sport == "nfl":
            market = market_test(S["games"])
        r, s, k = prop_test(S, sport)
        R += r
        S_ += s
        K += k
        print(f"{sport} done", flush=True)
    k = pd.concat(K)
    k["bin"] = pd.cut(np.maximum(k.p, 1 - k.p), [.5, .55, .6, .65, .7, .8, 1])
    k["hit"], k["pp"] = (k.p > .5) == k.over, np.maximum(k.p, 1 - k.p)
    pc = k.groupby(["sport", "bin"], observed=True).agg(props=("hit", "size"), predicted=("pp", "mean"),
                                                       actual=("hit", "mean")).reset_index()
    out = dict(team_model=pd.DataFrame(T), team_calibration=pd.concat(C), prop_model=pd.DataFrame(R),
               matchup_spots=pd.DataFrame(S_), prop_calibration=pc,
               team_mismatch=pd.DataFrame(M))
    if market is not None:
        out["nfl_vs_closing_line"] = market
    for n, df in out.items():
        df.to_csv(RESULTS / f"{n}.csv", index=False, float_format="%.4f")
    return out
