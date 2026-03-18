# VeriTax Phala Auditor Deployment

## Root Cause

Phala `deploy` with the current [docker-compose.phala-auditor.yml](docker-compose.phala-auditor.yml) only uploads the compose spec.
It does not automatically upload the local Docker build context, so the remote CVM fails with:

`resolve: lstat /dstack/auditor_node: no such file or directory`

That means the `auditor_node/` and `skills/` folders are missing on the CVM, and the image build never starts.

## Recommended Deployment Path

1. If the CVM cannot build from local source during `phala deploy`, temporarily bootstrap it with [docker-compose.phala-bootstrap.yml](docker-compose.phala-bootstrap.yml).
2. Copy the VeriTax auditor sources into `/dstack/persistent`.
3. Update the managed CVM compose to [docker-compose.phala-auditor.managed.yml](docker-compose.phala-auditor.managed.yml).
4. This managed compose builds from `/dstack/persistent`, so future restarts do not require another bootstrap phase.
5. Verify:
   1. `https://<app-id>-8002.<gateway>/health`
   2. `POST /attest`
   3. `POST /zkfetch`

## Important Runtime Notes

1. For real scanner proofs, disable demo mode in `.env`:
   `VERITAX_DEMO=0`
2. Keep the root compose file using `env_file: .env` so the container gets Reclaim and Pinata credentials.
3. Use `/dstack/persistent` for all copied source and build artifacts. The root filesystem is read-only.
4. Mount `/var/run/dstack.sock:/var/run/dstack.sock` so `dstack-sdk` can obtain a real Intel TDX quote.

## Minimal Files Needed On The CVM

Copy these paths into `/dstack/persistent`:

1. `auditor_node/`
2. `skills/`
3. `requirements.txt`
4. `package.json`
5. `docker-compose.phala-auditor.yml`
6. `.env`

## Verification Targets

Healthy deployment should return:

1. `/health` -> `{"status":"ok","tee":true,...}`
2. `/attest` -> `type=intel_tdx` with a non-empty quote
3. `/zkfetch` -> `type=reclaim_zkfetch`, not `sha256_mock`