# Binance Futures Testnet Trading Bot

A small, cleanly structured Python CLI bot for placing **Market** and **Limit**
orders on the **Binance USDT-M Futures Testnet**, built with
[`python-binance`](https://python-binance.readthedocs.io/).

> ⚠️ This project talks to the Binance **Testnet** only (fake funds).
> It does not place real trades. Re-pointing it at live Binance is possible
> but is left as a deliberate, separate step — see [Going live](#going-live-not-recommended-as-is).

---

## Features

- Place **MARKET** and **LIMIT** orders, **BUY** or **SELL**, on USDT-M Futures Testnet
- Two interfaces:
  - A scriptable one-shot `order` command (great for automation/testing)
  - A guided **interactive menu** with inline validation and confirmation prompts
- Clean separation of concerns:
  - `bot/client.py` — Binance API transport layer (all SDK calls live here)
  - `bot/orders.py` — order construction/placement business logic
  - `bot/validators.py` — pure input validation, no UI or network code
  - `bot/logging_config.py` — logging setup
  - `cli.py` — the only file that talks to argparse/the terminal
- Every request, response, and error is logged to a rotating log file
- Every user-facing error path (bad input, rejected order, network failure)
  is caught and reported clearly instead of crashing with a stack trace

---

## Project structure

```
trading_bot/
  bot/
    __init__.py
    client.py         # Binance client wrapper (Futures Testnet transport)
    orders.py         # Order construction + placement logic
    validators.py      # Input validation
    logging_config.py  # Logging setup (console + rotating file)
  cli.py               # CLI entry point (argparse + interactive menu)
  README.md
  requirements.txt
  logs/                # Created automatically at runtime
    trading_bot.log
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Get Binance Futures Testnet API keys

1. Go to https://testnet.binancefuture.com/
2. Log in with a GitHub account (the testnet uses GitHub OAuth, not a
   regular Binance account).
3. Once logged in, generate an **API Key** and **Secret** from the testnet
   dashboard (usually under "API Key" in the top menu).
4. Fund your testnet futures wallet — the testnet UI has a faucet button
   to credit you with test USDT.

### 3. Configure credentials

Create a `.env` file in the project root (next to `cli.py`):

```
BINANCE_API_KEY=your_testnet_api_key
BINANCE_API_SECRET=your_testnet_api_secret
```

`cli.py` loads this automatically via `python-dotenv`. Alternatively, export
the same two variables directly in your shell:

```bash
export BINANCE_API_KEY=your_testnet_api_key
export BINANCE_API_SECRET=your_testnet_api_secret
```

The bot **will not start** without both values set — it fails fast with a
clear error instead of making a request with empty credentials.

---

## Usage

### One-shot command

```bash
# Market buy
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Limit sell
python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000

# Limit order with a custom time-in-force (default is GTC)
python cli.py order --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.1 --price 3000 --time-in-force IOC
```

Arguments:

| Flag               | Required        | Notes                                   |
|--------------------|-----------------|------------------------------------------|
| `--symbol`         | yes             | e.g. `BTCUSDT`                            |
| `--side`           | yes             | `BUY` or `SELL` (case-insensitive)        |
| `--type`           | yes             | `MARKET` or `LIMIT` (case-insensitive)    |
| `--quantity`       | yes             | Order quantity, must be > 0               |
| `--price`          | only for LIMIT  | Rejected up front if missing for LIMIT    |
| `--time-in-force`  | no              | `GTC` / `IOC` / `FOK`, default `GTC`      |

Exit code is `0` on a successful order and `1` on failure, so it's safe to
use in scripts (`&& echo ok || echo failed`).

### Interactive menu

```bash
python cli.py interactive
# or simply:
python cli.py
```

You'll get a menu:

```
Main Menu
  1) Place MARKET order
  2) Place LIMIT order
  3) Check USDT futures balance
  4) Exit
```

Each order flow prompts for symbol, side, quantity (and price for LIMIT),
validating each field as you type and asking for a final `y/N` confirmation
before anything is sent to Binance.

### Sample output

```
Order Request Summary
======================
  Symbol      : BTCUSDT
  Side        : BUY
  Type        : MARKET
  Quantity    : 0.01

Order Response
==============
  Order ID     : 123456789
  Status       : FILLED
  Symbol       : BTCUSDT
  Side         : BUY
  Type         : MARKET
  Executed Qty : 0.01
  Avg Price    : 60123.40

  SUCCESS: Order placed.
```

---

## Logging

Every run creates/appends to `logs/trading_bot.log` (rotated at 2 MB, 5
backups kept). Log entries include:

- Client initialization
- The exact parameters sent for every order request
- The raw response from Binance
- Full tracebacks for any API, order, or network error

The console only prints warnings/errors by default, so normal interactive
use stays clean — the log file is the audit trail.

## Error handling

The app distinguishes three failure categories and reports each clearly
instead of crashing:

1. **Invalid input** — caught in `bot/validators.py` before any network
   call is made (bad symbol format, invalid side/type, non-positive
   quantity, missing price for LIMIT orders, etc.)
2. **Binance API errors** — order rejections (e.g. insufficient testnet
   balance, invalid quantity precision for the symbol) and general API
   errors are caught in `bot/client.py` and surfaced with Binance's own
   error code/message.
3. **Network failures** — connection errors/timeouts are caught
   separately so they're clearly distinguishable from an API rejection.

All three are reported the same way to the user (a short `FAILED: ...`
message) while the full detail goes to the log file.

---

## Going live (not recommended as-is)

This project is deliberately hard-wired to the Futures **Testnet**
(`BinanceFuturesClient(..., testnet=True)` in `bot/client.py`). To point it
at live Binance Futures you would need to change `testnet=False` and use
real API keys — but do so with real caution: add position-size limits,
consider order confirmation double-checks, and test thoroughly on testnet
first. This README intentionally does not walk through that step.
