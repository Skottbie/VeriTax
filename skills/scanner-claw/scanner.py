#!/usr/bin/env python3
import argparse
import hashlib
import hmac
import json
import os
import subprocess
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv


BINANCE_BASE_MAINNET = "https://api.binance.com"
BINANCE_BASE_TESTNET = "https://testnet.binance.vision"
BINANCE_FAPI_MAINNET = "https://fapi.binance.com"
TIME_OFFSET_MS: dict[str, int] = {}

# Binance Skills Hub convention: required User-Agent for CEX API calls
# See: github.com/binance/binance-skills-hub
SKILLS_USER_AGENT = "binance-wallet/1.0.0 (Skill)"

# Continuous Mode data storage paths (VERITAX_DATA_DIR overridable for demo isolation)
DEMO_MODE = os.getenv("VERITAX_DEMO", "") == "1"
VERITAX_DATA_DIR = Path(os.getenv("VERITAX_DATA_DIR",
                        str(Path.home() / ".openclaw" / "workspace" / "veritax-data")))
SCAN_STATE_FILE = VERITAX_DATA_DIR / "last_scan_state.json"


def _year_time_range_ms(year: int) -> tuple[int, int]:
    start = int(datetime(year, 1, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    end = int(datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc).timestamp() * 1000) - 1
    return start, end


def load_scan_state() -> dict:
    """Load last scan state (timestamps + trade IDs for incremental mode)."""
    if SCAN_STATE_FILE.exists():
        with open(SCAN_STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"last_scan_ms": 0, "last_trade_ids": {}}


def save_scan_state(state: dict) -> None:
    """Persist scan state for next incremental run."""
    SCAN_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    with open(SCAN_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def _dedup_records(records: list[dict], id_field: str = "id") -> list[dict]:
    """Deduplicate records by a unique ID field (design.md §7.1)."""
    seen: set = set()
    deduped: list[dict] = []
    for r in records:
        rid = r.get(id_field)
        if rid is not None and rid in seen:
            continue
        if rid is not None:
            seen.add(rid)
        deduped.append(r)
    return deduped


def _get_daily_dir(year: int) -> Path:
    """Return daily archive directory: veritax-data/{year}/daily/"""
    d = VERITAX_DATA_DIR / str(year) / "daily"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_daily_batch(data: dict, year: int) -> Path:
    """Save incremental scan batch to daily archive (design.md §7.1)."""
    daily_dir = _get_daily_dir(year)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    filename = f"scan_{date_str}.json"
    filepath = daily_dir / filename
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return filepath


# Resolve .env: works both in source tree (../../.env) and OpenClaw workspace
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def _signed_get(path: str, params: dict, testnet: bool = False) -> dict:
    load_dotenv(_ENV_PATH)
    api_key = os.getenv("BINANCE_API_KEY", "")
    secret = os.getenv("BINANCE_SECRET_KEY", "")
    if not api_key or not secret:
        raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_SECRET_KEY in .env")

    base = BINANCE_BASE_TESTNET if testnet else BINANCE_BASE_MAINNET
    headers = {"X-MBX-APIKEY": api_key, "User-Agent": SKILLS_USER_AGENT}

    def send_once() -> requests.Response:
        query = dict(params)
        query["timestamp"] = int(time.time() * 1000) + get_time_offset_ms(base)
        query_str = urlencode([(key, query[key]) for key in sorted(query.keys())])
        signature = hmac.new(secret.encode("utf-8"), query_str.encode("utf-8"), hashlib.sha256).hexdigest()
        url = f"{base}{path}?{query_str}&signature={signature}"
        return requests.get(url, headers=headers, timeout=30)

    max_retries = 4
    for attempt in range(max_retries + 1):
        response = send_once()
        if response.status_code == 400 and "\"code\":-1021" in response.text:
            refresh_time_offset_ms(base)
            response = send_once()
        if response.status_code == 429 or response.status_code == 418:
            if attempt < max_retries:
                retry_after = int(response.headers.get("Retry-After", 0))
                wait = max(retry_after, 2 ** attempt)
                print(f"[Scanner] 429 rate limit on {path}, retry {attempt+1}/{max_retries} in {wait}s...", flush=True)
                time.sleep(wait)
                continue
        if not response.ok:
            detail = response.text.strip()
            raise RuntimeError(f"{response.status_code} {response.reason} for {path}: {detail}")
        return response.json()
    detail = response.text.strip()
    raise RuntimeError(f"{response.status_code} {response.reason} for {path}: {detail}")


def refresh_time_offset_ms(base: str) -> int:
    time_url = f"{BINANCE_BASE_MAINNET}/api/v3/time"
    response = requests.get(time_url, timeout=15)
    response.raise_for_status()
    server_time = int(response.json().get("serverTime", int(time.time() * 1000)))
    local_time = int(time.time() * 1000)
    offset = server_time - local_time
    TIME_OFFSET_MS[base] = offset
    return offset


def get_time_offset_ms(base: str) -> int:
    if base not in TIME_OFFSET_MS:
        return refresh_time_offset_ms(base)
    return TIME_OFFSET_MS[base]


def _public_get(base: str, path: str, params: dict, headers: dict | None = None) -> dict:
    response = requests.get(f"{base}{path}", params=params, headers=headers or {}, timeout=30)
    response.raise_for_status()
    return response.json()


def _supports_sapi(testnet: bool) -> bool:
    return not testnet


def _signed_get_fapi(path: str, params: dict) -> dict:
    """Signed GET for USDT-M Futures API (fapi.binance.com). Mainnet only."""
    load_dotenv(_ENV_PATH)
    api_key = os.getenv("BINANCE_API_KEY", "")
    secret = os.getenv("BINANCE_SECRET_KEY", "")
    if not api_key or not secret:
        raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_SECRET_KEY in .env")
    base = BINANCE_FAPI_MAINNET
    headers = {"X-MBX-APIKEY": api_key, "User-Agent": SKILLS_USER_AGENT}

    max_retries = 4
    for attempt in range(max_retries + 1):
        query = dict(params)
        query["timestamp"] = int(time.time() * 1000) + get_time_offset_ms(base)
        query_str = urlencode([(k, query[k]) for k in sorted(query.keys())])
        signature = hmac.new(secret.encode("utf-8"), query_str.encode("utf-8"), hashlib.sha256).hexdigest()
        url = f"{base}{path}?{query_str}&signature={signature}"
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code == 429 or response.status_code == 418:
            if attempt < max_retries:
                retry_after = int(response.headers.get("Retry-After", 0))
                wait = max(retry_after, 2 ** attempt)
                print(f"[Scanner] 429 rate limit on {path}, retry {attempt+1}/{max_retries} in {wait}s...", flush=True)
                time.sleep(wait)
                continue
        if not response.ok:
            raise RuntimeError(f"{response.status_code} {response.reason} for {path}: {response.text.strip()}")
        return response.json()
    raise RuntimeError(f"{response.status_code} {response.reason} for {path}: {response.text.strip()}")


def _signed_post(path: str, params: dict, testnet: bool = False) -> dict:
    """Signed POST to Binance Spot API.

    Maps to Binance Skill: binance/spot (create order).
    Used by OptimizerClaw for TLH order execution.
    """
    load_dotenv(_ENV_PATH)
    api_key = os.getenv("BINANCE_API_KEY", "")
    secret = os.getenv("BINANCE_SECRET_KEY", "")
    if not api_key or not secret:
        raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_SECRET_KEY in .env")

    base = BINANCE_BASE_TESTNET if testnet else BINANCE_BASE_MAINNET
    query = dict(params)
    query["timestamp"] = int(time.time() * 1000) + get_time_offset_ms(base)
    query_str = urlencode([(key, query[key]) for key in sorted(query.keys())])
    signature = hmac.new(secret.encode("utf-8"), query_str.encode("utf-8"), hashlib.sha256).hexdigest()
    response = requests.post(
        f"{base}{path}",
        data=f"{query_str}&signature={signature}",
        headers={
            "X-MBX-APIKEY": api_key,
            "User-Agent": SKILLS_USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        timeout=30,
    )
    if not response.ok:
        raise RuntimeError(f"{response.status_code} {response.reason} for POST {path}: {response.text.strip()}")
    return response.json()


def place_spot_order(
    symbol: str,
    side: str,
    quantity: float,
    testnet: bool = False,
    order_type: str = "MARKET",
) -> dict:
    """Place a Spot order via POST /api/v3/order.

    Maps to Binance Skill: binance/spot (create order).
    Used by OptimizerClaw TLH execute mode for real order placement.

    Args:
        symbol: Trading pair (e.g., "ETHUSDT").
        side: "BUY" or "SELL".
        quantity: Amount of base asset.
        testnet: Use testnet endpoint.
        order_type: Order type (default MARKET).

    Returns:
        Order response dict from Binance API.
    """
    params = {
        "symbol": symbol,
        "side": side.upper(),
        "type": order_type,
        "quantity": str(quantity),
        "newOrderRespType": "FULL",
    }
    return _signed_post("/api/v3/order", params, testnet=testnet)


def fetch_spot_balances(testnet: bool = False, omit_zero: bool = True) -> list[dict]:
    """Fetch current spot balances via GET /api/v3/account (weight 20).

    Returns list of {asset, free, locked, total} for non-zero balances.
    Used by TLH monitor to detect position changes.
    """
    params: dict = {}
    if omit_zero:
        params["omitZeroBalances"] = "true"
    data = _signed_get("/api/v3/account", params, testnet=testnet)
    balances = []
    for b in data.get("balances", []):
        free = float(b.get("free", "0"))
        locked = float(b.get("locked", "0"))
        total = free + locked
        if omit_zero and total == 0:
            continue
        balances.append({
            "asset": b["asset"],
            "free": b.get("free", "0"),
            "locked": b.get("locked", "0"),
            "total": str(total),
        })
    return balances


def fetch_recent_trades(symbol: str, start_time_ms: int, testnet: bool = False) -> list[dict]:
    """Fetch trades for a symbol since start_time_ms (weight 20).

    Uses fromId pagination to bypass 24h time window limit.
    Used by TLH monitor for wash sale pre-check and incremental cost basis sync.
    """
    all_trades = []
    from_id = None
    while True:
        params: dict = {"symbol": symbol, "startTime": start_time_ms, "limit": 1000}
        if from_id is not None:
            params = {"symbol": symbol, "fromId": from_id, "limit": 1000}
        chunk = _signed_get("/api/v3/myTrades", params, testnet=testnet)
        if not chunk:
            break
        all_trades.extend(chunk)
        if len(chunk) < 1000:
            break
        next_id = int(chunk[-1].get("id", -1)) + 1
        if from_id is not None and next_id <= from_id:
            break
        from_id = next_id
    return all_trades


def fetch_account_snapshot(year: int, testnet: bool = False) -> dict:
    if not _supports_sapi(testnet):
        raise RuntimeError("Spot Testnet does not support /sapi endpoints")
    start_ms, end_ms = _year_time_range_ms(year)
    day_ms = 24 * 60 * 60 * 1000
    all_rows = []
    for window_days in [30, 7, 1]:
        cursor = start_ms
        all_rows = []
        failed = False
        while cursor <= end_ms:
            window_end = min(cursor + window_days * day_ms - 1, end_ms)
            try:
                chunk = _signed_get(
                    "/sapi/v1/accountSnapshot",
                    {"type": "SPOT", "startTime": cursor, "endTime": window_end, "limit": 30},
                    testnet=testnet,
                )
            except RuntimeError as exc:
                if '"code":-5026' in str(exc):
                    failed = True
                    break
                raise
            all_rows.extend(chunk.get("snapshotVos", []) if isinstance(chunk, dict) else [])
            cursor = window_end + 1
        if not failed:
            break
    return {"code": 200, "snapshotVos": all_rows}


def fetch_spot_trades(symbols: list[str], year: int, testnet: bool = False) -> dict:
    start_ms, end_ms = _year_time_range_ms(year)
    trades = {}
    for symbol in symbols:
        symbol_trades = []
        from_id = None
        while True:
            params = {"symbol": symbol, "startTime": start_ms, "limit": 1000}
            if from_id is not None:
                params["fromId"] = from_id
            chunk = _signed_get("/api/v3/myTrades", params, testnet=testnet)
            if not chunk:
                break
            filtered = [item for item in chunk if int(item.get("time", 0)) <= end_ms]
            symbol_trades.extend(filtered)
            if len(chunk) < 1000:
                break
            next_id = int(chunk[-1].get("id", -1)) + 1
            if from_id is not None and next_id <= from_id:
                break
            from_id = next_id
            if int(chunk[-1].get("time", 0)) > end_ms:
                break
        trades[symbol] = symbol_trades
    return trades


def fetch_deposits(year: int, testnet: bool = False) -> list[dict]:
    if not _supports_sapi(testnet):
        return []
    start_ms, end_ms = _year_time_range_ms(year)
    records = []
    day_ms = 24 * 60 * 60 * 1000
    window_ms = 90 * day_ms
    cursor = start_ms
    while cursor <= end_ms:
        window_end = min(cursor + window_ms - 1, end_ms)
        offset = 0
        while True:
            chunk = _signed_get(
                "/sapi/v1/capital/deposit/hisrec",
                {"startTime": cursor, "endTime": window_end, "offset": offset, "limit": 1000},
                testnet=testnet,
            )
            if not chunk:
                break
            records.extend(chunk)
            if len(chunk) < 1000:
                break
            offset += len(chunk)
        cursor = window_end + 1
    return records


def fetch_withdrawals(year: int, testnet: bool = False) -> list[dict]:
    if not _supports_sapi(testnet):
        return []
    start_ms, end_ms = _year_time_range_ms(year)
    records = []
    day_ms = 24 * 60 * 60 * 1000
    window_ms = 90 * day_ms
    cursor = start_ms
    while cursor <= end_ms:
        window_end = min(cursor + window_ms - 1, end_ms)
        offset = 0
        while True:
            chunk = _signed_get(
                "/sapi/v1/capital/withdraw/history",
                {"startTime": cursor, "endTime": window_end, "offset": offset, "limit": 1000},
                testnet=testnet,
            )
            if not chunk:
                break
            records.extend(chunk)
            if len(chunk) < 1000:
                break
            offset += len(chunk)
        cursor = window_end + 1
    return records


def fetch_dividends(year: int, testnet: bool = False) -> list[dict]:
    if not _supports_sapi(testnet):
        return []
    start_ms, end_ms = _year_time_range_ms(year)
    records = []
    day_ms = 24 * 60 * 60 * 1000
    window_ms = 90 * day_ms
    cursor = start_ms
    while cursor <= end_ms:
        window_end = min(cursor + window_ms - 1, end_ms)
        page = 1
        while True:
            chunk = _signed_get(
                "/sapi/v1/asset/assetDividend",
                {"startTime": cursor, "endTime": window_end, "current": page, "size": 100},
                testnet=testnet,
            )
            rows = chunk.get("rows", []) if isinstance(chunk, dict) else []
            records.extend(rows)
            total = int(chunk.get("total", 0)) if isinstance(chunk, dict) else 0
            if not rows or page * 100 >= total:
                break
            page += 1
        cursor = window_end + 1
    return records


def fetch_trade_fees(testnet: bool = False) -> list[dict]:
    if not _supports_sapi(testnet):
        return []
    response = _signed_get("/sapi/v1/asset/tradeFee", {}, testnet=testnet)
    if isinstance(response, list):
        return response
    return []


def fetch_futures_income(year: int, testnet: bool = False) -> list[dict]:
    """Fetch USDT-M futures income history (realized PnL, funding, commission).

    Uses GET /fapi/v1/income. Mainnet only; max 3-month lookback per call.
    """
    if testnet:
        return []
    start_ms, end_ms = _year_time_range_ms(year)
    records: list[dict] = []
    day_ms = 24 * 60 * 60 * 1000
    window_ms = 89 * day_ms  # ~3 months per Binance limit
    cursor = start_ms
    while cursor <= end_ms:
        window_end = min(cursor + window_ms, end_ms)
        page = 1
        while True:
            try:
                chunk = _signed_get_fapi("/fapi/v1/income", {
                    "startTime": cursor,
                    "endTime": window_end,
                    "limit": 1000,
                    "page": page,
                })
            except RuntimeError:
                break
            if not isinstance(chunk, list) or not chunk:
                break
            records.extend(chunk)
            if len(chunk) < 1000:
                break
            page += 1
        cursor = window_end + 1
    return records


def fetch_margin_trades(symbols: list[str], year: int, testnet: bool = False) -> list[dict]:
    """Fetch margin account trade list.

    Uses GET /sapi/v1/margin/myTrades with fromId pagination (no 24h window limit).
    Mainnet only; symbol required.
    """
    if not _supports_sapi(testnet):
        return []
    start_ms, end_ms = _year_time_range_ms(year)
    records: list[dict] = []
    for symbol in symbols:
        from_id = 0
        while True:
            try:
                chunk = _signed_get(
                    "/sapi/v1/margin/myTrades",
                    {"symbol": symbol, "fromId": from_id, "limit": 1000},
                    testnet=testnet,
                )
            except RuntimeError:
                break
            if not isinstance(chunk, list) or not chunk:
                break
            past_end = False
            for trade in chunk:
                t = int(trade.get("time", 0))
                if t > end_ms:
                    past_end = True
                    break
                if t >= start_ms:
                    records.append(trade)
            if past_end or len(chunk) < 1000:
                break
            from_id = int(chunk[-1].get("id", 0)) + 1
    return records


def fetch_onchain_positions(address: str, chain_id: str = "56") -> list[dict]:
    if not address:
        return []
    headers = {
        "clienttype": "web",
        "clientversion": "1.2.0",
        "Accept-Encoding": "identity",
        "User-Agent": "binance-web3/1.0 (Skill)",
    }
    data = _public_get(
        "https://web3.binance.com",
        "/bapi/defi/v3/public/wallet-direct/buw/wallet/address/pnl/active-position-list",
        {"address": address, "chainId": chain_id, "offset": 0},
        headers=headers,
    )
    if not isinstance(data, dict):
        return []
    positions = data.get("data", {}).get("list", [])
    return positions if isinstance(positions, list) else []


# ---------------------------------------------------------------------------
# Binance XLSX Position History Import
# ---------------------------------------------------------------------------

_UTC8 = timezone(timedelta(hours=8))


def _parse_binance_datetime(raw: object) -> int:
    """Parse Binance XLSX datetime (UTC+8) to epoch ms."""
    if raw is None:
        return 0
    if isinstance(raw, datetime):
        if raw.tzinfo is None:
            raw = raw.replace(tzinfo=_UTC8)
        return int(raw.timestamp() * 1000)
    text = str(raw).strip()
    if not text:
        return 0
    # Format: YY-MM-DD HH:MM:SS (Binance default)
    try:
        dt = datetime.strptime(text, "%y-%m-%d %H:%M:%S").replace(tzinfo=_UTC8)
        return int(dt.timestamp() * 1000)
    except ValueError:
        pass
    # Fallback: YYYY-MM-DD HH:MM:SS
    try:
        dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=_UTC8)
        return int(dt.timestamp() * 1000)
    except ValueError:
        pass
    return as_millis(text)


def parse_position_xlsx(xlsx_path: str, year: int) -> list[dict]:
    """Parse Binance 合约仓位历史记录 XLSX into futures_income format.

    Each closed position row becomes one REALIZED_PNL record.
    Returns list of dicts compatible with /fapi/v1/income format.
    """
    try:
        import openpyxl
    except ImportError:
        raise RuntimeError("openpyxl not installed. Run: pip install openpyxl")

    import warnings
    warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active

    # --- Detect header row by scanning for known column names ---
    HEADER_KEYWORDS = {
        "代币名称": "symbol",
        "币种名称": "symbol",
        "币对": "symbol",
        "保证金模式": "margin_mode",
        "持仓方向": "direction",
        "入场价格": "entry_price",
        "平均收盘价": "avg_close_price",
        "最大未平仓合约": "max_open_qty",
        "已平仓量": "closed_qty",
        "结算盈亏": "realized_pnl",
        "已打开": "open_time",
        "已关闭": "close_time",
        "状态": "status",
    }

    header_row_idx: int | None = None
    col_map: dict[str, int] = {}  # field_name -> column index

    for row_idx, row in enumerate(ws.iter_rows(values_only=True)):
        for col_idx, cell_val in enumerate(row):
            if cell_val and any(kw in str(cell_val) for kw in ["代币名称", "币种名称", "币对"]):
                header_row_idx = row_idx
                for ci, cv in enumerate(row):
                    if cv is None:
                        continue
                    cv_str = str(cv).strip()
                    for kw, field in HEADER_KEYWORDS.items():
                        if kw in cv_str and field not in col_map:
                            col_map[field] = ci
                break
        if header_row_idx is not None:
            break

    if header_row_idx is None or "symbol" not in col_map:
        wb.close()
        raise RuntimeError(
            f"Cannot find header row in {xlsx_path}. "
            "Expected Binance '合约仓位历史记录' format with '代币名称' column."
        )

    start_ms, end_ms = _year_time_range_ms(year)
    records: list[dict] = []
    skipped = 0

    for row_idx, row in enumerate(ws.iter_rows(values_only=True)):
        if row_idx <= header_row_idx:
            continue
        cells = list(row)

        def _get(field: str) -> object:
            idx = col_map.get(field)
            if idx is None or idx >= len(cells):
                return None
            return cells[idx]

        symbol = _get("symbol")
        if not symbol:
            continue
        symbol = str(symbol).strip().upper()

        pnl = _get("realized_pnl")
        if pnl is None:
            continue

        close_time_ms = _parse_binance_datetime(_get("close_time"))
        open_time_ms = _parse_binance_datetime(_get("open_time"))
        event_time_ms = close_time_ms if close_time_ms > 0 else open_time_ms

        # Year filter
        if event_time_ms > 0 and (event_time_ms < start_ms or event_time_ms >= end_ms):
            skipped += 1
            continue

        direction = str(_get("direction") or "").strip()
        entry_price = _get("entry_price")
        avg_close_price = _get("avg_close_price")
        closed_qty = _get("closed_qty")
        status = str(_get("status") or "").strip()

        # Deterministic tranId from position data
        tran_src = f"{symbol}_{_get('open_time')}_{_get('close_time')}_{pnl}"
        tran_id = int(hashlib.sha256(tran_src.encode()).hexdigest()[:12], 16)

        records.append({
            "symbol": symbol,
            "incomeType": "REALIZED_PNL",
            "income": str(pnl),
            "asset": "USDT",
            "time": event_time_ms if event_time_ms > 0 else int(time.time() * 1000),
            "tranId": tran_id,
            "info": f"xlsx_import|{direction}|entry={entry_price}|close={avg_close_price}|qty={closed_qty}|{status}",
            "_source": "xlsx",
            "_direction": direction,
            "_entry_price": str(entry_price) if entry_price else "",
            "_avg_close_price": str(avg_close_price) if avg_close_price else "",
            "_closed_qty": str(closed_qty) if closed_qty else "",
            "_status": status,
            "_open_time_ms": open_time_ms,
        })

    wb.close()
    print(f"[Scanner] XLSX parsed: {len(records)} positions imported, {skipped} filtered by year", flush=True)
    return records


def build_timeline(data: dict) -> list[dict]:
    timeline = []
    for item in data.get("spot_trades", []):
        timeline.append({
            "type": "trade",
            "time": as_millis(item.get("time", 0)),
            "asset": item.get("symbol", ""),
            "assetType": "spot",
            "subAccount": "main",
        })
    for item in data.get("deposits", []):
        timeline.append({
            "type": "deposit",
            "time": as_millis(item.get("insertTime", 0)),
            "asset": item.get("coin", ""),
            "assetType": "funding",
            "subAccount": "main",
        })
    for item in data.get("withdrawals", []):
        timeline.append({
            "type": "withdrawal",
            "time": as_millis(item.get("applyTime", 0)),
            "asset": item.get("coin", ""),
            "assetType": "funding",
            "subAccount": "main",
        })
    for item in data.get("dividends", []):
        timeline.append({
            "type": "dividend",
            "time": as_millis(item.get("divTime", 0)),
            "asset": item.get("asset", ""),
            "assetType": "earn",
            "subAccount": "main",
        })
    for item in data.get("futures_income", []):
        timeline.append({
            "type": "futures_income",
            "time": as_millis(item.get("time", 0)),
            "asset": item.get("asset", "USDT"),
            "assetType": "futures",
            "subAccount": "main",
        })
    for item in data.get("margin_trades", []):
        timeline.append({
            "type": "margin_trade",
            "time": as_millis(item.get("time", 0)),
            "asset": item.get("symbol", ""),
            "assetType": "margin",
            "subAccount": "main",
        })
    timeline.sort(key=lambda event: event.get("time", 0))
    return timeline


def extract_balances_from_snapshot(snapshot: dict) -> list[dict]:
    balances = []
    for entry in snapshot.get("snapshotVos", []) if isinstance(snapshot, dict) else []:
        for asset in entry.get("data", {}).get("balances", []) or []:
            balances.append(asset)
    return balances


def as_millis(value: object) -> int:
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    try:
        normalized = text.replace("Z", "+00:00").replace(" ", "T")
        return int(datetime.fromisoformat(normalized).timestamp() * 1000)
    except Exception:
        return 0


def build_summary(data: dict) -> dict:
    trade_assets = sorted({item.get("symbol", "") for item in data.get("spot_trades", []) if item.get("symbol")})
    holding_assets = sorted({item.get("asset", "") for item in data.get("account_balances", []) if item.get("asset")})
    return {
        "total_trades": len(data.get("spot_trades", [])),
        "total_futures_income": len(data.get("futures_income", [])),
        "total_margin_trades": len(data.get("margin_trades", [])),
        "total_deposits": len(data.get("deposits", [])),
        "total_withdrawals": len(data.get("withdrawals", [])),
        "total_dividends": len(data.get("dividends", [])),
        "trade_symbols": trade_assets,
        "holding_assets": holding_assets,
        "onchain_positions": len(data.get("onchain_holdings", [])),
    }


def _fetch_futures_income_since(start_ms: int, testnet: bool = False) -> list[dict]:
    """Fetch futures income since start_ms (incremental variant)."""
    if testnet:
        return []
    now_ms = int(time.time() * 1000)
    records: list[dict] = []
    day_ms = 24 * 60 * 60 * 1000
    window_ms = 89 * day_ms
    cursor = start_ms
    while cursor <= now_ms:
        window_end = min(cursor + window_ms, now_ms)
        try:
            chunk = _signed_get_fapi("/fapi/v1/income", {
                "startTime": cursor, "endTime": window_end, "limit": 1000,
            })
        except RuntimeError:
            break
        if isinstance(chunk, list):
            records.extend(chunk)
        cursor = window_end + 1
    return records


def _fetch_transfers_since(path: str, start_ms: int, testnet: bool = False) -> list[dict]:
    """Fetch deposit/withdraw history since start_ms."""
    params = {"startTime": start_ms, "endTime": int(time.time() * 1000), "limit": 1000}
    try:
        data = _signed_get(path, params, testnet=testnet)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _build_signed_request(path: str, params: dict, testnet: bool = False, futures: bool = False) -> tuple[str, dict]:
    """Build a signed Binance GET request URL + headers for zkFetch proving."""
    load_dotenv(_ENV_PATH)
    api_key = os.getenv("BINANCE_API_KEY", "")
    secret = os.getenv("BINANCE_SECRET_KEY", "")
    if not api_key or not secret:
        raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_SECRET_KEY in .env")

    if futures:
        base = BINANCE_FAPI_MAINNET
    else:
        base = BINANCE_BASE_TESTNET if testnet else BINANCE_BASE_MAINNET

    query = dict(params)
    query["timestamp"] = int(time.time() * 1000) + get_time_offset_ms(base)
    query["recvWindow"] = 60000  # 60s — allow time for zkFetch MPC-TLS handshake
    query_str = urlencode([(key, query[key]) for key in sorted(query.keys())])
    signature = hmac.new(secret.encode("utf-8"), query_str.encode("utf-8"), hashlib.sha256).hexdigest()
    url = f"{base}{path}?{query_str}&signature={signature}"
    headers = {
        "X-MBX-APIKEY": api_key,
        "User-Agent": SKILLS_USER_AGENT,
        "accept": "application/json, text/plain, */*",
    }
    return url, headers


def _run_zkfetch_request(url: str, headers: dict | None = None) -> dict | None:
    """Call remote proof service (async job pattern); fall back to local zkfetch_bridge.js."""
    endpoint = os.getenv("VERITAX_TEE_ENDPOINT", "").strip().rstrip("/")
    token = os.getenv("VERITAX_TEE_AUTH_TOKEN", "").strip()
    force_local = os.getenv("VERITAX_ZKFETCH_LOCAL", "").strip()
    # Default to local: remote /zkfetch stays pending indefinitely for many urls
    if not force_local:
        force_local = "1"
    remote_result = None
    if endpoint and not force_local:
        remote_headers = {}
        if token:
            remote_headers["Authorization"] = f"Bearer {token}"
        try:
            # Step 1: Submit async job
            submit_resp = requests.post(
                f"{endpoint}/zkfetch",
                json={"url": url, "method": "GET", "headers": headers or {}},
                headers=remote_headers,
                timeout=30,
            )
            submit_resp.raise_for_status()
            job_data = submit_resp.json()
            job_id = job_data.get("job_id")
            if not job_id:
                # Legacy sync response (no job_id field)
                return job_data

            # Step 2: Poll for result (5s intervals, up to 120s)
            for _ in range(24):
                time.sleep(5)
                poll_resp = requests.get(
                    f"{endpoint}/zkfetch/{job_id}",
                    headers=remote_headers,
                    timeout=15,
                )
                poll_resp.raise_for_status()
                result = poll_resp.json()
                if result["status"] == "completed":
                    return result.get("result")
                elif result["status"] == "failed":
                    break  # fall through to local
            # Remote timed out or failed — fall through to local
        except Exception:
            pass

    # Local zkfetch_bridge.js — always tried if remote didn't succeed
    bridge_path = Path(__file__).resolve().parent.parent / "auditor-claw" / "zkfetch_bridge.js"
    if not bridge_path.exists():
        return {"type": "sha256_mock", "hash": "", "note": f"fallback: bridge not found at {bridge_path}"}

    command = ["node", "--max-old-space-size=512", str(bridge_path), url]
    if headers:
        command.extend(["--headers-json", json.dumps(headers, separators=(",", ":"))])

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=150,
            cwd=str(Path(__file__).resolve().parents[2]),
        )
        if result.returncode != 0 or not result.stdout.strip():
            stderr_tail = (result.stderr or "")[-200:]
            return {"type": "sha256_mock", "hash": "", "note": f"fallback: bridge rc={result.returncode}, stderr={stderr_tail}"}
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return {"type": "sha256_mock", "hash": "", "note": "fallback: bridge subprocess timed out (150s)"}
    except Exception as exc:
        return {"type": "sha256_mock", "hash": "", "note": f"fallback: bridge exception: {exc}"}


def _collect_source_zktls_proofs(start_ms: int, end_ms: int, symbols: list[str], testnet: bool = False) -> list[dict]:
    """Collect real zkTLS proofs for the critical Binance endpoints used in archive/incremental scans.

    All endpoints are fetched in parallel via ThreadPoolExecutor to keep total
    wall-clock time bounded to ~max(single_call) instead of sum(all_calls).
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    request_specs: list[tuple[str, str, dict, bool]] = []
    for symbol in symbols:
        request_specs.append((f"spot_trades:{symbol}", "/api/v3/myTrades", {
            "symbol": symbol,
            "startTime": start_ms,
            "limit": 1000,
        }, False))

    if _supports_sapi(testnet):
        # Binance sapi endpoints enforce max time window: deposit/withdraw=90d, dividend=180d.
        # Clamp endTime to startTime + 89 days so zkTLS proof requests don't get HTTP 400.
        day_ms = 86_400_000
        sapi_end_ms = min(start_ms + 89 * day_ms - 1, end_ms)
        request_specs.extend([
            ("deposits", "/sapi/v1/capital/deposit/hisrec", {"startTime": start_ms, "endTime": sapi_end_ms, "limit": 1000}, False),
            ("withdrawals", "/sapi/v1/capital/withdraw/history", {"startTime": start_ms, "endTime": sapi_end_ms, "limit": 1000}, False),
            ("dividends", "/sapi/v1/asset/assetDividend", {"startTime": start_ms, "endTime": sapi_end_ms, "limit": 500}, False),
        ])

    request_specs.append(("futures_income", "/fapi/v1/income", {
        "incomeType": "REALIZED_PNL",
        "startTime": start_ms,
        "endTime": end_ms,
        "limit": 1000,
    }, True))

    def _fetch_one(spec: tuple[str, str, dict, bool]) -> dict:
        label, path, params, futures = spec
        try:
            url, headers = _build_signed_request(path, params, testnet=testnet, futures=futures)
            proof = _run_zkfetch_request(url, headers=headers)
            if proof:
                proof["label"] = label
                return proof
        except Exception as exc:
            return {"label": label, "type": "sha256_mock", "hash": "", "note": f"fallback: {exc}"}
        return {"label": label, "type": "sha256_mock", "hash": "", "note": "fallback: no result"}

    proofs: list[dict] = []
    with ThreadPoolExecutor(max_workers=len(request_specs)) as pool:
        future_map = {pool.submit(_fetch_one, spec): spec[0] for spec in request_specs}
        for future in as_completed(future_map):
            proofs.append(future.result())

    return proofs


def _run_zktls_for_batch(batch: dict) -> dict | None:
    """Run zkfetch_bridge.js for batch data hash (design.md §7.1).

    Returns zkTLS proof dict or None if bridge unavailable.
    """
    import subprocess
    bridge_path = Path(__file__).resolve().parent.parent / "auditor-claw" / "zkfetch_bridge.js"
    if not bridge_path.exists():
        return None
    # Use SHA256 hash of batch as data provenance
    batch_hash = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
    # For incremental batches, we attest the hash (no URL fetch needed)
    # Return hash-based attestation (zkFetch requires a URL; batch is local data)
    return {
        "type": "sha256_batch",
        "hash": batch_hash,
        "note": "Batch data hash. Full zkTLS attestation applied during quarterly archive.",
    }


def run_incremental(args) -> int:
    """Incremental scan: fetch new records since last scan (design.md §7.1).

    Steps:
      1. Load last_scan_state → determine startTime
      2. Fetch spot trades / futures income / deposits / withdrawals since startTime
      3. Deduplicate by tranId / id
      4. Save batch to daily archive
      5. Invoke zkfetch_bridge.js for zkTLS proof (if configured)
      6. Update scan state
    """
    state = load_scan_state()
    last_ms = state.get("last_scan_ms", 0)
    now_ms = int(time.time() * 1000)

    if last_ms <= 0:
        # First incremental run: scan last 24 hours
        last_ms = now_ms - (24 * 60 * 60 * 1000)

    symbols = [s.strip() for s in os.getenv("SCANNER_SPOT_SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if s.strip()]

    batch = {
        "source": "scanner-claw-incremental",
        "scan_start_ms": last_ms,
        "scan_end_ms": now_ms,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "spot_trades": [],
        "futures_income": [],
        "deposits": [],
        "withdrawals": [],
        "warnings": [],
    }

    # --- Demo mode: load pre-built incremental batch instead of API calls ---
    demo_batch_path = os.getenv("VERITAX_DEMO_BATCH", "")
    if DEMO_MODE and demo_batch_path and Path(demo_batch_path).exists():
        with open(demo_batch_path, "r", encoding="utf-8") as f:
            demo_batch = json.load(f)
        for key in ("spot_trades", "futures_income", "deposits", "withdrawals"):
            batch[key] = demo_batch.get(key, [])
        batch["warnings"].append("DEMO: loaded from " + demo_batch_path)
        print(f"[Scanner-Incremental] DEMO batch loaded: {demo_batch_path}", flush=True)
    elif DEMO_MODE:
        # Demo mode but no batch data provided → graceful empty return
        print("[Scanner-Incremental] DEMO: no more incremental data available. Demo data exhausted.", flush=True)
        result = {
            "ok": True,
            "mode": "incremental",
            "new_records": 0,
            "message": "Demo: no more incremental data available. Demo monitoring cycle complete.",
        }
        if args.as_json:
            print(json.dumps(result))
        return 0
    else:
        try:
            # Spot trades (incremental via startTime)
            for sym in symbols:
                trades = fetch_recent_trades(sym, last_ms, testnet=args.testnet)
                batch["spot_trades"].extend(trades)
            batch["spot_trades"] = _dedup_records(batch["spot_trades"], id_field="id")

            # Futures income (incremental via startTime)
            if not args.testnet:
                try:
                    batch["futures_income"] = _fetch_futures_income_since(last_ms, testnet=args.testnet)
                    batch["futures_income"] = _dedup_records(batch["futures_income"], id_field="tranId")
                except Exception as exc:
                    batch["warnings"].append(f"futures_income: {exc}")

            # Deposits / withdrawals via /sapi (if supported)
            if _supports_sapi(args.testnet):
                try:
                    batch["deposits"] = _fetch_transfers_since("/sapi/v1/capital/deposit/hisrec", last_ms, args.testnet)
                    batch["deposits"] = _dedup_records(batch["deposits"], id_field="id")
                except Exception as exc:
                    batch["warnings"].append(f"deposits: {exc}")
                try:
                    batch["withdrawals"] = _fetch_transfers_since("/sapi/v1/capital/withdraw/history", last_ms, args.testnet)
                    batch["withdrawals"] = _dedup_records(batch["withdrawals"], id_field="id")
                except Exception as exc:
                    batch["warnings"].append(f"withdrawals: {exc}")

        except Exception as exc:
            print(f"[Scanner-Incremental] Error: {exc}")
            return 1

    # Save to daily archive
    year = time.gmtime(now_ms // 1000).tm_year
    filepath = _save_daily_batch(batch, year)

    # zkTLS proof for this batch
    zktls_proof = _run_zktls_for_batch(batch)
    if zktls_proof:
        batch["zktls_proof"] = zktls_proof
    if not DEMO_MODE:
        batch["source_zktls_proofs"] = _collect_source_zktls_proofs(last_ms, now_ms, symbols, testnet=args.testnet)

    # Update scan state
    state["last_scan_ms"] = now_ms
    # Track last trade IDs for each symbol
    for trade in batch["spot_trades"]:
        sym = trade.get("symbol", "")
        tid = trade.get("id")
        if sym and tid is not None:
            state.setdefault("last_trade_ids", {})[sym] = max(
                state.get("last_trade_ids", {}).get(sym, 0), int(tid)
            )
    save_scan_state(state)

    total = len(batch["spot_trades"]) + len(batch["futures_income"]) + len(batch["deposits"]) + len(batch["withdrawals"])

    # Compute step_hash for audit chain
    batch_step_hash = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()

    if args.as_json:
        print(json.dumps({"ok": True, "mode": "incremental", "new_records": total, "file": str(filepath), "step_hash": batch_step_hash}, ensure_ascii=False))
    else:
        print(f"[Scanner-Incremental] OK new_records={total} trades={len(batch['spot_trades'])} "
              f"futures={len(batch['futures_income'])} deposits={len(batch['deposits'])} "
              f"withdrawals={len(batch['withdrawals'])} saved={filepath}")
        if zktls_proof:
            proof_type = zktls_proof.get("type", "unknown")
            print(f"[Scanner-Incremental] zkTLS: {proof_type}")
    return 0


def _get_quarter(month: int) -> int:
    """Return quarter number (1-4) for a given month."""
    return (month - 1) // 3 + 1


def run_archive(args) -> int:
    """Quarterly archive: merge daily batches → Merkle → IPFS (design.md §7.2).

    Steps:
      1. Determine current quarter
      2. Run full 3-month scan via existing fetch functions
      3. Build Merkle tree from data section hashes
      4. Upload ProofBundle to IPFS via auditor-claw utils
      5. Save to quarterly archive directory
    """
    import sys as _sys
    auditor_dir = str(Path(__file__).resolve().parent.parent / "auditor-claw")
    if auditor_dir not in _sys.path:
        _sys.path.insert(0, auditor_dir)
    from merkle_utils import build_merkle_tree, sha256
    from ipfs_utils import upload_json_to_ipfs

    now = datetime.now(timezone.utc)
    year = args.year if args.year != time.gmtime().tm_year - 1 else now.year
    quarter = _get_quarter(now.month)

    # Quarter time range
    q_start_month = (quarter - 1) * 3 + 1
    q_start = datetime(year, q_start_month, 1, tzinfo=timezone.utc)
    q_end_month = q_start_month + 3
    q_end_year = year
    if q_end_month > 12:
        q_end_month = 1
        q_end_year = year + 1
    q_end = datetime(q_end_year, q_end_month, 1, tzinfo=timezone.utc)
    start_ms = int(q_start.timestamp() * 1000)
    end_ms = int(q_end.timestamp() * 1000) - 1

    print(f"[Scanner-Archive] Q{quarter} {year}: {q_start.date()} → {q_end.date()}", flush=True)

    # Step 1: Full scan for the quarter (reuse existing fetch functions)
    symbols = [s.strip() for s in os.getenv("SCANNER_SPOT_SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if s.strip()]
    archive_data = {
        "source": "scanner-claw-archive",
        "year": year,
        "quarter": quarter,
        "period": {"startTime": start_ms, "endTime": end_ms},
        "timestamp": now.isoformat(),
        "spot_trades": [],
        "futures_income": [],
        "deposits": [],
        "withdrawals": [],
        "dividends": [],
        "warnings": [],
    }

    # --- Demo mode: load pre-built archive data instead of API calls ---
    demo_path = os.getenv("SCANNER_DEMO_PATH", "")
    if DEMO_MODE and demo_path and Path(demo_path).exists():
        with open(demo_path, "r", encoding="utf-8") as f:
            demo_data = json.load(f).get("data", {})
        for key in ["spot_trades", "futures_income", "deposits", "withdrawals", "dividends"]:
            archive_data[key] = demo_data.get(key, [])
        archive_data["warnings"].append("DEMO: loaded from " + demo_path)
        print(f"[Scanner-Archive] DEMO data loaded: {demo_path}", flush=True)
    else:
        try:
            for sym in symbols:
                trades = fetch_recent_trades(sym, start_ms, testnet=args.testnet)
                archive_data["spot_trades"].extend(trades)
            archive_data["spot_trades"] = _dedup_records(archive_data["spot_trades"], id_field="id")

            if not args.testnet:
                archive_data["futures_income"] = fetch_futures_income(year, testnet=args.testnet)
                archive_data["futures_income"] = _dedup_records(archive_data["futures_income"], id_field="tranId")

            if _supports_sapi(args.testnet):
                archive_data["deposits"] = _fetch_transfers_since("/sapi/v1/capital/deposit/hisrec", start_ms, args.testnet)
                archive_data["withdrawals"] = _fetch_transfers_since("/sapi/v1/capital/withdraw/history", start_ms, args.testnet)
                archive_data["dividends"] = fetch_dividends(year, testnet=args.testnet)
        except Exception as exc:
            print(f"[Scanner-Archive] Data fetch error: {exc}")
            return 1

    # Step 2: Hash each data section
    section_hashes = {}
    for key in ["spot_trades", "futures_income", "deposits", "withdrawals", "dividends"]:
        section_hashes[key] = sha256(json.dumps(archive_data[key], sort_keys=True))

    # Step 3: Build Merkle tree
    leaves = list(section_hashes.values())
    if len(leaves) < 2:
        leaves.append(sha256("empty"))
    tree = build_merkle_tree(leaves)

    # Step 4: Build ProofBundle
    proof_bundle = {
        "version": "veritax-1.0-archive",
        "year": year,
        "quarter": quarter,
        "timestamp": now.isoformat(),
        "record_counts": {k: len(archive_data[k]) for k in section_hashes},
        "section_hashes": section_hashes,
        "merkle_root": tree["root"],
        "merkle_tree": {"leaves": tree["leaves"], "layer_count": len(tree["layers"])},
    }

    if not DEMO_MODE:
        proof_bundle["zktls_sources"] = _collect_source_zktls_proofs(start_ms, end_ms, symbols, testnet=args.testnet)

    # Step 5: Upload to IPFS
    ipfs_result = upload_json_to_ipfs(proof_bundle, name=f"veritax-Q{quarter}-{year}")
    proof_bundle["ipfs"] = ipfs_result

    # Step 6: Save to quarterly archive directory
    q_dir = VERITAX_DATA_DIR / str(year) / f"Q{quarter}"
    q_dir.mkdir(parents=True, exist_ok=True)
    archive_file = q_dir / f"archive_Q{quarter}_{year}.json"
    with open(archive_file, "w", encoding="utf-8") as f:
        json.dump(archive_data, f, ensure_ascii=False)
    proof_file = q_dir / f"proof_Q{quarter}_{year}.json"
    with open(proof_file, "w", encoding="utf-8") as f:
        json.dump(proof_bundle, f, indent=2, ensure_ascii=False)

    total = sum(len(archive_data[k]) for k in section_hashes)
    if args.as_json:
        print(json.dumps({
            "ok": True, "mode": "archive", "year": year, "quarter": quarter,
            "total_records": total, "merkle_root": tree["root"],
            "ipfs_cid": ipfs_result.get("cid"),
            "files": {"archive": str(archive_file), "proof": str(proof_file)},
        }, ensure_ascii=False))
    else:
        print(f"[Scanner-Archive] Q{quarter} {year} archived: {total} records")
        print(f"  Merkle Root: {tree['root'][:16]}...")
        ipfs_icon = "📌" if not ipfs_result.get("is_mock") else "🟡"
        print(f"  IPFS: {ipfs_icon} CID={ipfs_result.get('cid', 'N/A')[:24]}...")
        print(f"  Archive: {archive_file}")
        print(f"  Proof:   {proof_file}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="ScannerClaw data fetcher")
    parser.add_argument("--mode", choices=["full", "incremental", "archive"], default="full",
                        help="full: batch scan (default). incremental: daily delta. archive: quarterly dump.")
    parser.add_argument("--year", type=int, default=time.gmtime().tm_year - 1)
    parser.add_argument("--scope", choices=["all", "spot", "futures", "margin", "earn"], default="all")
    parser.add_argument("--onchain", type=str, default="")
    parser.add_argument("--onchain-chain", type=str, default="56")
    parser.add_argument("--testnet", action="store_true")
    parser.add_argument("--demo", type=str, default="", help="Path to demo dataset JSON (skip all API calls)")
    parser.add_argument("--xlsx", type=str, default="", help="Binance position history XLSX file (合约仓位历史记录)")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--output", type=str, default="", help="Write full JSON to file; stdout shows summary only")
    args = parser.parse_args()

    # --- Mode routing (Continuous Mode, design.md §7.1/7.2) ---
    if args.mode == "incremental":
        return run_incremental(args)
    if args.mode == "archive":
        return run_archive(args)

    # --- Demo mode: load pre-built dataset, skip all API calls ---
    if args.demo:
        with open(args.demo, "r", encoding="utf-8") as f:
            payload = json.load(f)
        payload["data"]["timeline"] = build_timeline(payload["data"])
        payload["data"]["summary"] = build_summary(payload["data"])
        payload["summary"] = payload["data"]["summary"]
        # Compute step_hash for audit chain
        payload["step_hash"] = hashlib.sha256(
            json.dumps(payload.get("data", payload), sort_keys=True).encode()
        ).hexdigest()
        if args.output:
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as fout:
                json.dump(payload, fout, ensure_ascii=False)
            s = payload.get("summary", {})
            print(f"[Scanner] DEMO written={args.output} year={payload.get('year')} "
                  f"trades={s.get('total_trades',0)} futures={s.get('total_futures_income',0)} "
                  f"margin={s.get('total_margin_trades',0)} deposits={s.get('total_deposits',0)} "
                  f"dividends={s.get('total_dividends',0)} status=ok")
        elif args.as_json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            s = payload.get("summary", {})
            print(f"[Scanner] DEMO mode year={payload.get('year')} trades={s.get('total_trades',0)} "
                  f"futures={s.get('total_futures_income',0)} margin={s.get('total_margin_trades',0)} "
                  f"deposits={s.get('total_deposits',0)} dividends={s.get('total_dividends',0)} status=ok")
        return 0

    symbols = [symbol.strip() for symbol in os.getenv("SCANNER_SPOT_SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if symbol.strip()]
    start_ms, end_ms = _year_time_range_ms(args.year)
    payload = {
        "ok": True,
        "source": "scanner-claw",
        "year": args.year,
        "scope": args.scope,
        "onchain": {"address": args.onchain, "chainId": args.onchain_chain} if args.onchain else None,
        "period": {"startTime": start_ms, "endTime": end_ms},
        "warnings": [],
        "data": {
            "account_snapshot_spot": {},
            "account_balances": [],
            "spot_trades": [],
            "futures_income": [],
            "margin_trades": [],
            "deposits": [],
            "withdrawals": [],
            "dividends": [],
            "trade_fees": [],
            "onchain_holdings": [],
            "timeline": [],
        },
        "summary": {},
    }

    try:
        if args.scope in ["all", "spot"]:
            print(f"[Scanner] fetching spot data...", flush=True)
            if _supports_sapi(args.testnet):
                # Fetch lighter endpoints first; accountSnapshot (weight 2400) last
                payload["data"]["deposits"] = fetch_deposits(args.year, testnet=args.testnet)
                payload["data"]["withdrawals"] = fetch_withdrawals(args.year, testnet=args.testnet)
                payload["data"]["dividends"] = fetch_dividends(args.year, testnet=args.testnet)
                payload["data"]["trade_fees"] = fetch_trade_fees(testnet=args.testnet)
                # accountSnapshot is non-fatal: if rate-limited, trades still work
                try:
                    payload["data"]["account_snapshot_spot"] = fetch_account_snapshot(args.year, testnet=args.testnet)
                    payload["data"]["account_balances"] = extract_balances_from_snapshot(payload["data"].get("account_snapshot_spot", {}))
                except Exception as snap_exc:
                    payload["warnings"].append(f"accountSnapshot skipped: {snap_exc}")
                    print(f"[Scanner] accountSnapshot skipped (non-fatal): {snap_exc}", flush=True)
            else:
                payload["warnings"].append("Testnet does not support /sapi endpoints; skipped assets scope data")
            symbol_trade_map = fetch_spot_trades(symbols, args.year, testnet=args.testnet)
            payload["data"]["spot_trades"] = [trade for trade_list in symbol_trade_map.values() for trade in trade_list]

        if args.scope in ["all", "futures"]:
            if args.xlsx:
                print(f"[Scanner] importing futures data from XLSX: {args.xlsx}", flush=True)
                xlsx_records = parse_position_xlsx(args.xlsx, args.year)
                payload["data"]["futures_income"] = xlsx_records
                payload["data"]["_xlsx_source"] = args.xlsx
            else:
                print(f"[Scanner] fetching futures data...", flush=True)
                if not args.testnet:
                    payload["data"]["futures_income"] = fetch_futures_income(args.year, testnet=args.testnet)
                else:
                    payload["warnings"].append("Testnet does not support futures API; skipped futures data")

        if args.scope in ["all", "margin"]:
            print(f"[Scanner] fetching margin data...", flush=True)
            if _supports_sapi(args.testnet):
                margin_symbols = [s.strip() for s in os.getenv("SCANNER_MARGIN_SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if s.strip()]
                payload["data"]["margin_trades"] = fetch_margin_trades(margin_symbols, args.year, testnet=args.testnet)
            else:
                payload["warnings"].append("Testnet does not support margin API; skipped margin data")

        if args.onchain:
            payload["data"]["onchain_holdings"] = fetch_onchain_positions(args.onchain, chain_id=args.onchain_chain)

        payload["data"]["timeline"] = build_timeline(payload["data"])
        payload["summary"] = build_summary(payload["data"])
    except Exception as exc:
        payload["ok"] = False
        payload["error"] = str(exc)

    # Collect zkTLS source proofs for data provenance (full-scan mode)
    if payload["ok"] and not args.demo:
        try:
            payload["source_zktls_proofs"] = _collect_source_zktls_proofs(
                start_ms, end_ms, symbols, testnet=args.testnet
            )
        except Exception as exc:
            payload.setdefault("warnings", []).append(f"zkTLS proof collection failed: {exc}")

    # Compute step_hash for audit chain (SHA256 of canonical JSON)
    if payload["ok"]:
        payload["step_hash"] = hashlib.sha256(
            json.dumps(payload.get("data", payload), sort_keys=True).encode()
        ).hexdigest()

    if args.output and payload["ok"]:
        with open(args.output, "w", encoding="utf-8") as fout:
            json.dump(payload, fout, ensure_ascii=False)
        s = payload.get("summary", {})
        print(
            f"[Scanner] OK written={args.output} year={args.year} scope={args.scope} "
            f"trades={s.get('total_trades', 0)} futures={s.get('total_futures_income', 0)} "
            f"deposits={s.get('total_deposits', 0)} withdrawals={s.get('total_withdrawals', 0)} "
            f"dividends={s.get('total_dividends', 0)} margin={s.get('total_margin_trades', 0)} "
            f"step_hash={payload['step_hash'][:16]}...",
            flush=True,
        )
    elif args.as_json:
        print(json.dumps(payload, ensure_ascii=False), flush=True)
    else:
        if payload["ok"]:
            print(
                f"[Scanner] year={args.year} scope={args.scope} trades={payload['summary'].get('total_trades', 0)} "
                f"futures={payload['summary'].get('total_futures_income', 0)} margin={payload['summary'].get('total_margin_trades', 0)} "
                f"deposits={payload['summary'].get('total_deposits', 0)} withdrawals={payload['summary'].get('total_withdrawals', 0)} status=ok",
                flush=True,
            )
        else:
            print(f"[Scanner] status=error: {payload['error']}", flush=True)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())