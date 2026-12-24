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
