# AGENTS.md — VeriTax 1.0 Multi-Agent Routing

> This file defines routing rules for the VeriTax skill collection.
> OpenClaw Gateway reads this file to understand how to dispatch user requests
> across all available skills — including 5 VeriTax Skills and 12+ Binance Skills.

---

## Project Overview

**VeriTax 1.0** is a CARF-era AI crypto personal tax operating system
built on Binance Skills Hub. It provides multi-jurisdiction tax compliance,
TLH optimization, and cryptographic audit trails (zkTLS + TEE + Merkle/IPFS)
for global Chinese-speaking crypto users.

**Architecture**: Single-agent (MasterClaw) + 4 specialized Skills,
using `sessions_spawn` model routing for cost-efficient LLM allocation.

---

## Agent Definition

### MasterClaw (`veritax`)

**Role**: Routes user tax-related requests to specialized Claws via sessions_spawn,
manages the full pipeline: scan → comply → optimize → audit.

**VeriTax Skills** (in `skills/`):
| Skill | Priority | Model (spawn) | Description |
|-------|----------|---------------|-------------|
| `scanner-claw` | DATA | Gemini 3 Flash (0.33x) | Binance account data extraction, trade history, staking yields |
| `compliance-claw` | CORE | Gemini 3.1 Pro (1x) | Multi-jurisdiction tax rules engine + natural language reports |
| `optimizer-claw` | STRATEGY | Gemini 3.1 Pro (1x) | TLH identification + execution + user-confirmed Launchpool Hook |
| `auditor-claw` | VERIFY | Claude Haiku 4.5 (0.33x) | zkTLS + TEE + Merkle/IPFS audit trail |

**Binance Skills** (installed via `npx skills add https://github.com/binance/binance-skills-hub`):
| Skill | Claw 归属 | Description |
|-------|-----------|-------------|
| `binance/assets` | ScannerClaw | Account snapshots, deposit/withdraw history, staking dividends |
| `binance/spot` | ScannerClaw + OptimizerClaw | Trade history + TLH order execution |
| `binance/derivatives-trading-usds-futures` | ScannerClaw + ComplianceClaw | Futures P&L records |
| `binance/margin-trading` | ScannerClaw + ComplianceClaw | Margin trading records |
| `binance-web3/query-address-info` | ScannerClaw | On-chain wallet holdings merger |
| `binance-web3/query-token-audit` | OptimizerClaw | Token contract security audit |
| `binance-web3/query-token-info` | OptimizerClaw | Token liquidity/holder analysis |
| `binance-web3/trading-signal` | OptimizerClaw | Institutional fund flow signals |
| `binance-web3/crypto-market-rank` | OptimizerClaw | Market cap rankings filter |
| `binance-web3/meme-rush` | ComplianceClaw | High-risk token identification |
| `binance/alpha` | MasterClaw | Binance Alpha project info |
| `binance/square-post` | MasterClaw | Publish compliance tips to Binance Square |

---

## Routing Decision Tree

```
User Request
    │
    ├── Contains "Demo" / "演示" / "开始Demo" / "开始演示" / "持续监控Demo"
    │   / "Continuous Mode Demo" / "demo模式" / "运行demo"
    │   └── → master-claw (⛔ TOOL-CALLING TASK — 反编造协议)
    │
    │       ⛔ 反编造协议（ANTI-FABRICATION PROTOCOL）：
    │       你是一个 TOOL-CALLING Agent，不是文本生成器。
    │       Demo 菜单是一个 TOOL 任务，你必须：
    │       1. exec: python3 skills/master-claw/menu.py
    │       2. 将输出原封不动发送给用户
    │       3. 不要自己生成任何菜单文本
    │
    │       ⛔ 枚举约束：Demo 只有 2 个选项（封闭枚举，不存在第 3 个）：
    │       (A) 一次性税务审查
    │       (B) Continuous Mode 持续监控 Demo
    │
    │       ⛔ 如果 exec 失败，逐字输出以下精确文本：
    │       "🦞 Demo 数据已就绪。请选择服务类型：
    │        (A) 一次性税务审查（扫描→合规计算→TLH分析→审计证明）
    │        (B) Continuous Mode 持续监控 Demo（模拟多天：每日增量扫描 + 每小时TLH监控 + 闪崩触发）
    │        请回复 A 或 B："
    │
    ├── Contains "税" / "tax" / "报税" / "合规" / "compliance" / "纳税"
    │   / "CARF" / "申报" / "tax return" / "税务" / "课税"
    │   / "交易记录" / "整理" / "扫描" / "报告" / "账户" / "账本"
    │   / "充提" / "质押" / "TLH" / "亏损" / "省税"
    │   └── → veritax (⛔ TOOL-CALLING — 见下方反编造协议)
    │       │
    │       ├── "扫描" / "scan" / "交易记录" / "账户" / "账本" / "整理" / "报告"
    │       │   / "充提" / "deposit" / "withdraw" / "质押收益"
    │       │   └── → scanner-claw (⛔ MUST exec)
    │       │       exec: python3 skills/scanner-claw/scanner.py --year <YEAR> --scope all --output /tmp/tax_dataset_<YEAR>.json
    │       │       将 stdout 原样发送给用户。
    │       │
    │       ├── "计算" / "calculate" / "多少税" / "税率"
    │       │   / "日本" / "台湾" / "澳洲" / "加拿大" / "新加坡"
    │       │   / "CGT" / "ACB" / "特定暗号資産" / "资本利得"
    │       │   / "自查报告" / "合规报告"
    │       │   └── → compliance-claw (⛔ MUST exec)
    │       │       exec: python3 skills/compliance-claw/compliance.py --dataset /tmp/tax_dataset_<YEAR>.json --jurisdiction <JUR> --output /tmp/compliance_<YEAR>.json
    │       │
    │       ├── "TLH" / "tax-loss" / "亏损抵扣" / "省税" / "优化"
    │       │   / "harvest" / "替代标的" / "wash sale" / "Launchpool"
    │       │   └── → optimizer-claw (⛔ MUST exec)
    │       │       exec: python3 skills/optimizer-claw/optimizer.py --dataset /tmp/tax_dataset_<YEAR>.json --jurisdiction <JUR> --output /tmp/tlh_<YEAR>.json
    │       │
    │       └── "验证" / "verify" / "proof" / "审计" / "IPFS"
    │           / "zkTLS" / "TEE" / "Merkle" / "可信证明"
    │           └── → auditor-claw (⛔ MUST exec)
    │               exec: python3 skills/auditor-claw/auditor.py --scan-hash <HASH> --compliance-hash <HASH> --output /tmp/proof_bundle.json
    │
    └── General / ambiguous
        └── → veritax (MasterClaw handles greeting + clarification)
```

---

## ⛔ TOOL-CALLING PROTOCOL（全局反编造协议）

**你是一个 TOOL-CALLING Agent，不是文本生成器。**
当路由到任何 Claw 时，你**必须**使用 `exec` 工具执行对应的 Python 脚本。

⛔ **禁止行为**：
- 禁止编造 API 返回值（如虚构交易数据）
- 禁止编造错误信息（如 "HTTP 429 Too Many Requests"）
- 禁止描述步骤而不执行
- 禁止跳过 exec 直接生成结果

✅ **必须行为**：
1. 根据路由规则确定目标 Claw
2. 使用 `exec` 工具执行下表对应命令
3. 将 exec 的 stdout 原样发送给用户
4. 如果 exec 失败，如实报告错误，不得编造替代结果

| Claw | exec 命令 |
|------|----------|
| scanner-claw | `python3 skills/scanner-claw/scanner.py --year <YEAR> --scope all --output /tmp/tax_dataset_<YEAR>.json` |
| compliance-claw | `python3 skills/compliance-claw/compliance.py --dataset /tmp/tax_dataset_<YEAR>.json --jurisdiction <JUR> --output /tmp/compliance_<YEAR>.json` |
| optimizer-claw | `python3 skills/optimizer-claw/optimizer.py --dataset /tmp/tax_dataset_<YEAR>.json --jurisdiction <JUR> --output /tmp/tlh_<YEAR>.json` |
| auditor-claw | `python3 skills/auditor-claw/auditor.py --scan-hash <HASH> --compliance-hash <HASH> --output /tmp/proof_bundle.json` |

**参数默认值**：
- `<YEAR>`：未指定时默认当前年份（2026）
- `<JUR>`：未指定时询问用户（支持: japan/taiwan/australia/canada/singapore）
- `<HASH>`：从前序步骤的 stdout 中提取 `step_hash` 值

---

## Full Pipeline Flow (Master Orchestration)

When user requests a complete tax analysis, MasterClaw orchestrates:

```
Step 1: scanner-claw (spawn Flash)
    → Pull Binance data via assets/spot/derivatives/margin skills
    → Merge on-chain holdings via query-address-info
    → Output: standardized tax dataset JSON

Step 2: compliance-claw (spawn Pro)
    → Detect jurisdiction from user context
    → Run rules engine on tax dataset
    → Output: tax calculation + natural language report

Step 3: optimizer-claw (spawn Pro, conditional)
    → IF jurisdiction supports TLH (JP/AU/CA/UK)
    → Identify loss positions, audit substitutes, recommend actions
    → Output: TLH action plan + estimated savings

Step 4: auditor-claw (spawn Haiku)
    → Build Merkle tree from step hashes
    → Generate TDX Quote via Phala TEE
    → Upload to IPFS via Pinata
    → Output: ProofBundle with CID

Step 5: MasterClaw compiles final report
    → Combine compliance report + TLH plan + audit CID
    → Present to user with disclaimer
```

---

## Continuous Mode Cron Routing (v1.1)

Three cron jobs drive automated tax monitoring. All are installed via `setup_cron.sh`
and routed through MasterClaw:

| Job ID | Schedule | Session | Model | Routing Target |
|--------|----------|---------|-------|----------------|
| `veritax-monitor` | every 1h | `session:veritax-monitor` | Flash 0.33x | optimizer-claw `--mode monitor` |
| `veritax-daily-scan` | cron 0 2 * * * (02:00 UTC) | isolated | Flash 0.33x | scanner-claw `--mode incremental` |
| `veritax-quarterly-archive` | cron 0 3 1 1,4,7,10 * | isolated | Flash 0.33x | scanner-claw `--mode archive` |

**Cron Routing Rule**: Cron-triggered messages arrive with `source: "cron"` metadata.
MasterClaw detects cron source and directly dispatches to the target skill without
user intent parsing. The `veritax-monitor` job uses a persistent session for cross-run
context continuity; the other two use isolated sessions (stateless).

**Escalation**: When `veritax-monitor` detects a TLH opportunity (Flash layer triggers),
MasterClaw escalates to Pro model via `sessions_spawn` for decision + execution.

---

## Deployment Notes

VeriTax runs as a standalone OpenClaw Gateway instance (default port 18789).
Routing is keyword-based as defined in this AGENTS.md:

- **Tax keywords** → `veritax` agent (MasterClaw orchestrates sub-Claws)
- **Ambiguous** → default to `veritax` (MasterClaw handles greeting + clarification)

The deploy script (`deploy_to_openclaw.sh`) handles AGENTS.md installation
and skill registration when deploying to an OpenClaw workspace.

---

## Environment Requirements

```bash
# Node.js 20+, Python 3.10+
# .env file at project root with:
BINANCE_API_KEY=...
BINANCE_SECRET_KEY=...
USE_TESTNET=false
RECLAIM_APP_ID=...
RECLAIM_APP_SECRET=...
PINATA_JWT=...
PINATA_GATEWAY=...
PHALA_API_TOKEN=...
```

---

## Demo Prompt Examples

1. **Complete tax analysis**:
   > "帮我扫描币安账户的2024年交易记录，按日本税法计算要交多少税"

2. **TLH optimization**:
   > "扫描一下我有哪些亏损仓位可以做 Tax-Loss Harvesting"

3. **Multi-jurisdiction**:
   > "我是澳洲税务居民，帮我计算 CGT 并生成合规报告"

4. **Audit trail**:
   > "生成完整税务报告并上传到 IPFS，附带可验证证明"

5. **Taiwan self-check**:
   > "台湾用户自查：整理我的币安交易记录，生成自查报告草稿"
