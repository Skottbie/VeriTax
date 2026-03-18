#!/usr/bin/env python3
"""Full E2E pipeline test: Scanner → Compliance → Optimizer → Auditor."""
import json
import hashlib
import subprocess
import sys

PY = sys.executable

print("=== Step 1: Scanner (demo) ===")
with open("demo_dataset.json", "r", encoding="utf-8") as f:
    scanner_out = json.load(f)
scan_hash = hashlib.sha256(json.dumps(scanner_out["data"], sort_keys=True).encode()).hexdigest()
print(f"  scan_hash={scan_hash[:16]}...")

print("=== Step 2: Compliance (Japan) ===")
r = subprocess.run(
    [PY, "skills/compliance-claw/compliance.py", "--dataset", "demo_dataset.json", "--jurisdiction", "japan", "--json"],
    capture_output=True, text=True,
)
comp_out = json.loads(r.stdout)
comp_hash = hashlib.sha256(r.stdout.encode()).hexdigest()
tax = comp_out["tax"]["estimated_tax"]
print(f"  estimated_tax={tax} JPY")
print(f"  comp_hash={comp_hash[:16]}...")

print("=== Step 3: Optimizer (Japan) ===")
r2 = subprocess.run(
    [PY, "skills/optimizer-claw/optimizer.py", "--dataset", "demo_dataset.json", "--jurisdiction", "japan", "--threshold", "50", "--json"],
    capture_output=True, text=True,
)
opt_out = json.loads(r2.stdout)
opt_hash = hashlib.sha256(r2.stdout.encode()).hexdigest()
losses = opt_out.get("losses", [])
print(f"  TLH candidates={len(losses)}")
for loss in losses:
    print(f"    {loss['asset']}: PnL={loss['unrealized_pnl']} ({loss['pnl_pct']})")
print(f"  opt_hash={opt_hash[:16]}...")

print("=== Step 4: Auditor (real IPFS) ===")
r3 = subprocess.run(
    [PY, "skills/auditor-claw/auditor.py", "--scan-hash", scan_hash, "--compliance-hash", comp_hash, "--optimizer-hash", opt_hash, "--json"],
    capture_output=True, text=True,
)
audit_out = json.loads(r3.stdout)
print(f"  merkle_root={audit_out['merkle_root'][:16]}...")
print(f"  tee_type={audit_out['tee_attestation']['type']}")
cid = audit_out["ipfs"]["cid"]
is_mock = audit_out["ipfs"]["is_mock"]
print(f"  ipfs_cid={cid}")
print(f"  ipfs_is_mock={is_mock}")

print("\n=== PIPELINE COMPLETE ===")
if not is_mock:
    gw = "scarlet-decent-swallow-425.mypinata.cloud"
    print(f"  View on IPFS: https://{gw}/ipfs/{cid}")
