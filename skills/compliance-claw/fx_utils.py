#!/usr/bin/env python3
"""Currency conversion utilities for ComplianceClaw.

Fetches exchange rates from the Frankfurter API (free, no API key required,
based on ECB reference rates). Falls back to hardcoded annual average rates
when the API is unreachable or for unsupported currencies (e.g. TWD).

Architecture:
  - ScannerClaw outputs raw USDT-denominated data (no jurisdiction awareness)
  - ComplianceClaw calls convert_dataset() BEFORE aggregate_metrics()
  - All downstream calculations (ACB, FIFO, CGT, progressive tax) operate
    in the user's local reporting currency
"""

import json
import os
from decimal import Decimal
from pathlib import Path

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

FRANKFURTER_API = "https://api.frankfurter.dev/v1"

# Hardcoded fallback rates: USD → local currency (annual average approximations).
# Used when the API is unreachable or for currencies not supported by ECB/Frankfurter.
# Sources: BoJ, RBA, BoC, MAS, CBC published 2024 annual averages.
FX_FALLBACK_RATES: dict[int, dict[str, str]] = {
    2024: {
        "JPY": "151.0",
        "AUD": "1.53",
        "CAD": "1.37",
        "SGD": "1.34",
        "TWD": "31.5",
    },
    2025: {
        "JPY": "148.0",
        "AUD": "1.55",
        "CAD": "1.38",
        "SGD": "1.33",
        "TWD": "32.0",
    },
}

# In-memory cache: (year, currency) → Decimal rate
_rate_cache: dict[tuple[int, str], Decimal] = {}


def _to_decimal(value: object) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def fetch_fx_rate(year: int, currency: str) -> Decimal:
    """Fetch USD → local currency exchange rate for a given tax year.

    Priority:
      1. In-memory cache
      2. Frankfurter API (year-end rate: Dec 31 or nearest trading day)
      3. Hardcoded fallback rates
      4. Return Decimal("1") if currency is USD/USDT/USDC (no conversion)

    Args:
        year: Tax year (e.g. 2024).
        currency: ISO 4217 currency code (e.g. "JPY", "AUD").

    Returns:
        Exchange rate as Decimal (e.g. Decimal("151.0") for USD→JPY).
    """
    currency = currency.upper().strip()

    # No conversion needed for USD-pegged currencies
    if currency in ("USD", "USDT", "USDC", "BUSD", "FDUSD", ""):
        return Decimal("1")

    # Check cache
    cache_key = (year, currency)
    if cache_key in _rate_cache:
        return _rate_cache[cache_key]

    # Try Frankfurter API
    rate = _fetch_from_api(year, currency)
    if rate is not None:
        _rate_cache[cache_key] = rate
        return rate

    # Fallback to hardcoded rates
    rate = _get_fallback_rate(year, currency)
    _rate_cache[cache_key] = rate
    return rate


def _fetch_from_api(year: int, currency: str) -> Decimal | None:
    """Fetch year-end exchange rate from Frankfurter API.

    Uses the last trading day of December as the rate.
    Falls back to Dec 15 if Dec 31 is not available.
    """
    if requests is None:
        return None

    # Frankfurter uses ECB rates; TWD is not supported
    ecb_currencies = {
        "JPY", "AUD", "CAD", "SGD", "CHF", "GBP", "EUR",
        "HKD", "KRW", "MYR", "NZD", "CNY", "INR", "BRL",
        "MXN", "THB", "PHP", "IDR", "SEK", "NOK", "DKK",
        "PLN", "HUF", "CZK", "RON", "ISK", "TRY", "ZAR", "ILS",
    }
    if currency not in ecb_currencies:
        return None

    # Try year-end rate (Dec 31 or nearest trading day before)
    for date_str in [f"{year}-12-31", f"{year}-12-30", f"{year}-12-29",
                     f"{year}-12-15", f"{year}-07-01"]:
        try:
            url = f"{FRANKFURTER_API}/{date_str}"
            params = {"base": "USD", "symbols": currency}
            timeout = int(os.getenv("FX_API_TIMEOUT", "10"))
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                rates = data.get("rates", {})
                if currency in rates:
                    return _to_decimal(rates[currency])
        except Exception:
            continue

    return None


def _get_fallback_rate(year: int, currency: str) -> Decimal:
    """Get hardcoded fallback rate for a year/currency pair."""
    year_rates = FX_FALLBACK_RATES.get(year)
    if year_rates and currency in year_rates:
        return _to_decimal(year_rates[currency])

    # Try nearest available year
    available_years = sorted(FX_FALLBACK_RATES.keys())
    if available_years:
        nearest = min(available_years, key=lambda y: abs(y - year))
        nearest_rates = FX_FALLBACK_RATES[nearest]
        if currency in nearest_rates:
            return _to_decimal(nearest_rates[currency])

    # Absolute fallback: no conversion
    return Decimal("1")


def convert_dataset(data: dict, fx_rate: Decimal) -> dict:
    """Convert USDT-denominated dataset amounts to local currency.

    Applies fx_rate multiplication to:
      - spot_trades[].quoteQty (always in quote currency = USDT)
      - spot_trades[].commission ONLY when commissionAsset is a stablecoin
      - dividends[].amount (always in USDT in Binance API output)

    Does NOT convert:
      - spot_trades[].qty (base asset quantity, e.g. BTC units)
      - spot_trades[].commission when commissionAsset is base (e.g. BTC)

    Args:
        data: Scanner output dataset dict.
        fx_rate: USD → local currency rate.

    Returns:
        New dict with converted amounts (original is not mutated).
    """
    if fx_rate == Decimal("1"):
        return data  # No conversion needed

    stablecoin_assets = {"USDT", "USDC", "BUSD", "FDUSD", "TUSD", "DAI", "USD"}

    converted = dict(data)

    # Convert spot trades
    trades = []
    for trade in data.get("spot_trades", []):
        t = dict(trade)
        t["quoteQty"] = str(_to_decimal(trade.get("quoteQty")) * fx_rate)
        # Only convert commission if it's denominated in a stablecoin
        commission_asset = str(trade.get("commissionAsset", "")).upper().strip()
        if commission_asset in stablecoin_assets:
            t["commission"] = str(_to_decimal(trade.get("commission")) * fx_rate)
        trades.append(t)
    converted["spot_trades"] = trades

    # Convert dividends
    divs = []
    for d in data.get("dividends", []):
        dd = dict(d)
        asset = str(d.get("asset", "")).upper().strip()
        if asset in stablecoin_assets:
            dd["amount"] = str(_to_decimal(d.get("amount")) * fx_rate)
        divs.append(dd)
    converted["dividends"] = divs

    return converted
