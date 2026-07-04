"""
bot/orders.py

Order construction and placement logic. Sits between the CLI layer and
the Binance client wrapper:

  CLI (cli.py) -> OrderManager (this file) -> BinanceFuturesClient (client.py)

OrderManager never raises for "expected" failures (bad input, API
rejection, network errors) -- it always returns an OrderResult, so the
CLI layer has one simple pattern to follow: check `.success`.
"""

import logging
from typing import Any, Dict, Optional

from .client import BinanceClientError, BinanceFuturesClient
from .validators import ValidationError, validate_order_input

logger = logging.getLogger("trading_bot")


class OrderResult:
    """Normalized outcome of a place_order() call."""

    def __init__(
        self,
        success: bool,
        request: Dict[str, Any],
        response: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ):
        self.success = success
        self.request = request
        self.response = response or {}
        self.error = error

    @property
    def order_id(self):
        return self.response.get("orderId")

    @property
    def status(self):
        return self.response.get("status")

    @property
    def executed_qty(self):
        return self.response.get("executedQty")

    @property
    def avg_price(self):
        # futures_create_order includes avgPrice once an order has fills.
        return self.response.get("avgPrice")


class OrderManager:
    """Validates order input and places orders through a BinanceFuturesClient."""

    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    def build_request(
        self,
        symbol,
        side,
        order_type,
        quantity,
        price=None,
        time_in_force="GTC",
    ) -> Dict[str, Any]:
        """
        Validates raw input and converts it into the parameter dict expected
        by python-binance's futures_create_order. Raises ValidationError
        (not BinanceClientError) on bad input -- this never touches the network.
        """
        clean = validate_order_input(symbol, side, order_type, quantity, price, time_in_force)

        params: Dict[str, Any] = {
            "symbol": clean["symbol"],
            "side": clean["side"],
            "type": clean["order_type"],
            "quantity": clean["quantity"],
        }

        if clean["order_type"] == "LIMIT":
            params["price"] = clean["price"]
            params["timeInForce"] = clean["time_in_force"]

        return params

    def place_order(
        self,
        symbol,
        side,
        order_type,
        quantity,
        price=None,
        time_in_force="GTC",
    ) -> OrderResult:
        """
        Full flow: validate -> log -> submit -> log -> return OrderResult.
        Never raises; all failure modes are captured in the returned result.
        """
        raw_request = {
            "symbol": symbol,
            "side": str(side).upper() if side else side,
            "type": str(order_type).upper() if order_type else order_type,
            "quantity": quantity,
            "price": price,
        }

        try:
            params = self.build_request(symbol, side, order_type, quantity, price, time_in_force)
        except ValidationError as exc:
            logger.warning("Order input validation failed: %s", exc)
            return OrderResult(success=False, request=raw_request, error=str(exc))

        logger.info(
            "Placing %s %s order for %s (qty=%s%s)",
            params["type"],
            params["side"],
            params["symbol"],
            params["quantity"],
            f", price={params.get('price')}, TIF={params.get('timeInForce')}"
            if params["type"] == "LIMIT"
            else "",
        )

        try:
            response = self.client.create_order(**params)
            return OrderResult(success=True, request=params, response=response)
        except BinanceClientError as exc:
            logger.error("Order placement failed: %s", exc)
            return OrderResult(success=False, request=params, error=str(exc))
