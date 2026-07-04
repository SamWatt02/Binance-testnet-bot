#!/usr/bin/env python3
"""
cli.py

Command-line entry point for the Binance Futures Testnet (USDT-M) trading bot.

Two ways to use it:

  1. One-shot command (scriptable):
       python cli.py order --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.01
       python cli.py order --symbol BTCUSDT --side SELL --type LIMIT  --quantity 0.01 --price 60000

  2. Guided interactive menu (prompts + inline validation):
       python cli.py interactive
       python cli.py                 # no subcommand also drops into interactive mode

Requires BINANCE_API_KEY / BINANCE_API_SECRET to be set (env vars or a
.env file) -- see README.md for how to generate Futures Testnet keys.
"""

import argparse
import logging
import os
import sys

from bot.client import BinanceClientError, BinanceFuturesClient
from bot.logging_config import setup_logging
from bot.orders import OrderManager
from bot.validators import (
    VALID_SIDES,
    ValidationError,
    validate_price,
    validate_quantity,
    validate_symbol,
)

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional; env vars still work without it


# ---------------------------------------------------------------------------
# Minimal terminal color helper -- no hard dependency on colorama/rich.
# Degrades to plain text automatically when not attached to a real terminal
# or when NO_COLOR is set, so piping output/logs never gets garbled.
# ---------------------------------------------------------------------------
class Color:
    _enabled = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None

    RESET = "\033[0m" if _enabled else ""
    BOLD = "\033[1m" if _enabled else ""
    RED = "\033[31m" if _enabled else ""
    GREEN = "\033[32m" if _enabled else ""
    YELLOW = "\033[33m" if _enabled else ""
    CYAN = "\033[36m" if _enabled else ""
    MAGENTA = "\033[35m" if _enabled else ""

    @classmethod
    def wrap(cls, text, *codes):
        return f"{''.join(codes)}{text}{cls.RESET}"


def success(text):
    print(Color.wrap(text, Color.GREEN, Color.BOLD))


def error(text):
    print(Color.wrap(text, Color.RED, Color.BOLD))


def warn(text):
    print(Color.wrap(text, Color.YELLOW))


def info(text):
    print(Color.wrap(text, Color.CYAN))


def header(text):
    print(Color.wrap(f"\n{text}\n{'=' * len(text)}", Color.MAGENTA, Color.BOLD))


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def get_order_manager() -> OrderManager:
    api_key = os.environ.get("BINANCE_API_KEY")
    api_secret = os.environ.get("BINANCE_API_SECRET")
    client = BinanceFuturesClient(api_key, api_secret, testnet=True)
    return OrderManager(client)


def print_request_summary(params: dict):
    header("Order Request Summary")
    print(f"  Symbol      : {params.get('symbol')}")
    print(f"  Side        : {params.get('side')}")
    print(f"  Type        : {params.get('type')}")
    print(f"  Quantity    : {params.get('quantity')}")
    if params.get("price") is not None:
        print(f"  Price       : {params.get('price')}")
    if params.get("timeInForce"):
        print(f"  TimeInForce : {params.get('timeInForce')}")


def print_order_result(result):
    header("Order Response")
    if not result.success:
        error(f"  FAILED: {result.error}")
        return

    resp = result.response
    print(f"  Order ID     : {resp.get('orderId')}")
    print(f"  Status       : {resp.get('status')}")
    print(f"  Symbol       : {resp.get('symbol')}")
    print(f"  Side         : {resp.get('side')}")
    print(f"  Type         : {resp.get('type')}")
    print(f"  Executed Qty : {resp.get('executedQty')}")

    avg_price = resp.get("avgPrice")
    if avg_price not in (None, "0", "0.00", 0):
        print(f"  Avg Price    : {avg_price}")

    order_price = resp.get("price")
    if order_price not in (None, "0", "0.00", 0):
        print(f"  Order Price  : {order_price}")

    print()
    success("  SUCCESS: Order placed.")


# ---------------------------------------------------------------------------
# One-shot "order" command
# ---------------------------------------------------------------------------
def cmd_order(args):
    try:
        manager = get_order_manager()
    except BinanceClientError as exc:
        error(f"Could not connect to Binance Futures Testnet: {exc}")
        sys.exit(1)

    result = manager.place_order(
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.quantity,
        price=args.price,
        time_in_force=args.time_in_force,
    )

    print_request_summary(result.request)
    print_order_result(result)

    if not result.success:
        sys.exit(1)


# ---------------------------------------------------------------------------
# Interactive menu
# ---------------------------------------------------------------------------
def prompt_choice(prompt_text, choices):
    choices_display = "/".join(choices)
    while True:
        raw = input(f"{prompt_text} [{choices_display}]: ").strip().upper()
        if raw in choices:
            return raw
        warn(f"  Invalid choice '{raw}'. Please enter one of: {choices_display}")


def prompt_value(prompt_text, validator_fn, *extra_args):
    while True:
        raw = input(f"{prompt_text}: ").strip()
        try:
            return validator_fn(raw, *extra_args) if extra_args else validator_fn(raw)
        except ValidationError as exc:
            warn(f"  {exc}")


def cmd_interactive(_args=None):
    header("Binance Futures Testnet Trading Bot")
    info("  Mode: TESTNET -- no real funds are at risk.")

    try:
        manager = get_order_manager()
    except BinanceClientError as exc:
        error(f"Could not connect to Binance Futures Testnet: {exc}")
        sys.exit(1)

    while True:
        print()
        info("Main Menu")
        print("  1) Place MARKET order")
        print("  2) Place LIMIT order")
        print("  3) Check USDT futures balance")
        print("  4) Exit")
        choice = input("Select an option [1-4]: ").strip()

        if choice == "1":
            _interactive_order(manager, "MARKET")
        elif choice == "2":
            _interactive_order(manager, "LIMIT")
        elif choice == "3":
            _show_balance(manager)
        elif choice == "4":
            info("Goodbye.")
            break
        else:
            warn("  Please choose a number between 1 and 4.")


def _interactive_order(manager: OrderManager, order_type: str):
    header(f"New {order_type} Order")
    symbol = prompt_value("Symbol (e.g. BTCUSDT)", validate_symbol)
    side = prompt_choice("Side", list(VALID_SIDES))
    quantity = prompt_value("Quantity", validate_quantity)

    price = None
    if order_type == "LIMIT":
        price = prompt_value("Price", validate_price, "LIMIT")

    confirm_line = f"\nConfirm: {order_type} {side} {quantity} {symbol}"
    if price is not None:
        confirm_line += f" @ {price}"
    confirm = input(confirm_line + "  [y/N]: ").strip().lower()

    if confirm != "y":
        warn("  Order cancelled.")
        return

    result = manager.place_order(symbol, side, order_type, quantity, price)
    print_request_summary(result.request)
    print_order_result(result)


def _show_balance(manager: OrderManager):
    try:
        balance = manager.client.get_account_balance("USDT")
        if balance is None:
            warn("  Could not find a USDT balance on this account.")
        else:
            info(f"  USDT futures balance: {balance}")
    except BinanceClientError as exc:
        error(f"  Failed to fetch balance: {exc}")


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Binance Futures Testnet (USDT-M) trading bot CLI.",
    )
    subparsers = parser.add_subparsers(dest="command")

    order_parser = subparsers.add_parser("order", help="Place a single order and exit.")
    order_parser.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    order_parser.add_argument(
        "--side", required=True, choices=["BUY", "SELL", "buy", "sell"], help="Order side"
    )
    order_parser.add_argument(
        "--type",
        required=True,
        dest="type",
        choices=["MARKET", "LIMIT", "market", "limit"],
        help="Order type",
    )
    order_parser.add_argument("--quantity", required=True, help="Order quantity")
    order_parser.add_argument(
        "--price", required=False, default=None, help="Limit price (required for LIMIT orders)"
    )
    order_parser.add_argument(
        "--time-in-force",
        dest="time_in_force",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        help="Time in force for LIMIT orders (default: GTC)",
    )
    order_parser.set_defaults(func=cmd_order)

    interactive_parser = subparsers.add_parser("interactive", help="Guided interactive menu.")
    interactive_parser.set_defaults(func=cmd_interactive)

    return parser


def main():
    setup_logging()
    logger = logging.getLogger("trading_bot")

    parser = build_parser()
    args = parser.parse_args()

    if not getattr(args, "command", None):
        # No subcommand given -> friendliest default for a human at a terminal.
        cmd_interactive()
        return

    if args.command == "order":
        args.side = args.side.upper()
        args.type = args.type.upper()
        if args.type == "LIMIT" and not args.price:
            parser.error("--price is required when --type is LIMIT")

    try:
        args.func(args)
    except KeyboardInterrupt:
        print()
        warn("Interrupted by user. Exiting.")
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001 - top-level safety net for the CLI
        logger.exception("Unhandled error in CLI")
        error(f"Unexpected error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
