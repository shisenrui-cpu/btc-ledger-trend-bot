# BTC Ledger bot — dual-SMA trend following with a wide trailing stop and a
# hard equity-drawdown guard. Standard library only, deterministic, integer
# arithmetic throughout (no floats, no randomness, no wall clock).
#
# Strategy (see STRATEGY.md for the full write-up):
#   - Per asset, follow the trend: enter when the close is above its fast
#     SMA (6 closes, 1.5h) and the fast SMA is above the slow SMA (16
#     closes, 4h). Each entry buys 50% of total holdings.
#   - Exit by trailing stop only: sell everything when the close falls 8%
#     below the highest close since entry. (SMA exits were tested and
#     whipsaw badly in sideways markets.)
#   - Drawdown guard: if equity falls 5% below its peak while invested,
#     sell everything and stop entering for 96 steps (24h). After a guard
#     trip, a re-entry additionally needs +1.5% over the last 24 closes, so
#     the bot does not buy straight back into a falling market.
#   - No new entries in the last 6 steps of the window.
#   - The bot keeps its own exact ledger (BTC balance, quantities, pending
#     orders) so its beliefs never diverge from the replay: a pending order
#     fills at the next step's open when the asset's next line arrives
#     exactly one step later; otherwise it was rejected and nothing changed.
#
# The protocol (agent-fun/btc-ledger/v1), one JSON object per line each way:
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#        Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit.
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
#        (N a whole number from 20 to 100). Any other answer counts as a hold.
#   Read lines until end of input, then exit. A line that cannot be read is
#   answered with a hold, so the bot stays in lockstep whatever comes.
#
# Run as: python3 -P -s main.py

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
BPS = 10_000

FAST_N = 6          # fast SMA length, in closes (1.5h)
SLOW_N = 16         # slow SMA length, in closes (4h)
TRAIL_BP = 800      # exit when close falls 8% below the peak close since entry
BUY_PCT = 50        # each entry buys 50% of total holdings
GUARD_BP = 500      # exit all + halt when equity falls 5% below its peak
HALT_STEPS = 96     # halt new entries for 96 steps (24h) after a guard trip
REENTRY_BP = 150    # after a trip, re-entry needs +1.5% over the last 24 closes
CUTOFF_STEP = 282   # no new entries from this step on (288 steps total)

UNIVERSE = ("ETH", "SOL", "RAY")
HOLD_LINE = '{"action":"hold"}\n'


def after_fee(x):
    return x * (BPS - 30) // BPS


def value(qty, price):
    return qty * price // PBTC


class TrendBot:
    def __init__(self):
        self.balance = PBTC
        self.qty = {a: 0 for a in UNIVERSE}
        self.latest = {}
        # asset -> (side, amount, t): amount is spend for a buy, qty for a sell
        self.pending = {}
        self.closes = {a: [] for a in UNIVERSE}
        self.peak_close = {}
        self.peak_equity = PBTC
        self.halted_until = -1
        self.tripped = False

    def _settle(self, asset, t, open_):
        """Settle the order decided on this asset's previous line, if it
        filled: it filled at this candle's open exactly when this line is
        the very next step; otherwise it was rejected and nothing changed."""
        p = self.pending.pop(asset, None)
        if p is None:
            return
        side, amount, pt = p
        if t != pt + STEP_MS:
            return
        if side == "buy":
            q = after_fee(amount) * PBTC // open_
            if q > 0:
                self.balance -= amount
                self.qty[asset] += q
                self.peak_close[asset] = self.latest[asset]
        else:
            self.balance += after_fee(value(amount, open_))
            self.qty[asset] -= amount
            self.peak_close.pop(asset, None)

    def _equity(self):
        e = self.balance
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def _trend_up(self, asset):
        hist = self.closes[asset]
        if len(hist) < SLOW_N:
            return False
        fast = sum(hist[-FAST_N:])
        slow = sum(hist[-SLOW_N:])
        return hist[-1] * FAST_N > fast and fast * SLOW_N > slow * FAST_N

    def decide(self, step, asset, t, open_, close):
        self._settle(asset, t, open_)
        self.latest[asset] = close
        hist = self.closes[asset]
        hist.append(close)
        held = self.qty[asset] > 0
        if held and close > self.peak_close.get(asset, 0):
            self.peak_close[asset] = close

        e = self._equity()
        if e > self.peak_equity:
            self.peak_equity = e
        # Flat: the guard's reference resets here, so a later episode is
        # judged on its own drawdown, not a stale old peak.
        if not any(self.qty.values()) and not self.pending:
            self.peak_equity = e

        # Drawdown guard, only while invested: exit everything, halt entries.
        if (held or any(self.qty.values())) and \
                e * BPS < self.peak_equity * (BPS - GUARD_BP):
            self.halted_until = step + HALT_STEPS
            self.tripped = True
            if held:
                self.pending[asset] = ("sell", self.qty[asset], t)
                return '{"action":"sell","pct":100}\n'
            return HOLD_LINE
        if step < self.halted_until and not held:
            return HOLD_LINE

        if held:
            if self.peak_close.get(asset) and \
                    close * BPS < self.peak_close[asset] * (BPS - TRAIL_BP):
                self.pending[asset] = ("sell", self.qty[asset], t)
                return '{"action":"sell","pct":100}\n'
            return HOLD_LINE

        if step >= CUTOFF_STEP or step < self.halted_until:
            return HOLD_LINE
        if not self._trend_up(asset):
            return HOLD_LINE
        if self.tripped:
            base = hist[-25] if len(hist) > 24 else hist[0]
            if close * BPS < base * (BPS + REENTRY_BP):
                return HOLD_LINE
        want = e * BUY_PCT // 100
        waiting = sum(v[1] for v in self.pending.values() if v[0] == "buy")
        if want <= 0 or want > self.balance - waiting:
            return HOLD_LINE
        self.pending[asset] = ("buy", want, t)
        return '{"action":"buy","pct":%d}\n' % BUY_PCT


def parse(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return None
    if len(open_) > 20 or len(close) > 20:
        return None
    o, c = int(open_), int(close)
    if o <= 0 or c <= 0:
        # A zero price would divide by zero when a fill is priced; the
        # harness never sends one (its candles must be above 0), but a
        # malformed line must never crash the bot out of lockstep.
        return None
    return asset, t, o, c


def main():
    bot = TrendBot()
    step = -1
    last_t = None
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        parsed = parse(line)
        if parsed is None:
            out.write(HOLD_LINE)
            out.flush()
            continue
        asset, t, open_, close = parsed
        if last_t is None:
            step = 0
        elif t > last_t:
            step += (t - last_t) // STEP_MS
        last_t = t
        # Lines arrive in universe order per step; the step counter advances
        # on a new close time.
        out.write(bot.decide(step, asset, t, open_, close))
        out.flush()


main()
