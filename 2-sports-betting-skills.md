# Sports betting skills

Combined and corrected from github.com/magicjordan33/sports-betting-claude. License at the end.

If sections conflict, the project instructions win, then edge-detection and bankroll-management.


---

# FILE: data-ingestion/SKILL.md

# SKILL: Data Ingestion

> **Purpose:** Tell Claude exactly where to look for data, what to extract, and how to structure it before any analysis begins.

---

## When to use this skill

Load this skill any time you need current data before making a bet recommendation. This includes:
- Daily slate pull ("what games are on today?")
- Injury and roster updates
- Line movement tracking
- Weather and venue checks
- Sharp money signals

---

## Search sequence (always follow this order)

### 1. Today's slate

Search: `[sport] schedule today [date]`

Extract:
- Game time (convert to local time)
- Home team / Away team
- Venue
- TV/broadcast (indicates importance)

Sources (in order of reliability):
- ESPN.com schedule pages
- The Athletic
- Official league sites (nfl.com, nba.com, mlb.com, nhl.com)

### 2. Injury and roster reports

Search: `[team] injury report [today's date]`

For each game, pull both teams. Extract:
- Player name
- Status: Out / Doubtful / Questionable / Probable / GTD
- Position and role (starter? key rotation player?)
- Nature of injury if disclosed
- Trend: getting better or worse?

**Critical positions by sport:**
- NFL: QB, OL starters, CB1, pass rushers
- NBA: Any starter or 30+ MPG player
- MLB: Starting pitcher (non-negotiable), closer
- NHL: Starting goalie (non-negotiable), top-6 forwards

Sources:
- Rotoworld / NBC Sports edge
- Team official injury report (NFL mandated Wed/Thu/Fri)
- Beat reporters on Twitter/X for late scratches
- ESPN injury tracker

### 3. Line movement

Search: `[game] opening line vs current line` or `[game] line movement`

Extract:
- Opening line (what books opened at)
- Current line (where it sits now)
- Direction of movement
- Movement magnitude (e.g., -3 → -4.5 is significant)

**Interpret movement:**
```
Public bet % high on Team A AND line moves toward Team A = public steam (fade signal)
Public bet % high on Team A AND line moves AWAY from Team A = reverse line movement (sharp signal — follow)
Line moves with no public action = sharp/professional money
Line moves back after moving = two-way action, no clear signal
```

Sources:
- Action Network
- OddsShark
- VegasInsider
- Pregame.com

### 4. Best available line (line shopping)

Search: `[team] [market] odds comparison` or check directly:

For each candidate bet, find the best number available across:
- DraftKings
- FanDuel
- BetMGM
- Caesars
- PointsBet
- Any regional books in your state

**Why this matters:** Getting -3 instead of -3.5 on a spread, or -108 instead of -115 on a moneyline, compounds massively. A half-point on a spread moves win probability ~3%. Never take the worst number available.

### 5. Weather (outdoor games only)

Search: `[city] weather [game time] [date]`

Extract:
- Wind speed and direction (critical for totals)
- Temperature (affects outdoor football and baseball)
- Precipitation probability
- Dome or outdoor stadium?

**Wind thresholds for totals:**
```
< 8 mph:  negligible impact
8-15 mph: slight lean against total (especially blowing in)
15-20 mph: meaningful lean under on totals
> 20 mph: strong under lean, especially in baseball
Blowing in from CF: strongest suppression signal
```

### 6. Public betting percentages

Search: `[game] public betting percentage` or `[game] betting splits`

Extract:
- % of bets on each side
- % of money on each side (more important — follows sharp action)

**Interpretation:**
```
> 70% public on one side = potential fade spot (books don't move lines for public)
Money% > Bet% on one side = sharps loading that side
```

Sources:
- Action Network (best free tool)
- Covers.com
- OddsShark

### 7. Sport-specific context (hand off to sport skill)

After completing steps 1–6, hand the structured data to the appropriate sport-specific skill file for contextual interpretation. Do not skip this step.

---

## Data quality checklist

Before passing data to the edge detection skill, verify:

- [ ] All injury reports are from today (not yesterday's)
- [ ] Lines are current (check timestamp)
- [ ] Weather search includes game time, not just "today"
- [ ] Both teams' injury reports checked, not just the favorite
- [ ] Goalie/pitcher confirmation obtained (NHL/MLB only)

---

## Structured data output format

After pulling all data, structure it like this before passing to edge detection:

```
GAME: [Away] @ [Home]  |  [Time]  |  [Sport]

LINES (current best available):
  Spread: [Away] [line] / [Home] [line] | Book: [best book]
  Total: O/U [number] | Book: [best book]
  ML: [Away] [odds] / [Home] [odds] | Book: [best book]

OPENING vs CURRENT:
  Spread moved: [opening] → [current]
  Total moved: [opening] → [current]
  Signal: [public steam / sharp action / neutral]

INJURIES — [Away Team]:
  [Player] ([pos]): [status] — [note]

INJURIES — [Home Team]:
  [Player] ([pos]): [status] — [note]

WEATHER (if outdoor):
  Wind: [speed] mph [direction]
  Temp: [F/C]
  Precip: [%]

PUBLIC ACTION:
  Bets: [%] on [team] / [%] on [team]
  Money: [%] on [team] / [%] on [team]
  Signal: [follow / fade / neutral]
```

---

## Notes on data freshness

- Injury reports: check within 3 hours of game time for GTD designations
- Lines: always use real-time — never act on a line you saw hours ago without re-checking
- Weather: check day-of, not the day before
- Goalie/pitcher: confirm 1–2 hours before game time. If starter is scratched after you bet, evaluate the new situation immediately.


---

# FILE: prediction-markets/SKILL.md

# SKILL: Prediction Markets

> **Purpose:** Read live prices and size trades on Kalshi or Polymarket US when the current state uses MARKET mode.

## Getting live prices

Try in this order:

1. **Browser tool** (Claude desktop app open, or Claude in Chrome): open kalshi.com/sports or polymarket.us/sports and read the page. This is the live route. Reload just before giving a final answer.
2. **Web fetch** of the same pages: often a stored copy. Report its retrieval time. If it is over 15 minutes old, or the game is in progress, treat it as a preview only: no bet until I send the current price.
3. **My screenshot or typed price** from the app.

Avoid fetching api.elections.kalshi.com with web fetch: tests returned copies that were weeks old.

Only read prices. Never sign in, place an order or click a buy button.

## Percent shown is not the price paid

- The headline percentage may be a midpoint or last trade. EV needs the **Buy (ask) price** for the side I want. If it isn't visible, ask me for it.
- Both sides usually add to more than 100%. Market fair P = this side's price / sum of all sides (use bid-ask midpoints if shown). Include the tie where there is one.
- If the bid-ask gap is over 4 cents, or little is offered at the ask, pass or suggest a limit order.

## Math

```
c    = Buy price in dollars (58% = 0.58)
rate = 0.07 Kalshi taker, 0.05 Polymarket US taker   [check the current fee schedule]
fee  = rate x c x (1 - c) per contract, before rounding
cost = c + fee
EV%  = P(win) / cost - 1
Full Kelly fraction = (P(win) - cost) / (1 - cost)
Stake = bankroll x full Kelly x KELLY FRACTION, then apply tier and unit caps
Contracts = stake / cost, rounded down

Example: Kalshi, c = 0.58, my P(win) = 0.62, bankroll $1,000
  fee = 0.07 x 0.58 x 0.42 = 0.0171    cost = 0.5971
  EV = 0.62 / 0.5971 - 1 = +3.8%
  Full Kelly = 0.0229 / 0.4029 = 5.7%, quarter = 1.4% = $14 -> 23 contracts
```

Same 2% EV threshold as BOOK mode. If both platforms are available, compare **cost**, not the headline percentage.

## Before recommending

- Read the contract rules: overtime, ties, postponements and what counts as a win.
- Never use the market's own price as evidence that the market is wrong. P(win) must come from other data.
- Selling early means a second fee and the bid price. Don't count on it.

## Output changes in MARKET mode

```
Venue:       [Kalshi / Polymarket US]
Contract:    [exact market and side]
Buy price:   [X cents] | all-in cost after fee: [X cents]
Contracts:   [N] = $[stake] ([X] units)
Playable to: [highest buy price that still clears the EV threshold]
Price read:  [time and method: live browser / stored copy / from me]
```

CLV in MARKET mode = last price before the game starts - price paid. Positive is good.


---

# FILE: edge-detection/SKILL.md

# SKILL: Edge Detection

> **Purpose:** Convert raw data into a calculated edge. This is the mathematical core of the system. If there is no edge, there is no bet.

---

## Core principle

The market (sportsbook) sets an implied probability for every outcome after taking their cut (the vig). Your job is to estimate the *true* probability better than the market does, then bet when your estimate exceeds theirs by enough to overcome variance.

```
EV = Your P(win) × Decimal odds − 1   [at the actual price, vig included]
Bet only when: EV ≥ [EDGE THRESHOLD from Project settings]
In this file "Edge" in thresholds and tiers means EV.
The vig-free market probability is a baseline for your estimate only.
```

---

## Step 1 — Remove the vig

Sportsbooks build profit margin into every line. You must strip it out before comparing probabilities.

### Converting American odds to true implied probability

**For negative odds (favorites):**
```
Implied P = |odds| / (|odds| + 100)
Example: -150 → 150 / 250 = 0.600 = 60.0%
```

**For positive odds (underdogs):**
```
Implied P = 100 / (odds + 100)
Example: +130 → 100 / 230 = 0.435 = 43.5%
```

### Removing the vig (two-outcome markets)

```
Total implied = P(home) + P(away)   [will be > 1.0, that's the vig]
True P(home) = P(home) / Total implied
True P(away) = P(away) / Total implied

Example:
  Home: -110 → implied 52.38%
  Away: -110 → implied 52.38%
  Total: 104.76% (vig = 4.76%)
  True P(home) = 52.38 / 104.76 = 50.0%
  True P(away) = 52.38 / 104.76 = 50.0%
```

---

## Step 2 — Estimate your true probability

This is where skill separates from luck. Your model probability comes from combining:

### Factor weighting framework

```
Base probability (from historical matchup data):     30%
Recent form (last 10 games / 3 games for NFL):       20%
Injury adjustments:                                  25%
Situational factors (home/away, rest, travel):       15%
Market signal (sharp money, CLV trend):              10%
```

### Injury adjustments

These are rough guesses in spread points, runs or goals, NOT percentage points of probability. Never add them to a probability. Use them to estimate a fair line, then convert that to P(win). Do not count news the current line already reflects:

**NFL:**
```
Starting QB out:          -15 to -20 points (situational)
Starting QB limited:      -5 to -8 points
Key OL starter out:       -3 to -5 points (especially vs top pass rush)
WR1 out:                  -2 to -4 points
CB1 out:                  +2 to +4 for opposing offense
```

**NBA:**
```
Star player out (30+ min): -6 to -10 points on spread
Two starters out:          -10 to -15 points
Key bench wing out:        -1 to -2 points
```

**MLB:**
```
Ace → replacement starter: -1.5 to -2.5 run line shift
Closer out:                -0.2 to -0.4 runs
Key lineup spot out:       context-dependent (vs LHP/RHP matters)
```

**NHL:**
```
Starting goalie scratched: -0.3 to -0.6 on puck line
Top center out:            -0.2 to -0.3
```

### Situational adjustments

```
Home field advantage:
  NFL: +2.5 to +3 points (3 PPG historically)
  NBA: +3 to +4 points
  MLB: +0.2 to +0.3 runs
  NHL: +0.15 puck line

Rest advantage (days of rest difference):
  0 days vs 2+ days: +1.5 to +2 points
  Back-to-back (NBA): -3 to -5 points for B2B team

Travel fatigue:
  Cross-country west-to-east for 1pm ET game: -1 to -2 points
  3+ time zone shift: -1.5 to -2.5 points

Divisional games:
  Reduce spread by 20-25% (familiarity reduces edge for favorites)

Weather (totals, outdoor only):
  Wind > 20mph blowing in: -1.5 to -2.5 on total
  Precipitation: -0.5 to -1 on total
```

---

## Step 3 — Calculate EV

```
EV% = (Your P_win × Profit per unit) − (Your P_loss × Stake per unit)

Example:
  Bet: Team A -3.5 at -110
  Your P(win): 57%  |  Break-even P(win) at -110: 52.4%
  
  Decimal odds: 100/110 + 1 = 1.909
  Profit if win: $90.91 on $100 stake
  
  EV = (0.57 × $90.91) − (0.43 × $100)
     = $51.82 − $43.00
     = +$8.82 per $100 staked
     = +8.82% EV  ✅ exceeds 2% threshold
```

---

## Step 4 — Closing line value (CLV) as the real signal

CLV is the most important long-term metric in sports betting. If you consistently beat the closing line, you are finding real edge.

```
CLV is positive when the price you took is better than the closing price

Example:
  You bet -3.5 (-110)
  Game closes at -4.5 (-110)
  CLV = +1 point (you got the better number)
  
  You bet +130 on an underdog
  Game closes at +115
  CLV = positive (+130 pays more than the closing +115)
```

**Target:** Positive CLV on 55%+ of your bets over 200+ sample size = model is working.

Log CLV for every bet in your performance tracker.

---

## Step 5 — Market confidence tiers

Rate every candidate bet before sizing:

```
TIER A — HIGH CONFIDENCE
  Required: Edge ≥ 4% + sharp money aligned + sport context clean + CLV positive recent trend
  Unit cap: 5 (Kelly sets the stake)

TIER B — MEDIUM CONFIDENCE
  Required: Edge ≥ 2.5% + no sharp-against signal + context clean
  Unit cap: 3 (Kelly sets the stake)

TIER C — LOW CONFIDENCE / SPECULATIVE
  Required: Edge ≥ 2% + one of: sharp aligned or strong context signal
  Unit cap: 1 (Kelly sets the stake)

PASS
  Edge < 2% OR anti-bias check flags a red flag OR data is incomplete/stale
```

---

## Step 6 — Market types and their edge characteristics

### Spreads
- Most efficient market (hardest to beat)
- Best edge source: line movement + injury adjustments the public hasn't priced yet
- Avoid: Betting on stale lines when news broke in the last few hours

### Totals
- More inefficient than spreads (easier to find edge)
- Best edge source: weather, pace mismatches, key pitching/goalie props
- Watch for: Public love for overs (public bias inflates over odds)

### Moneylines
- High variance, but can find value on dogs
- Best edge source: injury to opposing star not yet priced
- Avoid: Heavy favorites at -200+ (very little value even when right)

### Player props
- Highest inefficiency (books offer hundreds, can't set them all perfectly)
- Best edge source: minutes projections vs injury news, opponent defensive matchup
- Caution: Sharp books limit winners quickly — protect access

---

## Quick reference: when to pass, always

| Situation | Action |
|-----------|--------|
| Edge < 2% | Pass |
| Data is from yesterday or older | Refresh, then decide |
| Starter not confirmed | Wait until confirmed or pass |
| Anti-bias check flagged | Rerun analysis cold — if same result, proceed |
| Already at MAX UNITS for the day | Pass even on good edges |
| Bankroll at stop-loss level | Pass — pause and reassess first |
| Sharp money against your model | Reduce confidence tier by one; re-examine |


---

# FILE: bankroll-management/SKILL.md

# SKILL: Bankroll Management

> **Purpose:** Tell Claude exactly how much to bet on every bet. The math that prevents going broke even when the model is right long-term.

---

## The single most important rule

**You can have a winning model and still go broke if you bet too much.**

Variance is real. A 58% win-rate model will lose 5, 6, 7 in a row — this is mathematically expected, not a sign the system is broken. Proper sizing ensures you survive the losing streaks that will inevitably come.

---

## The unit system

Everything is denominated in units. A unit = 2% of your current bankroll.

```
Starting bankroll: $2,000
Unit size: $40

Month 1 end bankroll: $2,400 (after +20%)
New unit size: $48  ← recalculate monthly
```

**Why 2%?** At 2% per unit and a maximum of 5 units per bet, your largest single bet is 10% of bankroll. Even a 10-bet losing streak (extremely rare with a positive EV model) at 5 units each costs about 65% — painful but survivable. At 5% units, the same streak wipes you out.

---

## Kelly criterion

Kelly gives the mathematically optimal fraction of bankroll to bet to maximize long-term growth.

### Full Kelly formula

```
Kelly % = EV / Win odds

Where:
  EV = your P(win) × decimal odds − 1
  Win odds = decimal odds − 1

Example:
  Your P(win): 57%  |  EV: 0.57 × 1.909 − 1 = 0.088
  Decimal odds: 1.909 (from -110)
  Win odds: 0.909
  
  Kelly % = 0.088 / 0.909 = 9.7%
```

### Fractional Kelly (what you actually use)

Full Kelly is mathematically optimal only if your probability estimate is perfectly accurate — which it never is. Use **quarter-Kelly (0.25×)** as the default:

```
Fractional Kelly stake = Full Kelly × 0.25
  
Example continued:
  Full Kelly: 9.7% of bankroll
  Quarter Kelly: 9.7% × 0.25 = 2.42% of bankroll
  At $2,000 bankroll: $48.40 stake ≈ 1.2 units
```

### Converting Kelly to units

```
Kelly stake ($) / Unit size ($) = Units to bet
Round to nearest 0.5 unit
Cap at MAX UNITS PER BET from project settings (default: 5)
```

---

## Bet sizing by confidence tier

Combine Kelly with confidence tier for final sizing:

```
TIER A (High confidence):
  Kelly result: any    → bet Kelly amount, max 5 units

TIER B (Medium confidence):
  Kelly result: any    → bet Kelly amount, max 3 units

TIER C (Low confidence):
  Kelly result: any    → bet Kelly amount, max 1 unit

PASS:                  → 0 units
```

---

## Daily exposure limits

```
Maximum units per day:       10 units total (from project settings)
Maximum units per bet:       5 units
Maximum units per sport:     6 units (don't over-concentrate)
Maximum same-team exposure:  8 units total in one day (spread + ML + prop)
```

If you've already placed 10 units of bets today and find another edge, **pass on it** rather than exceeding the daily cap.

---

## Bankroll growth recalibration

Recalculate unit size on the first of each month:

```
New unit size = Current bankroll × 0.02

If bankroll has grown:
  Example: $2,000 → $2,450 after month 1
  New unit: $2,450 × 0.02 = $49

If bankroll has declined:
  Example: $2,000 → $1,750
  New unit: $1,750 × 0.02 = $35
  (This automatically reduces exposure during losing periods)
```

**Never manually inflate unit size to chase losses.** The 2% rule already adjusts for you.

---

## Stop-loss rules

### Daily stop-loss
```
If you lose 5+ units in a single day:
  → Stop betting for the rest of the day
  → Review what happened (bad luck, bad model, bad data, tilt?)
  → Resume tomorrow with a clear head
```

### Drawdown stop-loss
```
If bankroll drops 20% from its highest point:
  → Pause all betting for 48 hours
  → Review the last 30 bets in your log
  → Identify: is this variance or model failure?
  → Assess: has something changed that your model isn't capturing?
  → Resume only when you can clearly articulate why the edge still exists
```

### Identifying model failure vs variance

This is the hardest judgment call. Use these signals:

| Variance (keep going) | Model failure (reassess) |
|---|---|
| Win% is close to expected (±5%) | Win% is significantly below model predictions |
| CLV is positive (you're beating the close) | CLV is negative (market consistently beats you) |
| Losing streaks cluster in one sport | Losses spread across all sports |
| Edge% looks right in retrospect | Edge% was calculated incorrectly |
| Injury variance, bad luck spots | You keep missing significant injuries |

---

## Parlay and same-game parlay rules

```
Parlays: Maximum 1 unit on any parlay, regardless of confidence
         Only parlay legs that are uncorrelated (different sports, different games)
         Never build a parlay to "juice up" a low-confidence play

Same-game parlays: Treat as speculative entertainment, not +EV plays
                   Maximum 0.5 units
                   Never let SGP count toward daily unit total (track separately)

Teasers: Only use 6-point NFL teasers through key numbers (3, 7, 10)
         Requires both legs to have genuine independent value
```

---

## Quick reference: sizing table

At $2,000 bankroll ($40/unit):

These are caps, not targets. Quarter-Kelly is usually much smaller: 4% EV at -110 is about 0.5 unit.

| Confidence | Max units | Max stake |
|---|---|---|
| High (Tier A) | 5 | $200 |
| Medium (Tier B) | 3 | $120 |
| Low (Tier C) | 1 | $40 |
| Parlay/SGP | 0.5–1 | $20–$40 |
| Pass | 0 | $0 |


---

# FILE: performance-tracking/SKILL.md

# SKILL: Performance Tracking

> **Purpose:** The feedback loop that tells you if your edge is real or imaginary. Without this, you're gambling. With it, you're running a business.

---

## Why tracking is non-negotiable

You cannot improve what you don't measure. The tracking system serves three purposes:

1. **Verify your edge is real** — ROI and CLV over 200+ bets is proof. Without it, all winning streaks and losing streaks are just noise.
2. **Identify where you're strongest and weakest** — maybe your NFL edge is real but your NBA model is broken. You can't know without data.
3. **Recalibrate bankroll sizing** — unit size adjusts monthly based on actual results.

---

## The bet log format

Every single bet gets logged in this format. Paste results back into the Claude Project after they're settled.

```
BET LOG ENTRY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Date:         [YYYY-MM-DD]
Sport:        [NFL / NBA / MLB / NHL / NCAAF / NCAAB]
Game:         [Away Team] @ [Home Team]
Market:       [Spread / ML / Total / Prop]
Pick:         [Team/Side + number]
Line taken:   [odds, e.g. -110, or contract price and fee]
State:        [FL / GA / other]
Venue:        [sportsbook or prediction market]
Stake:        [$amount] = [X units]
Confidence:   [Tier A / B / C]
EV% at time:  [calculated edge]

Closing line: [what line closed at]
CLV:          [+/- half points or % depending on market]

Result:       [Win / Loss / Push / Void]
P&L:         [+$XX.XX or -$XX.XX]
Notes:       [anything unusual — injury news broke after, bad beat, etc.]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Monthly performance review

At the start of each month, run this analysis on the previous month's bets:

### Overall summary

```
Total bets:
Wins / Losses / Pushes:
Win rate (%):
Units won/lost:
ROI (%):       = (Net P&L) / (Total amount wagered) × 100
Closing line value (avg): = average CLV across all bets
```

### By sport

```
| Sport  | Bets | W-L | Win% | Units | ROI  | Avg CLV |
|--------|------|-----|------|-------|------|---------|
| NFL    |      |     |      |       |      |         |
| NBA    |      |     |      |       |      |         |
| MLB    |      |     |      |       |      |         |
| NHL    |      |     |      |       |      |         |
| NCAAF  |      |     |      |       |      |         |
| NCAAB  |      |     |      |       |      |         |
```

### By bet type

```
| Market | Bets | Win% | ROI  |
|--------|------|------|------|
| Spread |      |      |      |
| ML     |      |      |      |
| Total  |      |      |      |
| Props  |      |      |      |
```

### By confidence tier

```
| Tier | Bets | Win% | ROI  | Expected Win% |
|------|------|------|------|---------------|
| A    |      |      |      | ~58%+         |
| B    |      |      |      | ~55-58%       |
| C    |      |      |      | ~53-55%       |
```

### CLV analysis

Closing line value is the most important long-term metric:

```
Average CLV positive = you are finding real edges before the market closes
Average CLV negative = the market knows better than your model (serious problem)

Target: Positive CLV on 55%+ of bets
Green flag: Avg CLV > +0.5 points/0.5%
Yellow flag: Avg CLV between 0 and +0.5 
Red flag: Avg CLV negative — model needs reassessment
```

---

## Model calibration (quarterly)

Every quarter, run a calibration check on your probability estimates:

### Probability calibration

Group bets by your predicted win probability and check actual results:

```
Predicted P(win): 53-55% → Expected actual win%: ~54%
Predicted P(win): 55-58% → Expected actual win%: ~56.5%
Predicted P(win): 58-62% → Expected actual win%: ~60%

If actual win% is consistently below predicted P:
  Your model is overconfident → raise the edge threshold or shrink estimates toward the market
  
If actual win% is consistently above predicted P:
  Your model is underconfident → you may be leaving money on the table
```

### Brier score (simplified)

```
For each bet:
  Brier contribution = (P_predicted - Actual_outcome)²
  Actual_outcome = 1 if won, 0 if lost

Average Brier score:
  < 0.22: Good calibration
  0.22-0.25: Acceptable
  > 0.25: Recalibrate model
```

---

## Red flag patterns to watch for

After every 50 bets, scan for these warning signs:

```
⚠️  Win rate below 50% over last 20 bets on -110 lines (expected >52.4%)
⚠️  Negative CLV trend — market consistently smarter than your timing
⚠️  One sport responsible for most losses — model may be broken for that sport
⚠️  High EV predictions but actual results diverging significantly
⚠️  Bankroll down 15%+ from high — approaching stop-loss territory
⚠️  Bet frequency increasing (are you forcing action when there's no edge?)
⚠️  Increasing unit sizes on losers (tilt behavior)
```

---

## Monthly bankroll update

After running the monthly review, update the project configuration:

```
Previous bankroll: $X
Monthly P&L: +/- $Y
New bankroll: $Z
New unit size: $Z × 0.02 = $W

Key insight this month: [what worked, what didn't]
Model adjustments: [any changes to edge thresholds, sport focus, etc.]
```

---

## Sharing back to Claude

Paste your bet log into the Project conversation with this prompt:

```
"Update my performance log with these results: [paste bet log entries]
Then give me my current ROI, units won this month, and your assessment 
of whether my edge looks real or like variance."
```

Claude will parse the log, update the running statistics, and give you an honest assessment.

---

## Sample running totals format

Keep a running total in the Project so Claude can reference it:

```
RUNNING TOTALS (as of [date])
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Total bets all-time:     [N]
Overall W-L:             [W]-[L]-[P]
Total units wagered:     [X]
Net units:               [+/- Y]
Overall ROI:             [Z%]
Current bankroll:        $[amount]
Unit size:               $[amount]
Best sport (ROI):        [sport] at [%]
Worst sport (ROI):       [sport] at [%]
Avg CLV (all-time):      [+/- X pts]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```


---

# FILE: shared/anti-bias-checklist.md

# Anti-Bias Checklist

> Run every candidate bet through this list before finalizing. A single red flag doesn't mean "no bet" — it means "rerun the analysis cold and make sure the edge is real, not emotional."

---

## The checklist

For every bet Claude recommends, verify:

### Recency bias
```
□ Am I overweighting last week's performance?
  Red flag: "They looked great last Thursday" without supporting data
  Test: Does the edge still exist if I ignore the last 2 games?
```

### Narrative trap
```
□ Is there a compelling story I'm fitting data around?
  Red flag: "They're due for a win" / "They always show up in big spots"
  Test: Strip the narrative — what do the numbers say without the story?
```

### Public contrarian trap
```
□ Am I fading the public just to be contrarian?
  Red flag: Fading a team only because 70% public is on them, no model backing
  Test: Do I have a calculated edge independent of the public % signal?
```

### Recency market bias
```
□ Has the market already priced in the thing I think is my edge?
  Red flag: Thinking you know about an injury "before the market" when the line already moved
  Test: Check the line movement — if it's already moved 1+ points, the market knows
```

### Confirmation bias
```
□ Am I only looking at data that supports the bet I already want to make?
  Red flag: Found three supporting stats and ignored two contradicting ones
  Test: Actively search for the case AGAINST the bet — does the edge survive?
```

### Tilt detection
```
□ Am I betting this game because I lost earlier today and need to recover?
  Red flag: Increasing unit size after a losing streak
  Red flag: Betting a sport or market I don't normally bet "for action"
  Test: Would I have identified this bet if I'd had a winning day?
```

### Name/brand bias
```
□ Am I overweighting a famous player or program?
  Red flag: "LeBron won't let his team lose" / "Alabama always covers"
  Test: Replace the team names with anonymous Team A and Team B — would you still bet it?
```

### Recency line movement confusion
```
□ Am I chasing a line that already moved in the direction I wanted?
  Red flag: Bet was +3 when I found it; now it's -1 and I'm still taking it
  Rule: If the line moved more than 1 point against you before you bet, recalculate EV
```

### Sample size delusion
```
□ Am I citing trends with too-small sample sizes?
  Red flag: "They're 5-0 ATS in night games" (5 games means nothing)
  Red flag: "This pitcher is 8-1 in day games" (ERA splits need 200+ IP to matter)
  Rule: Minimum 20 data points for any trend to be considered meaningful; 50+ preferred
```

---

## How to handle red flags

```
0 red flags → proceed with calculated confidence tier
1 red flag → reduce confidence tier by one level (Tier A → B, Tier B → C)
2 red flags → reduce to Tier C (1 unit max) or pass
3+ red flags → pass, regardless of calculated EV
```

---

## The 10-second gut check

Before every bet, ask:

> *"If I had to explain this bet to a skeptical professional bettor, would my reasoning survive 5 minutes of questioning?"*

If the answer is "probably not" — pass.

---

## Post-bet check (before confirmation)

After deciding to bet but before placing:

```
□ Did I get the best available line? (check 2+ books minimum)
□ Is the game/market I calculated still the same? (lines shift)
□ Is there any breaking news in the last 2 hours I might have missed?
□ Does my unit size follow the bankroll rules?
□ Have I hit my daily unit cap?
```


---

# FILE: shared/output-format.md

# Output Format

> Every bet recommendation uses this exact format. Consistency makes it fast to read, log, and act on.

---

## Daily output template

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📅  [DATE]
🏦  BANKROLL: $[amount] | UNIT: $[unit size]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[TIER A BETS FIRST, THEN TIER B, THEN TIER C]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔵 BET #[N] — [HIGH / MEDIUM / LOW] CONFIDENCE ([X] units)

Sport:      [NFL / NBA / MLB / NHL / NCAAF / NCAAB]
Market:     [Spread / Moneyline / Total / Prop]
Pick:       [Team or side + number]
Book:       [Venue for the current state; in MARKET mode use the prediction-markets fields]
Line:       [odds, e.g. -110 or +145]
Stake:      $[dollar amount] ([X] units)
EV%:        +[X.X]% (estimate)
Playable to: [worst price that still clears the EV threshold]

Reasoning:
[2-4 sentences max. State the specific edge: what data point creates the value,
what the market is missing, what the model shows vs what the line implies.
No narrative fluff — just the signal.]

Closing target: [What line you expect it to close at — used for CLV tracking]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Repeat block for each bet]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⛔ PASS: [N] other games reviewed — no qualifying edge.
[One-line note on the closest near-miss if useful, e.g. "Lakers came close at +1.8% EV but below threshold."]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 LOG ENTRIES (copy-paste after results):

[Pre-formatted bet log entries for each recommended bet, ready to paste back]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Confidence tier indicators

```
🔵 Blue = Tier A (High) — max 5 units — EV ≥ 4%, all signals aligned
🟡 Yellow = Tier B (Medium) — max 3 units — EV ≥ 2.5%, clean context
⚪ White = Tier C (Low) — max 1 unit — EV ≥ 2%, one strong signal
⛔ Red = Pass — insufficient edge
```

---

## "No bets today" output

When no qualifying edges are found, don't force recommendations:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📅  [DATE]
🏦  BANKROLL: $[amount] | UNIT: $[unit size]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⛔ NO QUALIFYING BETS TODAY

[N] games reviewed. Strongest candidate was [game] at +[X]% EV — below the
[threshold]% minimum. Passing is the right move.

Bankroll protected. Check back tomorrow.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Single game analysis output

When asked "should I bet [specific game]?":

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ANALYSIS: [Away] @ [Home] | [Market]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CURRENT LINE:     [line + odds at best book]
OPENING LINE:     [opening]
MOVEMENT:         [direction + what it signals]

MY P(WIN):        [X]%
MARKET P(WIN):    [X]% (vig-removed)
BREAK-EVEN P:     [X]% (at the actual price)
EV:               [+/- X]%

INJURY IMPACT:    [key notes or "none significant"]
SITUATIONAL:      [key notes or "clean"]
WEATHER:          [if outdoor, or "N/A"]
SHARP ACTION:     [signal or "neutral"]
BIAS CHECK:       [passed / flagged — reason]

VERDICT:          [BET — Tier X, Y units] or [PASS — reason]
REASONING:        [2-3 sentences]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Performance review output

When asked for a performance update:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PERFORMANCE REVIEW — [Period]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

OVERALL
  Record:       [W]-[L]-[P]
  Units:        [+/- X]
  ROI:          [X]%
  Avg CLV:      [+/- X pts]

BY SPORT       Record    ROI
  NFL:         [W-L]     [%]
  NBA:         [W-L]     [%]
  MLB:         [W-L]     [%]
  NHL:         [W-L]     [%]

ASSESSMENT
  Edge status: [Real / Variance / Concern — with brief explanation]
  
  Strongest area:   [sport/market at best ROI]
  Weakest area:     [sport/market to examine]
  
  Recommendation:   [continue / adjust / pause — with reason]

UPDATED UNIT SIZE: $[new unit at 2% of current bankroll]
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```


---

# FILE: sport-specific/nfl/SKILL.md

# SKILL: NFL Context

> **Purpose:** Sport-specific knowledge that adjusts edge calculations for NFL-specific factors the base model doesn't capture.

---

## Key edge sources in NFL betting

### 1. Quarterback injuries (highest impact in sports)
- Starting QB out → reduce team to -15 to -20 points depending on backup quality
- Backup quality tiers:
  - Proven starter: -5 to -8 points
  - Career backup with starts: -10 to -13 points
  - Practice squad call-up: -18 to -22 points
- **Always confirm QB status** before betting any NFL game

### 2. Offensive line integrity
- OL is underweighted by public; sharps attack it heavily
- Missing 2+ OL starters against elite pass rushers → -3 to -5 points
- Check: starting RT/LT/LG matchup vs opponent's top pass rusher

### 3. Divisional game reduction
- Familiarity reduces betting edges; reduce spread by 20-25%
- Example: 6-point favorite in a non-division game → treat as 4.5–5 in division
- Second matchup in same season (rematches): reduce further — defense has game film

### 4. Situational spots
Identify these before every game:

**Trap game:**
- Team coming off huge win against elite opponent
- Facing a clearly inferior but trappy opponent
- Next week: another elite opponent (look-ahead risk)
- Lean: against the trap team (especially if heavy favorite)

**Revenge spot:**
- Team facing a team that beat them badly last season or earlier this year
- Especially if a key player was injured in that game
- Lean: slight favor to revenge team

**Primetime spots:**
- Teams with poor primetime records (MNF/SNF/TNF)
- Some teams consistently underperform under lights — check historical record
- Short-week games (Thursday Night Football): rest and injury impacts amplified

**Bye week advantage:**
- Team coming off bye: +1.5 to +2.5 points on spread
- Team playing team coming off bye: slight disadvantage

### 5. Weather (totals only)
- Wind > 15mph: reduce total by 1.5–2.5 points; lean under
- Precipitation: -0.5 to -1.0 on total
- Cold temps below 25°F: reduce total by 1–1.5 points
- Dome teams playing outdoors in bad weather: additional -2 to -3 points

### 6. DVOA context
- Reference Football Outsiders DVOA (Defense-adjusted Value Over Average)
- Search: `Football Outsiders DVOA current week`
- High-DVOA offense vs low-DVOA defense: edge exists even if line looks right
- Specifically: passing DVOA differential is strongest predictor

### 7. Pace and totals
- Calculate: (Team A plays/game + Team B plays/game) / 2 vs league average
- Fast pace teams: lean over on totals
- Search: `[team] pace of play [current season]`

### 8. Public bias patterns
- Public loves: favorites, home teams, overs, prime time games, winning teams
- Books shade lines 0.5–1 point to account for public bias on heavily bet games
- Contrarian value exists when 70%+ public on one side and line doesn't move toward them

---

## NFL-specific red flags (lean to pass)

```
❌ QB status not confirmed by Thursday (for Sunday games) — wait or pass
❌ Heavy public underdog + line moving against you (double public play)
❌ Revenge spot for the team you're picking against (they have motivation)
❌ Team on short week with injury to key skill position
❌ Divisional game where underdog has won last 3 meetings
❌ Total hasn't moved despite major injury news — sharp books disagree
```

---

## Bet type preferences by situation

| Situation | Preferred bet type |
|---|---|
| Key injury news dropped today | Spread or ML (adjusts fastest) |
| Strong weather forecast | Total (over/under), lean under |
| Divisional game, close line | ML on underdog (reduce spread risk) |
| Blowout candidate (elite vs cellar) | First half spread (reduces garbage time noise) |
| High-total game | First half over (prevents late game script affects) |
| Public darling | Fade via ATS underdog |

---

## Sources to search for NFL context

```
Search queries to use:
"[team] depth chart this week [date]"
"[team] practice report [Wednesday/Thursday/Friday]"
"Football Outsiders DVOA week [N]"
"[team] snap counts week [N]"
"[team] pace of play [season]"
"[QB name] injury update [date]"
"NFL line movement [date]"
```


---

# FILE: sport-specific/nba/SKILL.md

# SKILL: NBA Context

> **Purpose:** NBA-specific factors that dramatically affect line value and are frequently mispriced by the market.

---

## Why NBA is one of the most bettable sports

- Long season (82 games) = massive data sample
- Injuries announced same-day but often predictable if you follow beat reporters
- Rest/fatigue effects are measurable and consistent
- Back-to-back performance decline is well-documented
- Public overweights star names; sharps exploit team-level factors

---

## Highest-impact NBA factors

### 1. Rest and back-to-backs (single biggest edge)

```
B2B: Team playing second game of back-to-back

Historical performance drop (B2B road game):
  Win rate: ~4-5% below expected
  Point differential: -2.5 to -4.5 points vs rested opponent

B2B home game:
  Slightly better than road, but still -1.5 to -2.5 points
  
Second road game in 3 nights:
  -3 to -5 points adjustment
  
Stars on B2B:
  Rest management common — check if star is likely to sit
  Search: "[player] rest [tonight's date]" or "[team] load management"
```

**Key context:** The line often doesn't fully adjust for B2B because public bets on names, not schedules. This is one of the most consistent edges in the NBA.

### 2. Load management and rest days

```
Signs a star might sit:
  - B2B with low-stakes game
  - Minor nagging injury reported in week
  - Teams that have historically load-managed (Lakers, Clippers, Spurs-era)
  - Returning from recent absence

If star sits: adjust line -6 to -10 points depending on player
If you suspect rest but it's not confirmed: reduce confidence tier by one
```

### 3. Pace and totals

```
Calculate expected pace:
  Team A pace rank (possessions per 48 min) + Team B pace rank / 2 vs league average

Fast-fast matchup: over-lean on total
Slow-slow matchup: under-lean on total
Fast vs slow: total is usually set correctly, look elsewhere

Source: Search "[team] pace per 100 possessions [season]" or Basketball-Reference
```

### 4. Three-point variance

NBA totals have high variance due to three-point volume. Adjust:

```
High-3PT-attempt teams: total variance is higher, widen your confidence intervals
Games with two high-3PT teams: avoid totals unless edge is very large (>4%)
Regression: if team shot 45% from 3 last week, expect regression to 36-38%
```

### 5. Officiating crew

```
Fast whistle refs = more free throws = more points (lean over on totals)
Slow whistle refs = fewer stoppages = lean under

Search: "NBA referee [tonight] crew" 
        "NBA referee foul rate stats [season]"

Source: Official NBA referee assignments usually posted day-of
```

### 6. Defensive matchup (for props)

```
For player props:
  [Player position] vs [opponent defensive rating vs that position]
  Example: PG prop → check opponent's defensive rating against PGs

Source: Search "[team] defensive rating vs [position] [season]"
NBA.com has positional defensive tracking
```

### 7. Home court advantage

```
Standard: +3 to +4 points
Exceptions (higher HCA):
  - Denver Nuggets (altitude factor) → +5 to +6
  - Oklahoma City (crowd, new era): +4 to +5
  - Miami (road team fatigue in humidity): slight lean
  
Diminished HCA:
  - Teams with poor home record in current season (check standings)
  - Rivalry games with large away fan presence in market
```

---

## NBA-specific red flags

```
❌ Starting lineup not confirmed when you're betting a prop — wait until official
❌ Total set around a major number (210, 220, 230) — sharpest markets cluster here
❌ Home favorite in a 0-game (meaningless game, playoff positioning locked up)
❌ B2B team on BOTH sides — variance spike, no directional edge
❌ Returning from injury game — star playing but minutes restriction likely
❌ Teams that have played 4 games in 6 nights — cumulative fatigue
```

---

## Sources to search

```
"[team] injury report [today]"
"[player] sitting out tonight [date]"
"NBA schedule rest teams tonight"
"[team] pace per 100 possessions [season]"
"NBA referees tonight assignment"
"[team] back-to-back schedule [month]"
"[player] load management history [season]"
```

---

## Quick adjustments table

| Situation | Adjustment |
|---|---|
| Away team on B2B | -3.5 to -4.5 points |
| Home team on B2B | -2 to -3 points |
| Star sitting (confirmed) | -7 to -10 points |
| Back-to-back total (both rested) | Use pace model |
| Back-to-back total (one tired) | -4 to -6 on total |
| Altitude game (Denver) | +1 to +2 to home side |
| High foul-rate ref crew | +3 to +5 on total |
| Low foul-rate ref crew | -2 to -4 on total |


---

# FILE: sport-specific/mlb/SKILL.md

# SKILL: MLB Context

> **Purpose:** MLB betting is dominated by two things: pitching and weather. Get these right and you have a structural edge most public bettors ignore.

---

## The hierarchy of MLB betting factors

```
1. Starting pitcher matchup           (most important by far)
2. Weather conditions                 (Wrigley wind → massive)
3. Bullpen strength and availability  (often mispriced)
4. Park factors                       (Coors vs Petco are different sports)
5. Platoon advantages                 (LHP vs RHH lineups)
6. Lineup construction and injuries   (secondary)
```

---

## Starting pitcher analysis

### The must-confirms before any MLB bet

```
ALWAYS verify before betting:
1. Starting pitcher is confirmed (don't bet on rumored starters)
2. Check: has this starter been rescheduled or pushed back?
3. Pitch count limits (especially early season or after long layoff)

Search: "[Pitcher name] pitching tonight [date]"
        "[Team] starting pitcher [today]"
```

### Pitcher metrics to pull

```
ERA: rough baseline, highly volatile in small samples
FIP (Fielding Independent Pitching): better predictor than ERA
xFIP: even better, controls for HR rate regression
WHIP: control proxy
K%: strikeout rate (sustainable skill)
BB%: walk rate (sustainable skill)
HR/9: home run rate (regresses toward mean)

Use: FIP and xFIP over ERA for any analysis
Source: FanGraphs.com — search "[pitcher] stats [season]"
```

### Splits that matter

```
vs LHH vs RHH: most pitchers have a dominant side
  If pitcher is LHP and lineup is RHH-heavy: disadvantage for pitcher
  
Home vs Away splits: some pitchers dramatically better at home
  Search: "[pitcher] home away splits [season]"
  
Recent form (last 3–5 starts):
  Velocity trend (up or down from season avg)?
  Command metrics improving or declining?
  
Day vs Night: smaller but real for some pitchers
First time through order vs second time:
  Many relievers used strategically to limit exposure
```

### Park-adjusted ERA

Some parks inflate or deflate offense significantly. Always apply park factor:

```
Hitter-friendly parks (lean over on totals):
  Coors Field (COL): +15-20% run inflation — always lean over here
  Great American Ballpark (CIN): +8-10%
  Globe Life Field (TEX): +5-8%
  Fenway Park (BOS): +5-7%

Pitcher-friendly parks (lean under on totals):
  Oracle Park (SF): -8 to -12% run suppression
  Petco Park (SD): -8 to -10%
  T-Mobile Park (SEA): -6 to -8%
  Dodger Stadium (LAD): -5 to -7%

Source: Search "MLB park factors [season]" — Baseball Savant has current data
```

---

## Bullpen analysis

Bullpen state is frequently mispriced because it changes day-to-day and public doesn't track it.

### Check before every bet

```
Search: "[team] bullpen usage last 3 days"
        "[team] reliever availability [date]"

Key questions:
- Closer available? (pitched 2+ consecutive days = likely unavailable)
- Setup men taxed in recent blown saves or extra-inning games?
- Any bullpen arms just called up or sent down?
```

### Bullpen adjustment

```
Taxed bullpen (key arms pitched 2 of last 3 days):
  Adjust total up by 0.3 to 0.6 runs
  Slight lean on opponent's offense for back half of game

Fresh bullpen:
  Slight under lean (games managed to close)
  
Notably bad bullpen (ERA > 5.00 entering game):
  Adjust up 0.5 to 1.0 runs on total
```

---

## Weather analysis

### Wind (most critical factor)

```
Wind direction at MLB parks varies by field orientation — always check:

Blowing OUT (toward OF fences):
  > 10 mph: lean over +0.5 runs
  > 15 mph: lean over +1.0 to +1.5 runs
  > 20 mph: lean over +2.0 runs

Blowing IN (toward home plate from OF):
  > 10 mph: lean under -0.5 runs
  > 15 mph: lean under -1.0 to -1.5 runs
  > 20 mph: lean under -2.0 runs

Cross wind: minimal impact on totals

Wrigley Field special case:
  Wind out to CF or L at 15+ mph: total can be 2-3 runs higher
  Wind in at 15+ mph: games frequently go under by 2+ runs
  Always check: "Wrigley Field wind forecast [game time]"
```

### Temperature

```
< 50°F: -0.3 to -0.5 runs on total (ball doesn't carry as far)
> 90°F: +0.2 to +0.4 runs (ball carries slightly further, fatigue factor)
```

---

## Platoon advantages

```
LHP vs heavy RHH lineup: pitcher disadvantage
RHP vs heavy LHH lineup: pitcher disadvantage

Strong platoon lineup vs LHP:
  Team with RHH-heavy lineup facing LHP: offensive lean

Check: "[team] lineup vs LHP/RHP splits [season]"
       "wRC+ vs LHP/RHP [team] [season]"
```

---

## MLB betting types

```
Runline (-1.5 / +1.5):
  Best for: Strong pitching matchups where ace should dominate
  Avoid: High-total games, Coors Field

Moneyline:
  Best for: Heavy underdog dogs with good pitching (price compression)
  Fade: -200+ favorites — poor value even at high win probability

Totals:
  Best bet in MLB — weather, park factors, pitching create genuine edges
  Most consistent edge source

First 5 innings (F5):
  Bet only the starting pitchers' contributions
  Eliminates bullpen variance
  Best when: Ace vs weak starter where run support is likely early
  
First inning:
  High-variance prop, but useful when: power lineup vs RHP first time through
```

---

## Red flags (lean to pass)

```
❌ Opener or bulk pitching game announced (eliminates starter edge)
❌ Game 3 of a series in late season with nothing on the line
❌ Starter has thrown 85+ pitches in each of last 2 starts (may be on limit)
❌ Coors Field total bet without confirming current wind forecast
❌ Bullpen game for both teams (total becomes coin flip)
❌ Extra-inning game yesterday — both bullpens taxed
```

---

## Key sources

```
FanGraphs: pitcher FIP, xFIP, splits — fangraphs.com
Baseball Savant: statcast data, park factors — baseballsavant.mlb.com
Rotoworld: injury and lineup news
Beat reporters: most reliable for day-of lineup changes
Weather Underground: ballpark-specific hourly forecasts

Searches:
"[pitcher] FanGraphs [season] stats"
"[team] lineup today [date]"
"[city] hourly weather forecast [date]"
"MLB park factors [current season]"
"[team] bullpen ERA [last 7 days]"
```


---

# FILE: sport-specific/nhl/SKILL.md

# SKILL: NHL Context

> **Purpose:** NHL betting is fundamentally a goaltending market. Getting goalie right is 60% of the edge.

---

## The NHL betting hierarchy

```
1. Goalie matchup         (dominant factor — confirm before any bet)
2. PDO and regression     (luck normalization — massive edge source)
3. Corsi/Fenwick metrics  (possession-based true quality)
4. Schedule and fatigue   (B2B in NHL significant)
5. Power play differential (special teams matter in close games)
```

---

## Goaltending (most critical)

### Always confirm before betting

```
Starting goalies are NOT official until 30-60 minutes before puck drop.
Never bet an NHL game without confirmed goalies.

Search: "[team] starting goalie tonight [date]"
        "NHL starting goalies [today]"
        "@DailyFaceoff on Twitter/X" (most reliable source)
```

### Goalie quality tiers

```
Tier 1 (Elite): SV% > .920 (5-year), GAA < 2.50
Tier 2 (Above avg): SV% .912-.920
Tier 3 (Average): SV% .905-.912
Tier 4 (Below avg): SV% < .905

Matchup: T1 vs T4 → significant goalie edge
Matchup: T1 vs T3 → moderate edge
Matchup: T2 vs T2 → no goalie edge, use other factors

Backup goalie: adjust line -0.3 to -0.6 on puck line
Elite backup vs weak starter: may flip the value
```

### Goalie fatigue

```
Playing every other game: normal NHL rotation, no adjustment
Playing 3+ games in 5 nights: fatigue factor, slight lean against
Last start: was it a high-save-count game (40+ saves)? Fatigue risk
```

---

## PDO and regression (highest edge-per-insight ratio)

PDO = Team SH% + Team SV% (combined). League average is always ~100%.

```
PDO > 104 = team is unsustainably hot (expect regression to ~100%)
PDO < 96  = team is unsustainably cold (expect positive regression)

Teams with PDO > 104 in wins column are due for a correction.
Teams with PDO < 96 are likely better than their record suggests.

Lean: Fade high-PDO teams, back low-PDO teams (for value, not blindly)

Source: Search "[team] PDO [season]" or Natural Stat Trick (naturalstattrick.com)
```

---

## Corsi and Fenwick (possession metrics)

These measure shot attempt dominance — the best predictor of future performance.

```
CF% (Corsi For%): Team's shot attempts / (Team's + Opponent's shot attempts)
FF% (Fenwick For%): Same but excludes blocked shots

CF% > 55%: team is dominating possession
CF% 50-55%: slight possession edge
CF% < 45%: being dominated (even if winning via goaltending or power play)

Use: Teams with high CF% but bad record = value bet (process is right, results will follow)
     Teams with low CF% but good record = fade candidate

Source: naturalstattrick.com — sort by CF% at even strength
```

---

## Schedule and fatigue

```
Back-to-back adjustment:
  Road B2B: -0.2 to -0.4 on puck line
  Home B2B: -0.1 to -0.2 on puck line
  
3-in-4 nights (third game):
  -0.3 to -0.5 on puck line regardless of home/away

Note: NHL teams are experienced with B2B — effect smaller than NBA
      BUT: second game with backup goalie in net = significant value

Travel adjustment:
  Cross-country overnight travel: slight fatigue (-0.1 to -0.2)
  Within-division travel: minimal
```

---

## Special teams differential

```
Power play and penalty kill differential matters more than public thinks:

PP% difference > 8 points: 0.2 to 0.3 puck line adjustment toward better PP team
PK% difference > 8 points: 0.2 to 0.3 puck line adjustment toward better PK team

Source: Search "[team] power play percentage [season]"
NHL.com tracks this under team stats
```

---

## NHL totals (over/under puck totals)

```
Standard total: 5.5 or 6 goals

Lean over when:
  Both teams in top-third of pace (shots for/60)
  Both goalies are Tier 3 or below
  Both teams with positive PDO regression due
  Divisional game with recent history of high-scoring matchups
  
Lean under when:
  Elite goalie matchup (both Tier 1)
  Both teams with high PDO (regression due)
  One team dominant CF% → clean defensive structure
  Late-season game with playoff positioning locked
```

---

## Regulation result vs including OT

```
Most NHL bets are on "regulation and OT" or "including OT/SO"
Be aware: ~25% of NHL games go to OT/SO

Puck line (-1.5 / +1.5):
  Much harder to cover -1.5 when 25% of games go to 1-goal OT outcomes
  Best on: games with clear talent gap and strong starting goalie for favorite
  Avoid puck line when: teams evenly matched or close recent head-to-head
  
ML:
  Underdogs win more often than in other sports (goalies can steal games)
  +130 to +165 underdogs often offer positive EV in close matchups
```

---

## Red flags

```
❌ Goalie not confirmed — always wait, never assume
❌ Team with PDO > 106 riding a long win streak (peak fade spot)
❌ Backup goalie rumored but not confirmed — wait for official word
❌ Betting the total without checking both goalies' recent form
❌ Divisional playoff race game — motivational factor compresses line value
❌ Both teams coming off games last night in different cities
```

---

## Key sources

```
Natural Stat Trick: naturalstattrick.com (best advanced stats source, free)
DailyFaceoff: dailyfaceoff.com (goalie confirmations)
EliteProspects: lineup tracking
MoneyPuck: model-based projections

Search queries:
"[team] starting goalie tonight"
"NHL starting goalies confirmed [date]"
"[team] Corsi For% [season] [naturalstattrick.com]"
"[team] PDO [season]"
"[team] power play percentage [season]"
"[team] goals for per game [season]"
```


---

# FILE: sport-specific/ncaa/SKILL.md

# SKILL: NCAAF/NCAAB Context

> **Purpose:** College sports have the widest talent gaps and the most public bias of any major betting market — which creates the best fade opportunities.

---

## Why college sports are worth betting

- Public massively overweights brand names (Alabama, Duke, Kentucky, Ohio State)
- Lines set to attract balanced action, not to be accurate — more inefficiency
- Huge talent gaps between power conferences and mid-majors
- Home field/court advantage more pronounced than pro sports
- Injury and transfer portal information is poorly tracked by casual public

---

## NCAAF — College Football

### Where the edges live

**1. Line shopping around public bias**
```
Power brand teams (Alabama, Ohio State, Michigan, Georgia):
  Public piles on these teams regardless of opponent quality
  Books shade lines 1-3 points to compensate
  Fade signal: 75%+ public on brand-name team in a game they should win easily
  Edge: Back the less-followed opponent if line has been inflated
```

**2. Home field advantage (much larger than NFL)**
```
Major program at home: +6 to +10 points (vs +3 in NFL)
Mid-major at home vs power program: +7 to +12 points
"Hostile environment" games (night games, rivalry):
  LSU Tiger Stadium (Death Valley): +3 to +4 beyond standard
  Iowa at Kinnick (night): +2 to +3 beyond standard
  Nebraska at night: +2 to +3 above standard
```

**3. Line movement patterns**
```
College football lines move more dramatically on public money than NFL
Reverse line movement is a very strong signal in NCAAF
Watch: Opening line Sunday evening → current line
If 80% public on Team A and line moved toward Team B → very strong fade Team A signal
```

**4. Quarterback and transfer portal**
```
Transfer portal has dramatically changed year-to-year roster stability
New starting QB's first road game: -3 to -5 points
QB who transferred from a stronger program to weaker: check stats carefully
Search: "[team] starting QB [season]" and "[QB name] transfer portal history"
```

**5. Situational spots**
```
Big game hangover:
  Team coming off massive upset (won as huge underdog) → letdown spot next week
  
Weather (especially late season):
  November games in cold/snow: similar to NFL rules (wind > 15mph, lean under)
  
Point total variance:
  NCAAF totals range widely (37 to 75+) — always check team scoring pace
  Search: "[team] points per game [season]"
```

### NCAAF red flags
```
❌ Conference championship implications → both teams play their best, lines efficient
❌ Bowl games early in bowl season → motivation varies wildly, player opt-outs
❌ Teams traveling across 3+ time zones for 11am local time kickoff
❌ Backup QB starting against Power 5 defense → total tanks dramatically
❌ Teams with opt-outs declared before bowl game (check roster carefully)
```

---

## NCAAB — College Basketball

### The college basketball edge landscape

**1. KenPom and advanced metrics**
```
KenPom.com is the gold standard for college basketball analytics.
Every recommendation should reference:
  AdjO (Adjusted Offensive Efficiency per 100 possessions)
  AdjD (Adjusted Defensive Efficiency per 100 possessions)
  Tempo (how fast does the team play)
  Luck rating (how much have results beaten/missed expected)

Search: "KenPom [team] [season]" or go to kenpom.com directly
Teams with high Luck rating are regression candidates
```

**2. Pace-of-play matchups (most valuable in NCAAB)**
```
Tempo × Opponent Tempo = Expected game pace

Fast team vs fast team (both top-25% in tempo): high-scoring, lean over
Slow team vs slow team (both bottom-25% in tempo): lean under, strong signal
Fast vs slow: game pace is a toss-up, lines usually adjust correctly

KenPom tempo values:
  >72 possessions per game: fast
  65-72: average
  <65: slow
```

**3. Home court advantage**
```
NCAAB home court: larger than NBA (+5 to +8 points for major programs)
True home environments:
  Cameron Indoor (Duke): +2 to +3 additional
  Allen Fieldhouse (Kansas): +2 to +3 additional
  Rupp Arena (Kentucky): +1 to +2 additional
  Phog Allen, Maples, Mackey: strong additional edges

Neutral site games:
  Reduce home advantage to 0, adjust for which team has more local fan support
```

**4. Conference play and familiarity**
```
In-conference opponents play each other twice — second meeting:
  Defensive adjustments made, offenses scouted thoroughly
  Reduce expected edge in spread; consider ML for underdog instead
  
Rivalry games:
  Familiarity compresses advantages; lean toward close games and unders
```

**5. Player foul trouble and depth**
```
Limited depth (7-man rotation) teams:
  Foul trouble affects these teams disproportionately
  If key player is foul-prone, lean toward opponent in close game

Elite single-player-dependent teams:
  If that player misses: line is dramatically mispriced if books haven't adjusted
  Search: "[player] injury update tonight [date]"
```

**6. Tournament betting (March Madness)**
```
Specific tournament edges:
  12-seed vs 5-seed: historically break even or slight 12-seed value
  Mid-major with elite KenPom rating vs brand-name Power 5 team: fade the brand
  Teams that travel far from home region: slight disadvantage
  First games after long travel: check tip-off time vs travel distance
  
Best Tournament approach:
  Focus on teams where KenPom strength is much better than seed suggests
  Search: "KenPom [year] tournament bracket" for team efficiency ratings
```

### NCAAB red flags
```
❌ Teams playing 3rd game in 5 days (conference tournaments): fatigue real
❌ Star player in foul trouble history vs physical opponents
❌ Teams with known internal issues (coaching changes, team chemistry news)
❌ Late-season games where team has clinched seeding (effort risk)
❌ Betting a total without checking pace matchup first
```

---

## Key sources

```
KenPom.com — best analytics, subscription worth it if betting regularly
Bart Torvik (T-Rank) — free KenPom alternative, excellent
ESPN BPI — basic but free
Team beat reporters — local papers and athletic department sites for injury news

Search queries:
"KenPom [team] efficiency [season]"
"[team] adjusted tempo [season]"
"[team] injury [date] today"
"NCAAF line movement [date]"
"[team] home court advantage history"
"[team] ATS record [season]" — track-record of beating the spread
```


---

# LICENSE

MIT License

Copyright (c) 2024 Sports Betting Claude Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

DISCLAIMER: This software is for educational and informational purposes only.
Sports betting involves financial risk. Past performance of any betting system
does not guarantee future results. Always bet responsibly and within your means.
Check your local laws regarding sports betting before use. The authors of this
software are not responsible for any financial losses incurred through use of
this system.
