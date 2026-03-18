#!/usr/bin/env bash
# Quick deploy VeriTax to OpenClaw workspace
set -euo pipefail

WORKSPACE="${HOME}/.openclaw/workspace"
SKILLS="${WORKSPACE}/skills"
SRC="/mnt/d/VeriTax"

# Create skill dirs
for s in master-claw scanner-claw compliance-claw optimizer-claw auditor-claw; do
    mkdir -p "${SKILLS}/${s}"
done

# Copy skills
for s in master-claw scanner-claw compliance-claw optimizer-claw auditor-claw; do
    if [ -d "${SRC}/skills/${s}" ]; then
        cp -r "${SRC}/skills/${s}/"* "${SKILLS}/${s}/"
        echo "✅ ${s} deployed"
    fi
done

# Copy AGENTS.md
cp "${SRC}/AGENTS.md" "${WORKSPACE}/AGENTS.md"
echo "✅ AGENTS.md deployed"

# Copy demo files
cp "${SRC}/demo_director.py" "${WORKSPACE}/demo_director.py"
cp -r "${SRC}/demo_scenarios" "${WORKSPACE}/" 2>/dev/null || true
cp "${SRC}/demo_dataset.json" "${WORKSPACE}/" 2>/dev/null || true
echo "✅ demo files deployed"

# Copy rules if exists
if [ -d "${SRC}/rules" ]; then
    for s in master-claw scanner-claw compliance-claw optimizer-claw auditor-claw; do
        cp -r "${SRC}/rules" "${SKILLS}/${s}/" 2>/dev/null || true
    done
    echo "✅ rules deployed"
fi

echo ""
echo "📁 Deployed workspace:"
ls -la "${WORKSPACE}/AGENTS.md" "${WORKSPACE}/demo_director.py"
echo ""
echo "📁 Skills:"
ls "${SKILLS}/"
echo ""
echo "🎉 Deployment complete!"
