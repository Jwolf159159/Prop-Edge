import numpy as np
import pandas as pd
import pytest

from propedge import betting, props, teams
from propedge.config import CACHE
from propedge.mlb_events import parse_play


@pytest.mark.parametrize("ev,kind,runs,outs", [
    ("63/G6", "OUT", 0, 1), ("K", "K", 0, 1), ("HR/F78XD", "HR", 1, 0), ("D8/L78XD+.3-H;1-H", "2B", 2, 0),
    ("54(1)/FO/G56.B-1", "OUT", 0, 1), ("64(1)3/GDP", "OUT", 0, 2), ("K+WP.B-1", "K", 0, 0), ("SB2", None, 0, 0),
    ("CS2(26)", None, 0, 1), ("W.2-3;1-2", "BB", 0, 0), ("WP.3-H", None, 1, 0), ("E6", "OUT", 0, 0),
    ("S7/L7.2XH(72)", "1B", 0, 1), ("S7/L7.2XH(7E2)", "1B", 1, 0), ("HP", "HBP", 0, 0), ("HR/F7.1-H;B-H", "HR", 2, 0)])
def test_parse_play(ev, kind, runs, outs):
    assert parse_play(ev) == (kind, runs, outs)


def test_costs_and_ev():
    assert betting.cost_kalshi(50) == pytest.approx(.5175)
    assert betting.cost_american(-110) == pytest.approx(110 / 210)
    assert betting.cost_american(150) == pytest.approx(.4)
    e = betting.evaluate(.60, 50, 50, weight=1)
    assert e["ev"] == pytest.approx(.6 / .5175 - 1) and e["units"] == pytest.approx(min(1, .25 * (.0825) / .4825 / .02))
    assert not betting.evaluate(.50, 50, 50)["qualifies"]
    assert betting.evaluate(.9, -110, -110, "american", weight=0)["ev"] < 0
    for c in (10, 50, 88):
        assert betting.price_from_cost(betting.cost_kalshi(c), "kalshi") == pytest.approx(c)
    with pytest.raises(ValueError):
        betting.evaluate(.5, -110)


def test_p_over_is_sane():
    c = dict(kind="count", centers=[1, 5, 10, 20], alpha=[.1] * 4)
    p = props.p_over(np.arange(0, 40) + .5, np.full(40, 10.0), c)
    assert (np.diff(p) <= 0).all() and .4 < p[9] < .6
    # over 9.5 must include exactly 10; over 10 must not
    assert props.p_over(9.5, 10., c) > props.p_over(10, 10., c)


def _logs():
    f = CACHE / "nba_logs.parquet"
    if not f.exists():
        pytest.skip("run 'python -m propedge update nba' first")
    x = pd.read_parquet(f)
    return x[x.season >= x.season.max() - 1], pd.read_parquet(CACHE / "nba_games.parquet")


def test_no_future_leakage():
    """Scrambling everything from a date onward must not change any prediction made before it, or on it."""
    logs, games = _logs()
    day = sorted(logs.date.unique())[-15]
    stats = ["points", "threes", "rebounds", "assists", "steals", "blocks", "turnovers", "pra", "minutes"]
    bad, bg = logs.copy(), games.copy()
    m = bad.date >= day
    bad.loc[m, stats] = bad.loc[m, stats].sample(frac=1, random_state=1).values * 3
    gm = (bg.date >= day) & bg.home_pts.notna()
    bg.loc[gm, "home_pts"] += 40
    A, B = props.prepare(games, logs, "nba"), props.prepare(bg, bad, "nba")
    for st in ("points", "threes"):
        a = props.frame(A["df"], A["hist"], st, "nba", A["env"])
        b = props.frame(B["df"], B["hist"], st, "nba", B["env"])
        k = a.date <= day
        for c in ("proj", "f", "r", "env", "n_prev"):
            np.testing.assert_allclose(a.loc[k, c].astype(float), b.loc[k, c].astype(float), rtol=1e-6, equal_nan=True, err_msg=c)


def test_team_model_learns():
    rng = np.random.default_rng(0)
    q = dict(A=8, B=3, C=-3, D=-8)
    rows = []
    for i in range(600):
        h, a = rng.choice(list(q), 2, replace=False)
        rows.append(dict(game_id=str(i), date=pd.Timestamp("2025-01-01") + pd.Timedelta(days=i // 4), season=2025, home=h, away=a,
                         neutral=0, home_pts=110 + q[h] / 2 - q[a] / 2 + rng.normal(0, 8), away_pts=110 + q[a] / 2 - q[h] / 2 + rng.normal(0, 8)))
    _, r = teams.run(pd.DataFrame(rows), "nba")
    s = {t: r["off"][t] - r["dfn"][t] for t in q}
    assert s["A"] > s["B"] > s["C"] > s["D"]
