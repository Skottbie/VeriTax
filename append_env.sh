#!/usr/bin/env bash
set -euo pipefail
ENV_FILE="$HOME/.openclaw/workspace/.env"

has_setting() {
    grep -Eq "^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=" "$ENV_FILE" 2>/dev/null
}

# Supply credential values in the environment before running this script.
credential_names=(
    BINANCE_API_KEY
    BINANCE_SECRET_KEY
    BINANCE_TESTNET_API_KEY
    BINANCE_TESTNET_SECRET_KEY
    RECLAIM_APP_ID
    RECLAIM_APP_SECRET
    PINATA_JWT
)
entries=()
for key in "${credential_names[@]}"; do
    value=${!key-}
    if [[ -z "$value" ]] || has_setting "$key"; then
        continue
    fi
    if [[ "$value" == *$'\n'* || "$value" == *$'\r'* ]]; then
        printf '%s must be a single line\n' "$key" >&2
        exit 1
    fi
    entries+=("$key=$value")
done

if (( ${#entries[@]} == 0 )); then
    echo "No new VeriTax credentials to append to $ENV_FILE"
    exit 0
fi
if ! has_setting USE_TESTNET; then
    entries+=("USE_TESTNET=false")
fi
if ! has_setting PINATA_GATEWAY; then
    gateway=scarlet-decent-swallow-425.mypinata.cloud
    entries+=("PINATA_GATEWAY=$gateway")
fi

umask 077
{
    printf '\n# VeriTax 1.0 environment variables\n'
    printf '%s\n' "${entries[@]}"
} >> "$ENV_FILE"
echo "VeriTax env vars appended to $ENV_FILE"
