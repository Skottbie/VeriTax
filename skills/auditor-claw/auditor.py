#!/usr/bin/env python3
"""AuditorClaw — Verifiable Audit Trail for VeriTax.

Builds Merkle tree from step hashes, generates TEE attestation,
and uploads ProofBundle to IPFS.

Usage:
    python auditor.py --scan-hash <hash> --compliance-hash <hash> [--optimizer-hash <hash>] [--json]
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
import requests

from merkle_utils import build_merkle_tree, get_proof, verify_proof
from ipfs_utils import upload_json_to_ipfs


def main() -> int:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    parser = argparse.ArgumentParser(description="AuditorClaw — Verifiable Audit Trail")
    parser.add_argument("--scan-hash", required=True, help="SHA256 of ScannerClaw output")
    parser.add_argument("--compliance-hash", required=True, help="SHA256 of ComplianceClaw output")
    parser.add_argument("--optimizer-hash", default=None, help="SHA256 of OptimizerClaw output (optional)")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    # Step 1: Collect leaves
    leaves = [args.scan_hash, args.compliance_hash]
    step_names = ["scanner", "compliance"]
    if args.optimizer_hash:
        leaves.append(args.optimizer_hash)
        step_names.append("optimizer")

    # Step 2: Build Merkle tree
    tree = build_merkle_tree(leaves)
    merkle_root = tree["root"]

    # Step 3: Generate TEE attestation
    tee = _generate_tee_attestation(merkle_root)

    # Step 4: Upload to IPFS
    proof_bundle = {
        "version": "veritax-1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "steps": dict(zip(step_names, leaves)),
        "merkle_root": merkle_root,
        "merkle_tree": {
            "leaves": tree["leaves"],
            "layer_count": len(tree["layers"]),
        },
        "tee_attestation": tee,
    }

    ipfs_result = upload_json_to_ipfs(proof_bundle, name="veritax-audit-trail")
    proof_bundle["ipfs"] = ipfs_result

    # Output
    if args.as_json:
        print(json.dumps(proof_bundle, indent=2, ensure_ascii=False))
    else:
        print("\n[Auditor] ═══ VeriTax Audit Trail ═══")
        print(f"  Steps: {', '.join(step_names)}")
        print(f"  Merkle Root: {merkle_root}")
        tee_type = tee.get("type", "unknown")
        tee_icon = "🔐" if tee_type == "intel_tdx" else "🟡"
        print(f"  TEE: {tee_icon} {tee_type}")
        ipfs_icon = "📌" if not ipfs_result.get("is_mock") else "🟡"
        print(f"  IPFS: {ipfs_icon} CID={ipfs_result.get('cid', 'N/A')}")
        print(f"  Timestamp: {proof_bundle['timestamp']}")
        print(f"\n  {ipfs_result.get('note', '')}")

    return 0


def _generate_tee_attestation(merkle_root: str) -> dict:
    """Generate TEE attestation binding merkle_root to TDX Quote.

    Preference order:
      1. Remote Phala-attested service via VERITAX_TEE_ENDPOINT
      2. Local dstack socket (when running inside a CVM)
      3. Mock fallback
    """
    import hashlib
    report_data = hashlib.sha256(merkle_root.encode()).hexdigest()

    remote_endpoint = os.getenv("VERITAX_TEE_ENDPOINT", "").strip()
    if remote_endpoint:
        remote_result = _generate_remote_tee_attestation(remote_endpoint, merkle_root, report_data)
        if remote_result:
            return remote_result

    try:
        from dstack_sdk import AsyncDstackClient

        async def _get_quote():
            client = AsyncDstackClient()
            report_bytes = bytes.fromhex(report_data)
            resp = await client.get_quote(report_bytes)
            return resp

        resp = asyncio.run(_get_quote())
        return {
            "type": "intel_tdx",
            "report_data": report_data,
            "quote": resp.quote if resp else None,
            "event_log": getattr(resp, "event_log", None) if resp else None,
            "note": "Real Intel TDX attestation from Phala Cloud CVM.",
        }
    except Exception as e:
        return {
            "type": "mock_tdx",
            "report_data": report_data,
            "quote": None,
            "note": f"Deploy to Phala Cloud CVM for real TDX attestation. ({e})",
        }
def _generate_remote_tee_attestation(endpoint: str, merkle_root: str, report_data: str) -> dict | None:
    endpoint = endpoint.rstrip("/")
    token = os.getenv("VERITAX_TEE_AUTH_TOKEN", "").strip()
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.post(
            f"{endpoint}/attest",
            json={"merkle_root": merkle_root},
            headers=headers,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        data.setdefault("report_data", report_data)
        return data
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
