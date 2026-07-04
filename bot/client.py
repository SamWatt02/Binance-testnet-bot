"""
bot/client.py

Wraps python-binance's Client so the rest of the app never talks to the
Binance SDK directly. Locked to the USDT-M Futures Testnet by default.

Every method here:
- Logs the outgoing request and the raw response/error at DEBUG/INFO/ERROR.
- Catches every Binance/requests exception type and re-raises a single
  BinanceClientError, so callers only ever need to handle one exception type.
"""

import logging
from typing import Any, Dict, Optional

from binance.client import Client
from binance.exceptions import (
    BinanceAPIException,
    BinanceOrderException,
    BinanceRequestException,
)
from requests.exceptions import (
    ConnectionError as RequestsConnectionError,
    RequestException,
    Timeout,
)

logger = logging.getLogger("trading_bot")

# python-binance's `testnet=True` flag does route spot traffic to the spot
# testnet, but futures support has varied across versions -- setting
# FUTURES_URL explicitly makes the testnet routing unambiguous.
FUTURES_TESTNET_BASE_URL = "https://testnet.binancefuture.com/fapi"


class BinanceClientError(Exception):
    """
    Single exception type raised by everything in this module: API errors,
    order rejections, malformed requests, and network failures all surface
    as this, with the original exception preserved via `__cause__`.
    """


class BinanceFuturesClient:
    """Thin, logged wrapper around python-binance for USDT-M Futures."""

    def __init__(self, api_key: Optional[str], api_secret: Optional[str], testnet: bool = True):
        if not api_key or not api_secret:
            raise BinanceClientError(
                "API key/secret missing. Set BINANCE_API_KEY and BINANCE_API_SECRET "
                "(e.g. in a .env file or your shell environment)."
            )

        self.testnet = testnet

        try:
            self.client = Client(api_key, api_secret, testnet=testnet)
            if testnet:
                self.client.FUTURES_URL = FUTURES_TESTNET_BASE_URL
            logger.info(
                "Initialized Binance client (mode=%s)",
                "FUTURES TESTNET" if testnet else "FUTURES LIVE",
            )
        except Exception as exc:  # noqa: BLE001 - intentionally broad, see class docstring
            logger.exception("Failed to initialize Binance client")
            raise BinanceClientError(f"Could not initialize Binance client: {exc}") from exc

    def ping(self) -> bool:
        """Lightweight connectivity check against the futures API."""
        try:
            self.client.futures_ping()
            logger.debug("Ping to Binance Futures API succeeded")
            return True
        except (BinanceAPIException, BinanceRequestException) as exc:
            logger.exception("Binance API error during ping")
            raise BinanceClientError(f"API error during ping: {exc}") from exc
        except (RequestException, RequestsConnectionError, Timeout) as exc:
            logger.exception("Network error during ping")
            raise BinanceClientError(f"Network error: could not reach Binance ({exc})") from exc

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Returns exchange-info metadata for a symbol, or None if not found."""
        try:
            logger.debug("Fetching exchange info for symbol=%s", symbol)
            info = self.client.futures_exchange_info()
            for s in info.get("symbols", []):
                if s.get("symbol") == symbol.upper():
                    return s
            return None
        except (BinanceAPIException, BinanceRequestException) as exc:
            logger.exception("Binance API error while fetching symbol info for %s", symbol)
            raise BinanceClientError(f"API error fetching symbol info: {exc}") from exc
        except (RequestException, RequestsConnectionError, Timeout) as exc:
            logger.exception("Network error while fetching symbol info for %s", symbol)
            raise BinanceClientError(f"Network error fetching symbol info: {exc}") from exc

    def get_account_balance(self, asset: str = "USDT") -> Optional[float]:
        """Returns the futures wallet balance for `asset`, or None if not present."""
        try:
            logger.debug("Fetching futures account balance")
            balances = self.client.futures_account_balance()
            for b in balances:
                if b.get("asset") == asset:
                    return float(b.get("balance", 0))
            return None
        except (BinanceAPIException, BinanceRequestException) as exc:
            logger.exception("Binance API error while fetching account balance")
            raise BinanceClientError(f"API error fetching balance: {exc}") from exc
        except (RequestException, RequestsConnectionError, Timeout) as exc:
            logger.exception("Network error while fetching account balance")
            raise BinanceClientError(f"Network error fetching balance: {exc}") from exc

    def create_order(self, **params) -> Dict[str, Any]:
        """
        Logged pass-through to futures_create_order. `params` should already
        be validated/normalized by bot.orders.OrderManager before this is
        called -- this method's job is transport + logging + error mapping,
        not business validation.
        """
        logger.info("Sending order request: %s", params)
        try:
            response = self.client.futures_create_order(**params)
            logger.info("Order response received: %s", response)
            return response
        except BinanceOrderException as exc:
            logger.exception("Order rejected by Binance: %s", params)
            raise BinanceClientError(f"Order rejected: {exc}") from exc
        except BinanceAPIException as exc:
            logger.exception("Binance API error while placing order: %s", params)
            code = getattr(exc, "code", "?")
            message = getattr(exc, "message", str(exc))
            raise BinanceClientError(f"Binance API error ({code}): {message}") from exc
        except BinanceRequestException as exc:
            logger.exception("Malformed request while placing order: %s", params)
            raise BinanceClientError(f"Malformed request: {exc}") from exc
        except (RequestException, RequestsConnectionError, Timeout) as exc:
            logger.exception("Network error while placing order: %s", params)
            raise BinanceClientError(f"Network error placing order: {exc}") from exc
        except Exception as exc:  # noqa: BLE001 - final safety net, see class docstring
            logger.exception("Unexpected error while placing order: %s", params)
            raise BinanceClientError(f"Unexpected error: {exc}") from exc
