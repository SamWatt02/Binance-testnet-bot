"""
bot

Reusable core for the Binance Futures Testnet trading bot:

- client.py         Thin wrapper around python-binance, locked to the
                     USDT-M Futures Testnet endpoint.
- orders.py          Order construction + placement logic.
- validators.py      Input validation, independent of any UI layer.
- logging_config.py  Central logging setup (console + rotating file).

None of these modules import argparse/input() — the CLI layer (cli.py)
is the only place that talks to the terminal, which keeps this package
reusable from tests, scripts, or a future GUI.
"""
