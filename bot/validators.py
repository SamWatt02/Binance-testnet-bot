"""
bot/validators.py

Pure input validation for order parameters, with no knowledge of
argparse, input(), or the Binance API. Keeping this separate means:

- The CLI layer can validate as the user types (fast feedback).
- The order layer can re-validate before hitting the network (defense
  in depth, and safety if OrderManager is ever called directly).
- Validation logic has a single place to test.
"""

import re
from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = ("BUY", "SELL")
VALID_ORDER_TYPES = ("MARKET", "LIMIT")
VALID_TIME_IN_FORCE = ("GTC", "IOC", "FOK")

# Loose but useful: Binance symbols are uppercase alphanumerics, typically
# BASE+QUOTE (e.g. BTCUSDT), 5-20 chars covers virtually all futures pairs.
SYMBOL_PATTERN = re.compile(r"^[A-Z0-9]{5,20}$")


class ValidationError(Exception):
    """Raised when user-supplied order input fails validation."""


def validate_symbol(symbol: str) -> str:
    if symbol is None or not str(symbol).strip():
        raise ValidationError("Symbol is required (e.g. BTCUSDT).")
    clean = str(symbol).strip().upper()
    if not SYMBOL_PATTERN.match(clean):
        raise ValidationError(
            f"Invalid symbol format: '{symbol}'. Expected something like 'BTCUSDT'."
        )
    return clean


def validate_side(side: str) -> str:
    if side is None or not str(side).strip():
        raise ValidationError("Side is required (BUY or SELL).")
    clean = str(side).strip().upper()
    if clean not in VALID_SIDES:
        raise ValidationError(f"Invalid side: '{side}'. Must be one of {VALID_SIDES}.")
    return clean


def validate_order_type(order_type: str) -> str:
    if order_type is None or not str(order_type).strip():
        raise ValidationError("Order type is required (MARKET or LIMIT).")
    clean = str(order_type).strip().upper()
    if clean not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type: '{order_type}'. Must be one of {VALID_ORDER_TYPES}."
        )
    return clean


def validate_time_in_force(tif: str) -> str:
    if tif is None or not str(tif).strip():
        return "GTC"
    clean = str(tif).strip().upper()
    if clean not in VALID_TIME_IN_FORCE:
        raise ValidationError(
            f"Invalid time-in-force: '{tif}'. Must be one of {VALID_TIME_IN_FORCE}."
        )
    return clean


def _to_positive_decimal(value, field_name: str) -> Decimal:
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError, AttributeError):
        raise ValidationError(f"Invalid {field_name}: '{value}' is not a valid number.")
    if dec <= 0:
        raise ValidationError(f"Invalid {field_name}: must be greater than 0 (got {value}).")
    return dec


def validate_quantity(quantity) -> float:
    dec = _to_positive_decimal(quantity, "quantity")
    return float(dec)


def validate_price(price, order_type: str) -> Optional[float]:
    """
    Price is required for LIMIT orders and must be omitted/ignored for
    MARKET orders (Binance's market orders don't take a price).
    """
    order_type = (order_type or "").strip().upper()
    if order_type == "MARKET":
        return None
    if price is None or str(price).strip() == "":
        raise ValidationError("Price is required for LIMIT orders.")
    dec = _to_positive_decimal(price, "price")
    return float(dec)


def validate_order_input(symbol, side, order_type, quantity, price=None, time_in_force="GTC") -> dict:
    """
    Runs every check and returns a normalized dict of clean values.
    Raises ValidationError on the first problem encountered.
    """
    clean_type = validate_order_type(order_type)
    return {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": clean_type,
        "quantity": validate_quantity(quantity),
        "price": validate_price(price, clean_type),
        "time_in_force": validate_time_in_force(time_in_force),
    }
