import argparse
import sys

import pandas as pd

from .config import MIN_EV_PROP, MIN_EV_TEAM, PROP_WEIGHT, SPORTS, STATS, TEAM_WEIGHT
from . import betting


def ordinal(n):
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def show(e):
    print(f"  Model {e['model']:.1%} | market fair {e['market_fair']:.1%} | final estimate {e['final']:.1%}")
    limit = f"{int(e['max_price'])} cents" if e["venue"] == "kalshi" else f"{e['max_price']:+.0f}"
    print(f"  All-in cost {e['cost']:.3f} | EV {e['ev']:+.1%} | worst price to take: {limit}")
    print(f"  {'QUALIFIES: %.2f units' % e['units'] if e['qualifies'] else 'PASS'}")


def custom_day(a, games):
    row = dict(game_id="custom", season=int(a.season or games.season.max()), home=a.home, away=a.away, neutral=int(a.neutral),
               date=pd.Timestamp(a.date) if a.date else games.date.max() + pd.Timedelta(days=1))
    if a.sport == "mlb":
        row.update(home_sp=a.home_sp or "", away_sp=a.away_sp or "")
    known = set(games.home) | set(games.away)
    for t in (a.home, a.away):
        if t not in known:
            near = [k for k in sorted(known) if t.lower() in k.lower()]
            sys.exit(f"Unknown team '{t}'. Did you mean: {', '.join(near[:8]) or 'see data/cache'}")
    return pd.DataFrame([row])


def get_day(a):
    from .data import load
    from .predict import slate
    games, _ = load(a.sport)
    if getattr(a, "home", None) and getattr(a, "away", None):
        return custom_day(a, games)
    d = slate(games, a.date)
    if d.empty:
        sys.exit("No scheduled games found for that date. Run 'update', or give --home and --away.")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(prog="propedge", description="Team win and player prop chances, with a matchup engine.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, help, slate=True):
        p = sub.add_parser(name, help=help)
        if slate:
            p.add_argument("sport", choices=SPORTS)
            p.add_argument("--date", help="YYYY-MM-DD (default: next day with games)")
            p.add_argument("--home"), p.add_argument("--away")
            p.add_argument("--neutral", action="store_true")
            p.add_argument("--season"), p.add_argument("--home-sp"), p.add_argument("--away-sp")
        return p

    p = add("update", "download the latest data and refit", False)
    p.add_argument("sports", nargs="*", default=[])
    add("games", "win chances and team matchups")
    p = add("matchups", "strong players facing defenses that give up (or shut down) what they do")
    p.add_argument("--stat"), p.add_argument("--top", type=int, default=25), p.add_argument("--csv")
    p = add("prop", "chance and EV for one player prop")
    p.add_argument("--player", required=True), p.add_argument("--stat", required=True)
    p.add_argument("--line", type=float, required=True)
    p.add_argument("--side", choices=["over", "under"], default="over")
    p.add_argument("--price", type=float, help="Kalshi cents, or American odds with --american")
    p.add_argument("--other", type=float, help="price of the other side (removes the vig properly)")
    p.add_argument("--american", action="store_true")
    p.add_argument("--fair", type=float, help="market fair chance in percent, if you worked it out elsewhere")
    p = add("bet", "EV for a team moneyline")
    p.add_argument("--team", required=True), p.add_argument("--price", type=float, required=True)
    p.add_argument("--other", type=float), p.add_argument("--american", action="store_true"), p.add_argument("--fair", type=float)
    p = add("defense", "rank every defense by what it allows")
    p.add_argument("--stat", required=True), p.add_argument("--pos", required=True), p.add_argument("--top", type=int, default=10)
    p = add("backtest", "score the models on seasons they never saw", False)
    p.add_argument("sports", nargs="*", default=[])
    a = ap.parse_args(argv)
    pd.set_option("display.width", 200, "display.max_columns", 30, "display.max_rows", 400)

    if a.cmd in ("update", "backtest"):
        bad = [s for s in a.sports if s not in SPORTS]
        if bad:
            sys.exit(f"Unknown sport {bad[0]}. Choose from {', '.join(SPORTS)}")
    if getattr(a, "stat", None) and a.stat not in STATS[a.sport]:
        sys.exit(f"{a.sport} stats: {', '.join(STATS[a.sport])}")

    if a.cmd == "update":
        from .data import load
        from .predict import train
        for s in a.sports or SPORTS:
            try:
                g, logs = load(s, refresh=True)
            except OSError as e:
                print(f"{s}: download failed ({e}). Run 'update {s}' again in a few minutes; finished files are kept.")
                continue
            train(s)
            print(f"{s}: {len(logs):,} player games, latest {logs.date.max():%Y-%m-%d}")
    elif a.cmd == "backtest":
        from .backtest import run
        for n, d in run(a.sports or SPORTS).items():
            print(f"\n{n}\n{d.round(3).to_string(index=False)}")
    elif a.cmd == "games":
        from .predict import game_table, team_edges, team_ranks
        day, r = get_day(a), team_ranks(a.sport)
        for g in game_table(a.sport, day).itertuples():
            print(f"\n{g.away} at {g.home}{' (neutral)' if g.neutral else ''}  {g.date:%a %b %d}")
            print(f"  {g.home} {g.p_home:.0%}, {g.away} {1 - g.p_home:.0%} | projected {g.away} {g.exp_away:.1f}, {g.home} {g.exp_home:.1f}")
            for e in team_edges(a.sport, g.home, g.away, r):
                print("   -", e)
    elif a.cmd == "matchups":
        from .predict import chance, label, players, spots
        o, M = players(a.sport, get_day(a))
        s = spots(o, a.sport)
        if a.stat:
            s = s[s.stat == a.stat]
        if s.empty:
            print("No strong-player-versus-weak-defense spots on this slate.")
            return
        import numpy as np
        s = s.assign(line=np.floor(s["mean"]) + .5)
        s["p_over"] = [chance(r, M, r["line"]) for _, r in s.iterrows()]
        t = pd.DataFrame({"player": s.player, "pos": s.pos, "team": s.team, "opp": s.opp, "stat": s.stat.map(label), "matchup": s.matchup,
                          "player rank at pos": s.p_rank.astype(int),
                          "opp allows (1=most)": s.rank_most.astype(int).astype(str) + " of " + s.teams.astype(int).astype(str),
                          "projection": s["mean"].round(1), "effect": s.matchup_effect.map("{:+.0%}".format),
                          "ref line": s.line, "P(over)": s.p_over.map("{:.0%}".format)})
        print(t.head(a.top).to_string(index=False))
        print("\nRef line is the .5 nearest the projection, not a sportsbook line. Confirm each player is active, then price it with 'prop'.")
        if a.csv:
            t.to_csv(a.csv, index=False)
    elif a.cmd == "prop":
        from .predict import chance, label, players
        o, M = players(a.sport, get_day(a), include=a.player)
        q = o[(o.stat == a.stat) & o.player.str.lower().str.contains(a.player.lower(), regex=False)]
        if q.empty:
            sys.exit("Player not found on this slate for that stat (check spelling, date and team).")
        if q.player_id.nunique() > 1:
            sys.exit("More than one match: " + ", ".join(q.player.unique()))
        r = q.iloc[0]
        po = chance(r, M, a.line)
        push = (1 - po - (1 - chance(r, M, a.line - .5))) if a.line == int(a.line) else 0
        p = po if a.side == "over" else 1 - po - push
        print(f"{r.player} ({r.team}, {r.pos}) vs {r.opp}: {label(a.stat)} {a.side} {a.line:g}")
        print(f"  Projection {r['mean']:.1f} (matchup effect {r.matchup_effect:+.0%})")
        if r.p_rank == r.p_rank:
            print(f"  He ranks {ordinal(r.p_rank)} at {r.pos} in projected {label(a.stat)}")
        if r.rank_most == r.rank_most:
            print(f"  {r.opp} allows the {ordinal(r.rank_most)} most to {r.pos} of {int(r.teams)} teams")
        if r.missed_last:
            print("  WARNING: did not play in his team's last game. Check his status.")
        print(f"  Chance {p:.1%}" + (f" (push {push:.1%})" if push else ""))
        if a.price is not None:
            if push:
                p = p / (1 - push)      # judge the bet on the outcomes that settle
            show(betting.evaluate(p, a.price, a.other, "american" if a.american else "kalshi", PROP_WEIGHT, MIN_EV_PROP,
                                  a.fair / 100 if a.fair else None))
    elif a.cmd == "bet":
        from .predict import game_table
        g = game_table(a.sport, get_day(a))
        g = g[(g.home == a.team) | (g.away == a.team)]
        if g.empty:
            sys.exit("That team isn't on this slate. Team names must match the 'games' output.")
        g = g.iloc[0]
        p = g.p_home if g.home == a.team else 1 - g.p_home
        print(f"{g.away} at {g.home}: {a.team} to win")
        show(betting.evaluate(p, a.price, a.other, "american" if a.american else "kalshi", TEAM_WEIGHT[a.sport], MIN_EV_TEAM,
                              a.fair / 100 if a.fair else None))
        if TEAM_WEIGHT[a.sport] == 0:
            print("  Model weight is 0 here: it did not beat closing lines in testing. Give --fair from other books to shop for a better price.")
    elif a.cmd == "defense":
        from .config import PARAMS
        from .data import load
        from .features import _allowed, build, rank_table
        _, logs = load(a.sport)
        logs = logs[logs.season >= logs.season.max() - 1]
        if a.pos not in STATS[a.sport][a.stat][2]:
            sys.exit(f"Positions for {a.stat}: {', '.join(STATS[a.sport][a.stat][2])}")
        t = rank_table(_allowed(build(logs, a.sport), "opp", a.sport), a.sport)
        t = t[(t.stat == a.stat) & (t.pos == a.pos)].sort_values("rank_most")
        t = t[["rank_most", "team", "games", "per_game", "adj_rank_most", "factor"]].round(2)
        t.columns = ["rank", "team", "games", "allowed per game", "opponent-adjusted rank", "vs average"]
        print("Allow the most:\n" + t.head(a.top).to_string(index=False))
        print("\nAllow the fewest:\n" + t.tail(a.top).to_string(index=False))
