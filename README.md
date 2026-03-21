<p align="center">
  <img src="VeriTax.jpg" alt="VeriTax" width="200"/>
</p>

<h1 align="center">VeriTax</h1>

<p align="center">
  <strong>Verifiable Crypto Tax OS for Global Binance Users</strong><br/>
  Built with OpenClaw, Binance Skills, zkTLS, and Intel TDX-backed confidential execution
</p>

<p align="center">
  <a href="#judges-fast-path">Judges Fast Path</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#demo-runbook">Demo Runbook</a> •
  <a href="#continuous-mode-demo-case">Continuous Demo Case</a> •
  <a href="#reproducibility">Reproducibility</a> •
  <a href="#architecture-entry">Architecture Entry</a> •
  <a href="docs/public/PRODUCT_POSITIONING.md">Product Positioning</a> •
  <a href="docs/public/VERIFIABLE_ARCHITECTURE.md">Verifiable Architecture</a> •
  <a href="docs/public/RESEARCH_VALIDATION_APPENDIX.md">Research Validation</a> •
  <a href="docs/public/ENGINEERING_POSTMORTEMS.md">Engineering Postmortems</a>
</p>

---

## What Is VeriTax?

VeriTax is a crypto tax operations system for (Chinese-speaking) Global Binance users facing growing cross-border reporting pressure under CARF, CRS, and jurisdiction-specific crypto tax rules.

It combines four layers into one workflow:

1. Accounting: reconstruct exchange and wallet activity into a usable tax ledger.
2. Compliance: run jurisdiction-aware rule logic for reporting and tax estimation.
3. Optimization: identify compliant tax-saving opportunities where local rules allow them.
4. Verification: attach cryptographic evidence for data provenance and execution integrity.

The project is built around a practical constraint: tax workflows are not just a chat problem. Users need a durable ledger, clear rule boundaries, and auditable evidence they can hand to an advisor or keep for future reporting.

CARF-related reporting is no longer only future policy. DAC8 took effect across 27 EU member states on January 1, 2026. The first CASP reports will be submitted to tax authorities in 2027.

## Judges Fast Path

If you only have 3-5 minutes, review in this order:

1. Product scope and market problem: [docs/public/PRODUCT_POSITIONING.md](docs/public/PRODUCT_POSITIONING.md)
2. System and trust layers: [docs/public/VERIFIABLE_ARCHITECTURE.md](docs/public/VERIFIABLE_ARCHITECTURE.md)
3. Research evidence trail: [docs/public/RESEARCH_VALIDATION_APPENDIX.md](docs/public/RESEARCH_VALIDATION_APPENDIX.md)
4. Engineering hardening record: [docs/public/ENGINEERING_POSTMORTEMS.md](docs/public/ENGINEERING_POSTMORTEMS.md)
5. Focused model-behavior memo: [RESEARCH_FLASH_4OPTIONS_BUG.md](RESEARCH_FLASH_4OPTIONS_BUG.md)

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 20+
- OpenClaw CLI installed and authenticated
- Binance API keys (read-only for scan; trading permission only if execution is required)

### Environment Setup

1. Create runtime env file from template:

```bash
cp .env.example .env
```

2. Install Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. Install Node dependencies:

```bash
npm install
```

### Deploy Skills To OpenClaw Workspace

```bash
bash deploy_to_openclaw.sh --refresh
```

### Start Gateway

```bash
bash start_gw.sh
```

## Demo Runbook

### Local Full Demo (CLI)

```bash
npm run demo
```

Equivalent command:

```bash
python demo_director.py --full-auto
```

### Scene-By-Scene Debug Demo

```bash
python demo_director.py --scene scan0
python demo_director.py --scene cm-daily --jurisdiction japan
python demo_director.py --scene archive
```

### Cron-Driven Continuous Mode

```bash
bash setup_cron.sh
openclaw cron list
```

## Continuous Mode Demo Case

This section packages a real Telegram demo conversation into a judge-friendly script.

### Narrative Goal

Show one complete operational loop in under 5 minutes:

1. Baseline compliance + monitoring readiness.
2. Multi-day incremental monitoring (time-compressed).
3. Triggered TLH decision and execution.
4. Quarterly archive with cryptographic audit outputs.

### Live Interaction Script (Detailed)

<details>
<summary><strong>Click to expand full Continuous Mode interaction script (2026-03-18, Telegram)</strong></summary>

**`[02:04] User:`** 开始demo  
**`[02:04] VeriTax:`** 🦞 Demo 数据已就绪。请选择服务类型：A/B  
**`[02:09] User:`** B

**`[02:10] VeriTax:`** 输出合规基线与监控参数检查（JP 辖区、阈值、风险提示）。  
**`[02:10] VeriTax:`** 基线可信哈希：  
`054ef14fbb054a1bdd1055bbf5db9612be0773d147a802a845d17188d850708a`

**`[02:10] VeriTax:`** 📅 Day 1（增量 +4，all_clear）  
持仓快照（Top-5 by cost）：  
- BTC: 0.5489775 (成本 3,871,224 JPY)  
- ETH: 7 (成本 2,417,248 JPY)  
- BNB: 19.98 (成本 985,490 JPY)  
- SOL: 30 (成本 691,778 JPY)  
- MATIC: 2000 (成本 286,253 JPY)  
税务快照：累计已实现收益 619,159 JPY | 预估税额 104,508 JPY  
`d3fb7cb83a7eef43ce7fbb0b9ae89537cccb4d46c5b9a0997bb3a34f9988929e`

**`[02:11] VeriTax:`** 📅 Day 2（增量 +4，all_clear）  
持仓快照（Top-5 by cost）：  
- BTC: 0.5489775 (成本 3,871,224 JPY)  
- ETH: 8.5 (成本 2,906,264 JPY)  
- BNB: 19.98 (成本 985,490 JPY)  
- SOL: 30 (成本 691,778 JPY)  
- AVAX: 100 (成本 604,312 JPY)  
税务快照：累计已实现收益 619,159 JPY | 预估税额 104,495 JPY  
`eee7b916521153133395f50bbeb9b58b3cae83d95474524d464ae61a26f745c6`

**`[02:13] VeriTax:`** 📅 Day 3（增量 +1，triggered 3 assets）  
持仓快照（Top-5 by cost）：  
- BTC: 0.5489775 (成本 3,871,224 JPY)  
- ETH: 8.5 (成本 2,906,264 JPY)  
- BNB: 21.978 (成本 1,182,588 JPY)  
- SOL: 30 (成本 691,778 JPY)  
- AVAX: 100 (成本 604,312 JPY)  
税务快照：累计已实现收益 619,159 JPY | 预估税额 104,495 JPY  
`54f0dbb418feb3bd79f2a9385daec10cba328525410a587017c7e2462dd09b39`

**`[02:13] VeriTax:`** 📉 TLH 分析（总可收割亏损 -7459.11250 USD，预估节税 4173.00 USD）  
`19a88bdfa979c453441a488834a11a5ef4ad318ac1a67d097ad26a6246ffa5c8`

**`[02:13] User:`** 执行

**`[02:14] VeriTax:`** ⚡ TLH 执行完成：  
- ETH -> USDT  
- MATIC -> AAVE  
- AVAX -> JOE  
- SOL -> JitoSOL  
执行阶段可信哈希：  
`28e529bd494e55aa77a75803e31e41852f4010b9e643b965b6bbd3fa360f71d0`

**`[02:15] VeriTax:`** 📅 Day 4（增量 +2，all_clear）  
持仓快照（Top-5 by cost）：  
- BTC: 0.5489775 (成本 3,871,224 JPY)  
- USDT: 13,770 (成本 2,188,742 JPY)  
- BNB: 23.978 (成本 1,368,652 JPY)  
- AAVE: 38.26 (成本 559,711 JPY)  
- JITOSOL: 30 (成本 548,378 JPY)  
税务快照：累计已实现收益 -566,467 JPY | 预估税额 0 JPY  
`77156fcb831e43c83174bc43503d43b64dd42ec751db68dca244b41b6c6faeae`

**`[02:16] VeriTax:`** 📅 Day 5（增量 +2，all_clear）  
持仓快照（Top-5 by cost）：  
- BTC: 0.5489775 (成本 3,871,224 JPY)  
- USDT: 13,770 (成本 2,188,742 JPY)  
- BNB: 25.978 (成本 1,557,898 JPY)  
- AAVE: 38.26 (成本 559,711 JPY)  
- JITOSOL: 30 (成本 548,378 JPY)  
税务快照：累计已实现收益 -566,467 JPY | 预估税额 0 JPY  
`74ffef650e3c4ce599db6d682c6dd93d5fa06502f3d9f295278fe68df1882227`

**`[02:16] VeriTax:`** 🗂️ 季度归档：  
- Merkle Root:  
`492bc33d28a8100776a4bfd61e59914a8b8a8b6a6e3703d428be6eddab063416`  
- IPFS CID:  
`QmPbYQMpWHtu5HhfDdEXDHWJRdnYqkSAiqfXDcBdJoC2g3`  
- Proof 文件：`/tmp/veritax-demo/2026/Q1/proof_Q1_2026.json`

**`[02:16] VeriTax:`** ✅ Demo 完成（扫描 -> 合规 -> 监控 -> TLH -> 归档）

**Verifiable archive link:**  
https://ipfs.io/ipfs/QmPbYQMpWHtu5HhfDdEXDHWJRdnYqkSAiqfXDcBdJoC2g3

### Complete Trusted Hash Timeline

1. Baseline hash: `054ef14fbb054a1bdd1055bbf5db9612be0773d147a802a845d17188d850708a`
2. Day 1 hash: `d3fb7cb83a7eef43ce7fbb0b9ae89537cccb4d46c5b9a0997bb3a34f9988929e`
3. Day 2 hash: `eee7b916521153133395f50bbeb9b58b3cae83d95474524d464ae61a26f745c6`
4. Day 3 hash: `54f0dbb418feb3bd79f2a9385daec10cba328525410a587017c7e2462dd09b39`
5. TLH analyze hash: `19a88bdfa979c453441a488834a11a5ef4ad318ac1a67d097ad26a6246ffa5c8`
6. TLH execute hash: `28e529bd494e55aa77a75803e31e41852f4010b9e643b965b6bbd3fa360f71d0`
7. Day 4 hash: `77156fcb831e43c83174bc43503d43b64dd42ec751db68dca244b41b6c6faeae`
8. Day 5 hash: `74ffef650e3c4ce599db6d682c6dd93d5fa06502f3d9f295278fe68df1882227`
9. Archive Merkle Root: `492bc33d28a8100776a4bfd61e59914a8b8a8b6a6e3703d428be6eddab063416`

</details>

### Clarifications / 易混淆点说明

1. 持仓快照默认只展示成本前五名资产（Top-5 by cost basis），并非完整持仓清单。  
Holdings snapshots intentionally show top-5 positions by cost basis, not the full portfolio.
2. 本 Demo 为时间压缩演示：通过预置数据快速展示扫描 -> 合规 -> TLH -> 归档闭环。  
This demo is time-compressed with preloaded inputs to demonstrate the end-to-end loop quickly.
3. Demo 数据是“输入数据可控”，但 Veri agent 的路由、执行、状态推进与工具调用行为是完整真实流程。  
Input data is controlled for reproducibility, but agent routing, execution flow, state transitions, and tool orchestration are real.
4. Day 级消息可能出现分段或文案风格差异（频道分片/模型分工导致），以 hash 与归档产物为准。  
Day-level messages may be fragmented or phrased differently due to channel/model behavior; trust hashes and archive artifacts are the source of truth.
5. TLH 建议与执行后的展示可能出现“替代标的口径差异”，执行结果应以成交回执与后续持仓快照为准。  
TLH recommendation wording and executed substitutes can differ; final execution receipts and subsequent holdings are authoritative.
6. Day 4/Day 5 中未出现 JOE 并不代表未执行 AVAX -> JOE；它因 Top-5 展示阈值被折叠。  
JOE not appearing in Day 4/Day 5 does not mean AVAX -> JOE failed; it can be excluded by the Top-5 display cutoff.

## Real API Interaction Record (Taiwan)

This section records a real-user interaction with **full cryptographic proof** — 6/6 zkTLS real proofs, Intel TDX TEE attestation, Merkle hash tree, and IPFS archival. Zero mock, zero fallback.

<details>
<summary><strong>Click to expand real API interaction record with full proof chain (2026-03-21)</strong></summary>

**`[2026/3/21 15:13] Unlockrr:`** 整理我的账户近三个月的所有交易记录，出具台湾辖区的税务报告及可信证明

**`[2026/3/21 15:14] Veri:`** 📊 账户扫描摘要 (Scanner)

• 状态：完成
• 数据量：合约交易 272 笔，充值 1 笔，提现 5 笔，分红 1 笔。  
• 数据指纹 (Hash): `4dfe88ac37eaeeda`

**`[2026/3/21 15:14] Veri:`** 台湾税务合规分析 (Compliance)

• 实现盈亏：0 TWD (现货交易 0)  
• 合约盈亏 (参考)：-8.38 USD (约 -268 TWD)  
• 应纳税额估算：0 TWD  
• 税务备注：  
  - 目前台湾现货交易所得暂无明确课税规定。  
  - 合约交易建议参考"海外所得"进行申报（免税额度较高，当前盈亏无需缴税）。  
  - 质押/分红收益可能归类为"其他所得"，供您自查参考。

**`[2026/3/21 15:14] Veri:`** 🔐 链上可信证明 (Auditor)

已生成包含 zkTLS 原始凭证、Merkle 树及 Intel TDX TEE 环境签名的审计包，并同步至去中心化存储。

• **zkTLS 验证：6/6 份真实凭证已入证 (0 fallback)**  
• **TEE 环境：Intel TDX 受信执行环境 (`intel_tdx`)**  
• 审计报告 CID (IPFS): [`QmR2C6be9pgEy53AnxPpAAY5dDdazSv6zG3FaomMLEwrkA`](https://ipfs.io/ipfs/QmR2C6be9pgEy53AnxPpAAY5dDdazSv6zG3FaomMLEwrkA)

---

#### Cryptographic Proof Summary (from IPFS ProofBundle)

| Layer | Status | Evidence |
|-------|--------|----------|
| **zkTLS (Reclaim Protocol)** | ✅ 6/6 REAL | All 6 Binance API sources attested by `wss://attestor.reclaimprotocol.org`, owner `0x95c8c603...` |
| **TEE (Intel TDX)** | ✅ REAL | `type: "intel_tdx"`, TDX Quote `0x04000200810000...`, runtime `Phala Cloud CVM` |
| **Merkle Tree** | ✅ REAL | `merkle_root: "b5aaba4f83d6da1dea7d81e3e94398d09a178baf..."`, 2 leaves, SHA-256 |
| **IPFS (Pinata)** | ✅ REAL | CID resolves on ipfs.io and mypinata.cloud gateways |

#### zkTLS Source Breakdown (6/6 `reclaim_zkfetch`)

| # | Source Label | Data Retrieved |
|---|-------------|----------------|
| 1 | `deposits` | 1 SOL deposit (0.04738137 SOL, txId: `5JeLcNC...`) |
| 2 | `withdrawals` | 5 withdrawals (USDT × 3 on BSC, BNB × 2) |
| 3 | `spot_trades:ETHUSDT` | 0 trades (empty response, attested) |
| 4 | `spot_trades:BTCUSDT` | 0 trades (empty response, attested) |
| 5 | `dividends` | 1 USDT staking dividend (0.68 USDT) |
| 6 | `futures_income` | 272 REALIZED_PNL entries (SYNUSDT, ZKPUSDT, BULLAUSDT, INITUSDT, etc.) |

> All 6 sources carry Reclaim Protocol witness signatures from attestor `0x244897572368eadf65bfbc5aec98d8e5443a9072`.

</details>

## Reproducibility

To reproduce the same workspace behavior:

1. Use `.env.example` as the only env template source.
2. Keep `package-lock.json` committed.
3. Deploy skills with `deploy_to_openclaw.sh` only.
4. Use `setup_cron.sh` for cron registration instead of manual job creation.
5. Use `demo_director.py` scenes for deterministic demo replay.

## Architecture Entry

### Core Runtime

- [openclaw.json](openclaw.json): agent runtime configuration
- [AGENTS.md](AGENTS.md): intent routing and tool-calling protocol
- [skills/](skills/): master/scanner/compliance/optimizer/auditor claws
- [rules/](rules/): jurisdiction rule assets
- [schemas/](schemas/): shared payload schemas
- [auditor_node/](auditor_node/): proof-service runtime assets

### Public Technical Docs

- [docs/public/PRODUCT_POSITIONING.md](docs/public/PRODUCT_POSITIONING.md)
- [docs/public/VERIFIABLE_ARCHITECTURE.md](docs/public/VERIFIABLE_ARCHITECTURE.md)
- [docs/public/RESEARCH_VALIDATION_APPENDIX.md](docs/public/RESEARCH_VALIDATION_APPENDIX.md)
- [docs/public/ENGINEERING_POSTMORTEMS.md](docs/public/ENGINEERING_POSTMORTEMS.md)

## Why Now

Crypto tax reporting is shifting from optional cleanup to operational infrastructure.

- CARF-related reporting is already moving from policy design into enforcement rollout.
- Exchange-held records, wallet activity, and taxable income categories are becoming harder to reconcile manually.
- Chinese-speaking users across Japan, Taiwan, Australia, Canada, Singapore, and other markets face fragmented rules but weak localized tooling.

VeriTax focuses on that gap: localized tax operations, not generic portfolio analytics.

## Trust Architecture

VeriTax uses a layered trust model rather than a single claim of correctness.

| Layer | Purpose |
|------|---------|
| Binance Skills | Source exchange and account data |
| Rule Engine | Produce deterministic tax logic |
| Reclaim zkTLS | Support provenance claims for fetched data |
| Phala / Intel TDX | Support confidential execution and attestation |
| Merkle + IPFS | Package auditable execution records |

## Compliance Boundary

VeriTax is a compliance support system, not a replacement for a licensed CPA, CTA, or local tax advisor. Any user-facing tax output should be treated as operational assistance and reviewed under the user's actual jurisdictional obligations.
