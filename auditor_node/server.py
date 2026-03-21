#!/usr/bin/env python3
"""Minimal Phala-attested service for VeriTax AuditorClaw.

Deploy this service inside a Phala CVM so VeriTax running outside the CVM can
request a real Intel TDX quote for a Merkle root.
"""

import asyncio
import hashlib
import json
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

try:
    from dstack_sdk import AsyncDstackClient
except Exception:
    AsyncDstackClient = None

APP_AUTH_TOKEN = os.getenv("VERITAX_TEE_AUTH_TOKEN", "").strip()
TEE_AVAILABLE = os.path.exists("/var/run/dstack.sock")
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
ZKFETCH_BRIDGE = WORKSPACE_ROOT / "skills" / "auditor-claw" / "zkfetch_bridge.js"

# In-memory job store for async zkfetch
_jobs: dict[str, dict] = {}

app = FastAPI(
    title="VeriTax Auditor Node",
    description="Remote attestation service for VeriTax running on Phala CVM",
    version="1.0.0",
)


class AttestRequest(BaseModel):
    merkle_root: str = Field(..., description="Hex Merkle root to bind into report_data")


class AttestResponse(BaseModel):
    type: str
    report_data: str
    quote: str | None = None
    event_log: str | None = None
    note: str


class ZkFetchRequest(BaseModel):
    url: str
    method: str = "GET"
    headers: dict = Field(default_factory=dict)


class ZkFetchResponse(BaseModel):
    type: str
    response_body: str | None = None
    note: str | None = None
    hash: str | None = None
    proof: dict | None = None
    request: dict | None = None


def _check_auth(auth_header: str | None) -> None:
    if not APP_AUTH_TOKEN:
        return
    if auth_header != f"Bearer {APP_AUTH_TOKEN}":
        raise HTTPException(status_code=401, detail="Invalid attestation token")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "tee": TEE_AVAILABLE,
        "auth_enabled": bool(APP_AUTH_TOKEN),
    }


@app.post("/attest", response_model=AttestResponse)
async def attest(payload: AttestRequest, authorization: str | None = Header(default=None)):
    _check_auth(authorization)

    if len(payload.merkle_root) != 64:
        raise HTTPException(status_code=400, detail="merkle_root must be 64 hex chars")

    if AsyncDstackClient is None:
        raise HTTPException(status_code=500, detail="dstack_sdk not available")

    report_data = hashlib.sha256(payload.merkle_root.encode()).hexdigest()

    try:
        client = AsyncDstackClient()
        response = await asyncio.wait_for(client.get_quote(bytes.fromhex(report_data)), timeout=15)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to obtain TDX quote: {exc}") from exc

    return AttestResponse(
        type="intel_tdx",
        report_data=report_data,
        quote=response.quote if response else None,
        event_log=getattr(response, "event_log", None) if response else None,
        note="Real Intel TDX attestation from Phala Cloud CVM",
    )


@app.post("/zkfetch", status_code=202)
async def zkfetch(payload: ZkFetchRequest, authorization: str | None = Header(default=None)):
    _check_auth(authorization)

    if not ZKFETCH_BRIDGE.exists():
        raise HTTPException(status_code=500, detail="zkfetch_bridge.js not found")

    job_id = uuid.uuid4().hex[:12]
    _jobs[job_id] = {"status": "pending"}
    asyncio.create_task(_run_zkfetch_background(job_id, payload))

    return {"job_id": job_id, "status": "pending"}


@app.get("/zkfetch/{job_id}")
async def zkfetch_status(job_id: str, authorization: str | None = Header(default=None)):
    _check_auth(authorization)

    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    resp = {"job_id": job_id, "status": job["status"]}
    if job.get("result"):
        resp["result"] = job["result"]
    if job.get("error"):
        resp["error"] = job["error"]
    # Clean up completed/failed jobs after retrieval (memory management)
    if job["status"] in ("completed", "failed"):
        _jobs.pop(job_id, None)
    return resp


async def _run_zkfetch_background(job_id: str, payload: ZkFetchRequest):
    """Background task: run zkfetch subprocess and store result."""
    command = ["node", "--max-old-space-size=512", str(ZKFETCH_BRIDGE), payload.url]
    if payload.method:
        command.extend(["--method", payload.method.upper()])
    if payload.headers:
        command.extend(["--headers-json", json.dumps(payload.headers, separators=(",", ":"))])

    try:
        proc = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(WORKSPACE_ROOT),
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=180)
        stdout = (stdout_bytes or b"").decode().strip()
        stderr = (stderr_bytes or b"").decode().strip()
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        _jobs[job_id] = {"status": "failed", "error": "zkFetch timed out after 180s"}
        return
    except Exception as exc:
        _jobs[job_id] = {"status": "failed", "error": f"zkFetch subprocess failed: {exc}"}
        return

    if proc.returncode != 0 or not stdout:
        _jobs[job_id] = {"status": "failed", "error": f"zkFetch failed: {(stderr or 'empty output')[:400]}"}
        return

    try:
        _jobs[job_id] = {"status": "completed", "result": json.loads(stdout)}
    except Exception as exc:
        _jobs[job_id] = {"status": "failed", "error": f"Invalid zkFetch response: {exc}"}


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("VERITAX_AUDITOR_PORT", "8002"))
    uvicorn.run(app, host="0.0.0.0", port=port)