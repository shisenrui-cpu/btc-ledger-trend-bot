#!/bin/sh
# Start the BTC Ledger bot: reads candle lines on stdin, writes one decision
# line per candle on stdout, exits at end of input.
exec python3 -P -s "$(dirname "$0")/main.py"
