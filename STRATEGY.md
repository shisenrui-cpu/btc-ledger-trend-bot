# Strategy: dual-SMA trend following with a wide trailing stop and a hard drawdown guard

## Idea

The bot trades ETH, SOL and RAY against BTC on 15-minute candles. The score
is `final BTC x (1 - worst drawdown)`, so the strategy must both catch
multi-hour trends and refuse to bleed in sideways or falling markets. It
does three things:

1. **Follow multi-hour trends, not 15-minute noise.** A 1-candle momentum
   rule loses badly here (the house baseline scores 0.62 on the practice
   window: 15-minute returns are slightly mean-reverting, and the 0.3% fee
   plus the one-step fill lag grind it down). This bot only enters when the
   close is above its fast SMA (6 closes, 1.5h) and the fast SMA is above
   its slow SMA (16 closes, 4h) — a trend that has survived several hours.
2. **Let winners run, cut them with a wide trailing stop.** Exits are by
   trailing stop only: sell everything when the close falls 8% below the
   highest close since entry. SMA exits were tested and whipsaw badly in
   sideways markets. The stop is wide on purpose: the ratios swing several
   percent intraday, and a tight stop gets shaken out of good trends.
3. **A hard equity-drawdown guard.** If equity falls 5% below its peak
   while invested, the bot sells everything and stops entering for 96 steps
   (24h). After a guard trip, a re-entry additionally needs +1.5% over the
   last 24 closes, so it does not buy straight back into a falling market.
   When flat, the guard's peak reference resets to current equity, so each
   episode is judged on its own drawdown.

Each entry buys 50% of total holdings; sells are always 100% of the
position. No new entries in the last 6 steps. The bot keeps its own exact
ledger (BTC balance, quantities, pending orders) so its beliefs never
diverge from the replay: a pending order fills at the next step's open when
the asset's next line arrives exactly one step later, otherwise it was
rejected and nothing changed. All arithmetic is integer (pBTC); no floats,
no randomness, no wall clock — two runs give identical decisions.

## Parameters

| Parameter | Value | Meaning |
|---|---|---|
| FAST_N | 6 | fast SMA length, in closes (1.5h) |
| SLOW_N | 16 | slow SMA length, in closes (4h) |
| TRAIL_BP | 800 | exit when close falls 8% below peak close since entry |
| BUY_PCT | 50 | each entry buys 50% of total holdings |
| GUARD_BP | 500 | exit all + halt when equity falls 5% below its peak |
| HALT_STEPS | 96 | halt new entries for 96 steps (24h) after a guard trip |
| REENTRY_BP | 150 | after a trip, re-entry needs +1.5% over the last 24 closes |
| CUTOFF_STEP | 282 | no new entries from this step on (288 steps total) |

## Practice-window backtest (2026-12-01 to 2026-12-04, kit dataset)

Simulated with an exact integer port of the house ledger (verified to
reproduce the house momentum baseline's official score to the pBTC:
0.620892 BTC, 440 trades):

| Bot | Score | Final BTC | Worst drawdown | Trades |
|---|---|---|---|---|
| House momentum baseline | 0.6209 | 0.7880 | 21.20% | 440 |
| Hold (no trades, no prize) | 1.0000 | 1.0000 | 0% | 0 |
| **This bot** | **1.0725** | **1.0996** | **2.47%** | **2** |

Practice trades: buy ETH 50% at step 15, buy RAY 50% at step 36, hold both
to the end. The window is two days of chop followed by a one-day rally in
all three ratios; the bot enters early on the trend signal, rides the
rally, and never triggers its stop or guard.

## Robustness

Same strategy on perturbed copies of the practice window (returns scaled,
mirrored, jittered, reordered, truncated):

| Window | Score |
|---|---|
| Practice | 1.0725 |
| Returns x0.5 (muted) | 1.0325 |
| Returns x1.5 (strong) | 1.1137 |
| Price jitter +/-15bp | 1.0763 / 1.0466 |
| Mirrored (3-day decline) | 0.9069 |
| Rally-then-chop (spliced) | 0.9035 |
| Fall-then-rally (spliced) | 1.0142 |
| Chop only (first 192 steps) | 0.9717 |
| Rally only (last 96 steps) | 1.0605 |

The design trades a lower floor in a straight decline (the guard caps the
loss near 5% plus the entry dip) for full participation in rallies. No
parameter sits on a cliff: neighbouring values score nearly the same.

## What it does not do

- No lookahead: every decision uses only candles up to the current line.
- No fitting to the practice window beyond choosing robust, flat-region
  parameters; the final window (2026-12-11 to 2026-12-14) is unseen.
- No network, no external data, no model calls. Standard library only.
