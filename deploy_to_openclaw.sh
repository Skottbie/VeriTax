#!/usr/bin/env bash
# deploy_to_openclaw.sh — Deploy VeriTax skills to OpenClaw workspace
# Usage: bash deploy_to_openclaw.sh [--refresh]
#
# This script:
# 1. Copies VeriTax skills to ~/.openclaw/workspace/skills/
# 2. Copies AGENTS.md routing rules
# 3. Installs Binance Skills Hub (if not already present)
# 4. Optionally refreshes OpenClaw Gateway

set -euo pipefail

# Ensure common global npm/pnpm bin dirs are on PATH (WSL non-interactive shells may miss these)
for BIN_DIR in "${HOME}/.local/share/pnpm" "${HOME}/.npm-global/bin" "${HOME}/.local/bin"; do
    if [ -d "${BIN_DIR}" ]; then
        case ":${PATH}:" in
            *":${BIN_DIR}:"*) : ;;
            *) PATH="${PATH}:${BIN_DIR}" ;;
        esac
    fi
done
export PATH

# --- Configuration ---
OPENCLAW_WORKSPACE="${HOME}/.openclaw/workspace"
OPENCLAW_SKILLS="${OPENCLAW_WORKSPACE}/skills"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║        VeriTax 1.0 — OpenClaw Deployment            ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════════════════╝${NC}"
echo ""

# --- Step 1: Verify OpenClaw installation ---
echo -e "${YELLOW}[Step 1] Checking OpenClaw installation...${NC}"
if command -v openclaw &> /dev/null; then
    OPENCLAW_VERSION=$(openclaw --version 2>/dev/null || echo "unknown")
    echo -e "${GREEN}  ✅ OpenClaw found: ${OPENCLAW_VERSION}${NC}"
else
    echo -e "${RED}  ❌ OpenClaw not found. Install with:${NC}"
    echo -e "${RED}     npm install -g openclaw@latest${NC}"
    echo -e "${RED}     openclaw onboard --install-daemon${NC}"
    exit 1
fi

# --- Step 2: Create skill directories ---
echo -e "${YELLOW}[Step 2] Creating skill directories...${NC}"

VERITAX_SKILLS=(
    "master-claw"
    "scanner-claw"
    "compliance-claw"
    "optimizer-claw"
    "auditor-claw"
)

for skill in "${VERITAX_SKILLS[@]}"; do
    mkdir -p "${OPENCLAW_SKILLS}/${skill}"
    echo -e "  📁 ${OPENCLAW_SKILLS}/${skill}"
done

# --- Step 3: Copy VeriTax skills ---
echo -e "${YELLOW}[Step 3] Deploying VeriTax skills...${NC}"

for skill in "${VERITAX_SKILLS[@]}"; do
    if [ -d "${SCRIPT_DIR}/skills/${skill}" ]; then
        cp -r "${SCRIPT_DIR}/skills/${skill}/"* "${OPENCLAW_SKILLS}/${skill}/"
        echo -e "${GREEN}  ✅ ${skill} deployed${NC}"
    else
        echo -e "${RED}  ⚠️  ${skill} directory not found, skipping${NC}"
    fi
done

# --- Step 3.5: Copy root-level files (demo_director, demo_dataset, demo_scenarios) ---
echo -e "${YELLOW}[Step 3.5] Deploying root-level files...${NC}"

ROOT_FILES=("demo_director.py" "demo_dataset.json" "openclaw.json" "manage_demo_cron.sh" "emergency_stop.sh")
for f in "${ROOT_FILES[@]}"; do
    if [ -f "${SCRIPT_DIR}/${f}" ]; then
        cp "${SCRIPT_DIR}/${f}" "${OPENCLAW_WORKSPACE}/"
        echo -e "${GREEN}  ✅ ${f} deployed${NC}"
    fi
done

if [ -d "${SCRIPT_DIR}/demo_scenarios" ]; then
    cp -r "${SCRIPT_DIR}/demo_scenarios" "${OPENCLAW_WORKSPACE}/"
    echo -e "${GREEN}  ✅ demo_scenarios/ deployed${NC}"
fi

if [ -f "${OPENCLAW_WORKSPACE}/manage_demo_cron.sh" ]; then
    chmod +x "${OPENCLAW_WORKSPACE}/manage_demo_cron.sh"
fi

if [ -f "${OPENCLAW_WORKSPACE}/emergency_stop.sh" ]; then
    chmod +x "${OPENCLAW_WORKSPACE}/emergency_stop.sh"
fi

# --- Step 3.7: Install Node.js dependencies (zkFetch, merkletreejs, pinata) ---
echo -e "${YELLOW}[Step 3.7] Installing Node.js dependencies...${NC}"
if [ -f "${SCRIPT_DIR}/package.json" ]; then
    cp "${SCRIPT_DIR}/package.json" "${OPENCLAW_WORKSPACE}/package.json"
    (cd "${OPENCLAW_WORKSPACE}" && npm install --production 2>/dev/null) && \
        echo -e "${GREEN}  ✅ npm dependencies installed${NC}" || \
        echo -e "${RED}  ⚠️  npm install failed (check Node.js/network)${NC}"
else
    echo -e "${RED}  ⚠️  package.json not found, skipping npm install${NC}"
fi

# --- Step 4: Copy tax rule files ---
echo -e "${YELLOW}[Step 4] Deploying tax rule files...${NC}"
if [ -d "${SCRIPT_DIR}/rules" ]; then
    for skill in "${VERITAX_SKILLS[@]}"; do
        cp -r "${SCRIPT_DIR}/rules" "${OPENCLAW_SKILLS}/${skill}/" 2>/dev/null || true
    done
    echo -e "${GREEN}  ✅ Tax rules copied to skill directories${NC}"
fi

# --- Step 5: Copy AGENTS.md ---
echo -e "${YELLOW}[Step 5] Deploying AGENTS.md routing rules...${NC}"
if [ -f "${OPENCLAW_WORKSPACE}/AGENTS.md" ]; then
    echo -e "${YELLOW}  ⚠️  AGENTS.md already exists, merging VeriTax rules...${NC}"
    # Check if VeriTax section already exists
    if grep -q "VeriTax" "${OPENCLAW_WORKSPACE}/AGENTS.md" 2>/dev/null; then
        echo -e "${GREEN}  ✅ VeriTax routing rules already present${NC}"
    else
        echo -e "${YELLOW}  📝 Appending VeriTax routing rules to existing AGENTS.md${NC}"
        echo "" >> "${OPENCLAW_WORKSPACE}/AGENTS.md"
        cat "${SCRIPT_DIR}/AGENTS.md" >> "${OPENCLAW_WORKSPACE}/AGENTS.md"
        echo -e "${GREEN}  ✅ VeriTax routing rules appended${NC}"
    fi
else
    cp "${SCRIPT_DIR}/AGENTS.md" "${OPENCLAW_WORKSPACE}/AGENTS.md"
    echo -e "${GREEN}  ✅ AGENTS.md deployed${NC}"
fi

# --- Step 6: Install Binance Skills Hub ---
echo -e "${YELLOW}[Step 6] Checking Binance Skills Hub...${NC}"
if [ -d "${OPENCLAW_SKILLS}/assets" ] && [ -d "${OPENCLAW_SKILLS}/spot" ]; then
    echo -e "${GREEN}  ✅ Binance Skills already installed${NC}"
else
    echo -e "${YELLOW}  📥 Installing Binance Skills Hub...${NC}"
    npx skills add https://github.com/binance/binance-skills-hub 2>/dev/null || {
        echo -e "${RED}  ⚠️  Binance Skills Hub install failed (check network)${NC}"
    }
fi

# --- Step 6.5: Deploy veritax-demo plugin ---
echo -e "${YELLOW}[Step 6.5] Deploying veritax-demo plugin...${NC}"
PLUGIN_SRC="${SCRIPT_DIR}/extensions/veritax-demo"
PLUGIN_DST="${HOME}/.openclaw/extensions/veritax-demo"
if [ -d "${PLUGIN_SRC}" ]; then
    mkdir -p "${PLUGIN_DST}"
    cp "${PLUGIN_SRC}/openclaw.plugin.json" "${PLUGIN_DST}/"
    cp "${PLUGIN_SRC}/index.ts" "${PLUGIN_DST}/"
    echo -e "${GREEN}  ✅ veritax-demo plugin deployed to ${PLUGIN_DST}${NC}"
else
    echo -e "${RED}  ⚠️  veritax-demo plugin source not found, skipping${NC}"
fi

# --- Step 7: Refresh Gateway (optional) ---
if [[ "${1:-}" == "--refresh" ]]; then
    echo -e "${YELLOW}[Step 7] Refreshing OpenClaw Gateway...${NC}"
    openclaw skills refresh 2>/dev/null || true
    echo -e "${GREEN}  ✅ Gateway refreshed${NC}"
else
    echo -e "${YELLOW}[Step 7] Skipping Gateway refresh (use --refresh to enable)${NC}"
fi

echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  VeriTax deployment complete!                       ║${NC}"
echo -e "${GREEN}║  Start Gateway: openclaw gateway --port 18789       ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════════╝${NC}"
