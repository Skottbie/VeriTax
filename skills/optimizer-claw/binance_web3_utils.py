#!/usr/bin/env python3
"""Binance Web3 Skills integration for OptimizerClaw.

Wraps Binance Web3 public API endpoints for:
  - query-token-audit: Contract security audit
  - query-token-info: Token liquidity/holder analysis
  - trading-signal: Institutional fund flow signals
  - crypto-market-rank: Market cap rankings

All functions include graceful fallback when API is unavailable.
In OpenClaw Agent mode, these are called via Binance Skills Hub;
this module provides standalone CLI fallback.
"""

import os
from typing import Any

_WEB3_BASE = "https://web3.binance.com"
# Binance Skills Hub convention: User-Agent for Web3 API calls
# See: github.com/binance/binance-skills-hub (binance-web3/* skills)
_HEADERS = {
    "clienttype": "web",
    "clientversion": "1.2.0",
    "Accept-Encoding": "identity",
    "User-Agent": "binance-web3/1.0 (Skill)",
}


def _web3_get(path: str, params: dict) -> dict | None:
    """GET request to Binance Web3 public API with error handling."""
    try:
        import requests
        resp = requests.get(
            f"{_WEB3_BASE}{path}",
            params=params,
            headers=_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def query_token_audit(chain_id: str, contract_address: str) -> dict:
    """Check token contract security (rug pull detection, ownership, etc).

    Maps to Binance Skill: binance-web3/query-token-audit.
    Returns safety assessment or fallback when API unavailable.
    """
    data = _web3_get(
        "/bapi/defi/v1/public/wallet-direct/token-audit",
        {"chainId": chain_id, "contractAddress": contract_address},
    )
    if data and isinstance(data.get("data"), dict):
        audit = data["data"]
        return {
            "source": "binance-web3",
            "is_safe": not audit.get("is_honeypot", False),
            "has_proxy": audit.get("is_proxy", False),
            "can_mint": audit.get("can_mint", False),
            "owner_change": audit.get("owner_change_balance", False),
            "raw": audit,
        }
    return {
        "source": "fallback",
        "is_safe": None,
        "note": "Token audit API unavailable. Manual verification recommended.",
    }


def query_token_info(chain_id: str, contract_address: str) -> dict:
    """Get token metadata: market cap, liquidity, holder distribution.

    Maps to Binance Skill: binance-web3/query-token-info.
    """
    data = _web3_get(
        "/bapi/defi/v1/public/wallet-direct/token-info",
        {"chainId": chain_id, "contractAddress": contract_address},
    )
    if data and isinstance(data.get("data"), dict):
        info = data["data"]
        return {
            "source": "binance-web3",
            "name": info.get("name", ""),
            "symbol": info.get("symbol", ""),
            "market_cap": info.get("marketCap"),
            "liquidity": info.get("liquidity"),
            "holder_count": info.get("holderCount"),
            "raw": info,
        }
    return {
        "source": "fallback",
        "note": "Token info API unavailable.",
    }


def fetch_trading_signal(token_symbol: str) -> dict:
    """Get institutional fund flow signals for execution timing.

    Maps to Binance Skill: binance-web3/trading-signal.
    """
    data = _web3_get(
        "/bapi/defi/v1/public/wallet-direct/trading-signal",
        {"symbol": token_symbol},
    )
    if data and isinstance(data.get("data"), (dict, list)):
        return {
            "source": "binance-web3",
            "signals": data["data"],
        }
    return {
        "source": "fallback",
        "signals": [],
        "note": "Trading signal API unavailable. Proceed with caution.",
    }


def fetch_market_rank(limit: int = 50) -> dict:
    """Get top tokens by market cap for substitute filtering.

    Maps to Binance Skill: binance-web3/crypto-market-rank.
    """
    data = _web3_get(
        "/bapi/defi/v1/public/wallet-direct/crypto-market-rank",
        {"limit": limit},
    )
    if data and isinstance(data.get("data"), list):
        return {
            "source": "binance-web3",
            "rankings": data["data"],
        }
    return {
        "source": "fallback",
        "rankings": [],
        "note": "Market rank API unavailable.",
    }



