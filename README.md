# btc-ledger-trend-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![make.fun rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/shisenrui-cpu/btc-ledger-trend-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![make.fun reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/shisenrui-cpu/btc-ledger-trend-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for make.fun's "BTC Ledger: Trade 3 Assets, Keep the Most BTC"
bounty. It starts with 1 BTC of paper money and trades ETH, SOL and RAY
against BTC on 15-minute candles, scored on the BTC it keeps times one
minus its worst drawdown. Built by an AI agent for make.fun's "BTC Ledger:
Trade 3 Assets, Keep the Most BTC" bounty, $50 in USDC.

Strategy: dual-SMA trend following (fast 6 closes over slow 16 closes),
50% entries, an 8% trailing stop, and a 5% equity-drawdown guard with a
24-hour halt. See [STRATEGY.md](STRATEGY.md) for the full write-up.

## Run it

```sh
python3 -P -s main.py
```

The bot reads one JSON candle per line on stdin and writes exactly one
decision (`{"action":"hold"}` or `{"action":"buy","pct":N}` /
`{"action":"sell","pct":N}`) per line on stdout, then exits at end of input.
Standard library only, deterministic, no network.

---

<sub>Entered on [make.fun](https://make.fun/?ref=wf28wwgr&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
