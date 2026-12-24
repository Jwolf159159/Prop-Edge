# propedge

Win chances for teams and hit chances for player props in the NFL, NBA, MLB, college football and college basketball.
The core is a matchup engine: it finds players who are strong at something facing a defense that gives up a lot of it.

## Setup

    pip install -r requirements.txt
    python -m propedge update          # downloads data and fits all sports, a few minutes the first time

Python 3.11 or newer. Run `update` (or `update nba nfl`) before each day's bets. Data comes from public GitHub releases, no key needed.

## Daily use

    python -m propedge games nba                      # win chances + team stat matchups, next slate
    python -m propedge matchups nfl --date 2026-12-27 # strong player vs leaky (helps) or stingy (hurts) defense
    python -m propedge matchups nba --stat threes
    python -m propedge defense nba --stat threes --pos C   # who allows the most and fewest

    # price one prop on Kalshi (cents; --other is the No price)
    python -m propedge prop nba --player "Bam Adebayo" --stat rebounds --line 8.5 --side under --price 48 --other 54
    # or at a sportsbook
    python -m propedge prop nfl --player "Bijan Robinson" --stat rush_yds --line 79.5 --american --price -110 --other -110

    python -m propedge bet nba --team "Denver Nuggets" --price 55 --other 47
    python -m propedge backtest

For a game not on the schedule, add `--home` and `--away`. MLB always needs those plus `--home-sp` and `--away-sp`
(Retrosheet ids such as `salec001`).

## How it works

1. **Player baseline**: expected playing time (recent games count more) x per-chance rate (longer memory), blended with the position average when the sample is small.
2. **Matchup**: what each defense allows to that position, compared with what those same players normally do. Facing a run of stars doesn't make a defense look bad.
   The rank you see is plain allowed per game. The projection uses the opponent-adjusted number.
3. **How much matchup matters** is learned separately for each stat. If it points the wrong way in the data, it is dropped.
4. **Game environment**: expected team points from the team ratings.
5. **Chance**: the projection plus the real game-to-game scatter for that stat.
6. **Bet check**: final chance = market fair + 0.5 x (model - market fair), quarter-Kelly, 1 unit = 2% of bankroll, 1-unit cap. Props need 3% EV, teams 2%. Settings are in `propedge/config.py`.

| Sport | Stats | Groups |
|---|---|---|
| NFL | pass yds/TDs, completions, INTs, rush yds/TDs, carries, receptions, rec yds/TDs | QB, RB, WR, TE |
| CFB | pass yds/TDs, INTs, rush yds/TDs, receptions, rec yds/TDs | QB, RB, REC (inferred from usage) |
| NBA, CBB | points, rebounds, assists, threes, steals, blocks, turnovers, PRA | G, F, C |
| MLB | hits, total bases, HR, strikeouts, walks; pitcher Ks, walks, hits, outs | LHB, RHB (vs that starter), SP |

## What the backtest found

Win chances and prop chances were fit on earlier seasons and scored on the most recent ones. The matchup-spot numbers cover all
seasons of data, using only what was known before each game. The NFL closing-line test covers 2012 on. Every number is in `results/`.

- **The matchup idea is real, and modest.** Top-fifth players against the sixth of defenses allowing the most beat their projection by 2% to 5%, depending on the sport. Against the stingiest sixth they fell short by 2% to 8%.
- **Being elite adds no extra boost.** Average players gained as much or more.
- **It is weak for some stats.** It showed no reliable effect for NFL passing and receiving TDs or college passing yards and TDs.
- **It did not improve team picks** in any sport by a meaningful amount, so it is shown for games but not used in win chances.
- **The NFL team model lost to closing lines**: -7.5% ROI over 2,410 simulated bets at the 0.5 weight. Its weight is set to 0.

## Limits

- **No prop price history.** The props were tested against real results, not against real sportsbook lines. Nothing here shows a profit. Books also price in matchups.
- **No injury news.** A player listed here may be out, and a missing star changes everyone's role. Check before betting.
- **MLB data** comes from Retrosheet, which publishes after the season. A live feed is needed before Opening Day 2027.
- NFL and college box scores leave out players with no stats, so projections assume the player gets on the field.

## Data credits

nflverse, SportsDataverse, and Retrosheet (www.retrosheet.org), whose data is free to use and copyrighted by them.
