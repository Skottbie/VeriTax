#!/usr/bin/env bash
set -euo pipefail
DEST="$HOME/.openclaw/workspace/skills"
SRC="/mnt/d/VeriTax/skills"
for s in master-claw scanner-claw compliance-claw optimizer-claw auditor-claw; do
    mkdir -p "$DEST/$s"
    cp -r "$SRC/$s/"* "$DEST/$s/"
    echo "OK $s"
done
echo "All VeriTax skills deployed."

# Install Binance Skills Hub (if not already present)
if [ ! -d "$DEST/assets" ] || [ ! -d "$DEST/spot" ]; then
    echo "Installing Binance Skills Hub..."
    npx skills add https://github.com/binance/binance-skills-hub 2>/dev/null || {
        echo "⚠ Binance Skills Hub install failed (check network/Node.js 22+)"
    }
else
    echo "Binance Skills Hub already installed."
fi
