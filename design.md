# VeriTax — 项目设计方案

> "你的链上合规智囊团"
>
> 🦞主人，已完成扫描。您2024年在币安账户共发生4,732笔交易，平均持仓周期8.7天。检测到3笔未申报质押收益、$12,000 USDT合法亏损抵扣机会，正在生成行动计划……

## 一、核心叙事与商业逻辑

**一句话定位**：CARF 时代的 AI 加密个人税务操作系统 —— 第一个密码学可验证、多辖区适配的 Crypto Personal Tax OS。

**宏观风口**：OECD 推动的加密资产申报框架（CARF）已于 2026年1月1日在欧盟 27 国正式生效（DAC8），首批 CASP 报告将于 2027 年提交各国税务机关。台湾虚拟资产专法预计 2026 年进入立法院审议，日本交易所已在报送用户数据。"藏着掖着"的时代正在终结——当交易所信息自动交换到家门口时，主动合规是唯一合理策略。

## 二、目标市场与税务痛点

VeriTax 面向 Global Binance 用户群体，按合规刚需程度和付费意愿排列：

### 🇯🇵 日本（⭐⭐⭐ 高优先）
2025.12.26 内阁会议已批准重大税改：加密利润从"杂所得"（最高55%）改为申告分離課税 20%（所得税15%+住民税5%），预计 2027.1.1 生效。3年损失结转正式引入。但仅限「特定暗号資産」（FSA注册+持牌交易所）；DeFi/海外未注册交易 → 仍总合课税。币币交换仍为应税事件。交易所**强制**于翌年1月31日前向税务署报送用户交易报告。
⚠️ 风险提示：立法尚待国会审议通过，Agent内置"改革进度追踪"模块，法案状态变更时自动推送用户。
- **Agent 核心价值**：强制报税时代的自动化计算工具 + 「特定 vs 非特定暗号資産」双轨分类 + TLH（3年损失结转终于可用）。
- **TLH 适用性**：✅ 有限价值（3年结转，但无 wash sale 豁免优势）。
- **改革进度追踪模块**：ComplianceClaw 内置法案状态监控，金商法修正案/税法修正案状态变更时自动推送用户（如"国会二读通过"/"生效日期确认"等关键节点）。

### 🇹🇼 台湾（⭐⭐⭐ 高优先）
约 300 万加密用户。目前无专门加密资本利得税法，但金管會虚拟资产专法加速推进（预计 2026 年进入立法院），ACE 交易所诈骗案加速立法进程。财政部"先管后税"策略意味着专法通过后将启动课税立法，追溯课税的可能性是用户最大恐惧。
- **Agent 核心价值**："在国税局看到你的数据之前，先自己看清楚" —— 交易记录整理 + 自查报告生成 + 建立完整的历年交易存档。
- **TLH 适用性**：❌ 无用（无资本利得税）。功能侧重 Accounting + 前瞻性合规卡位。
- **差异化优势**：华语原生支持 = 零竞争赛道（Koinly/CoinTracker 无中文）。

### 🇦🇺 澳洲华人（⭐⭐⭐ 高优先）
资本利得纳入个人所得（最高 45% + 2% Medicare levy），持有 >12 个月享 50% CGT 折扣。ATO 自 2019 年主动数据匹配，执法严格。
- **Agent 核心价值**：TLH 执行 + 12 个月持有追踪提醒 + 合规报告生成。
- **TLH 适用性**：✅ 有用。可配合 12 个月折扣策略优化整体税后回报。

### 🇨🇦 加拿大华人（⭐⭐⭐ 高优先）
资本利得仅 50% 纳入应税所得（超 $250k CAD 后 66.7%），有效税率约 25%。Superficial loss rule（30 天）限制 TLH。
- **Agent 核心价值**：TLH + ACB（Adjusted Cost Base）自动计算 + 合规报告。
- **TLH 适用性**：✅ 有用（需遵守 30 天 superficial loss rule）。

### 其他辖区（⭐⭐ 中优先 / ⭐ 低优先）
- **🇬🇧 英国华人**：CGT 24%，年度免税额已降至 £3,000。30-day rule + share pooling 限制 TLH。
- **🇸🇬 新加坡**：个人资本利得免税，但质押/借贷收益应税。CARF 预计 2027-2028 跟进。价值在 CARF 合规 + 所得类型自动分类。
- **🇲🇾 马来西亚**：暂无加密资本利得税，前瞻性卡位。

### 海外华人共性痛点
1. 跨辖区身份——持有多国居留权需同时考虑多个税务义务
2. 语言障碍——英文税规 + 中文交易习惯 = 理解断层
3. CRS/CARF 多重曝光——持有多国账户最容易被交叉信息交换命中
4. 使用非本地注册交易所（Global Binance）的申报义务不明确

## 三、多 Agent 架构（OpenClaw 框架）

```
用户一句话指令
       ↓
  MasterClaw（总控路由 — Gemini 3 Flash, 0.33x）
  根据用户意图路由到对应 Claw，子 Claw 通过 sessions_spawn 动态切换模型
       ↓
  ┌───────────────────────────────────────────────┐
  │                                               │
ScannerClaw    ComplianceClaw   OptimizerClaw   AuditorClaw
（0.33x Flash） （1x Gemini Pro）  （1x Gemini Pro）（0.33x Flash）
```

**实现模式**：1 个 Agent + 4 个 SKILL.md + `sessions_spawn` 模型路由（自研双模型模式）。
MasterClaw 是唯一 OpenClaw Agent（Gemini 3 Flash），子 Claw 通过 `sessions_spawn({ model: "..." })` 按需切换到推理模型。

**模型分配表**：
| Claw | 职责类型 | 模型 | 倍率 |
|------|---------|------|------|
| MasterClaw | 路由分发（机械） | Gemini 3 Flash | 0.33x |
| ScannerClaw | API数据采集（机械） | Gemini 3 Flash (spawn) | 0.33x |
| ComplianceClaw | 税规解释（决策） | Gemini 3.1 Pro (spawn) | 1x |
| OptimizerClaw | TLH策略分析（决策） | Gemini 3.1 Pro (spawn) | 1x |
| AuditorClaw | 验证逻辑（机械） | Claude Haiku 4.5 (spawn) | 0.33x |

### 运行模式: Continuous Mode（v1.1 迭代目标）

VeriTax v1.0 为 Batch Mode（用户年底请求 → 一次性扫描 + 计算）。
v1.1 核心迭代：升级为 **Continuous Mode**，从"年终回溯工具"进化为"全年监控 OS"。

**动机**：Binance API 数据保留期仅 3 个月（`/fapi/v1/income`）。Batch Mode 下超期数据只能依赖用户上传 XLSX → 无法 zkTLS 验证 → 密码学信任链断裂。Continuous Mode 通过定期归档，使数据**永不过期**，zkTLS **100% 覆盖**。

```
Onboarding: 用户连接 API Keys → 首次全量扫描（近3个月）+ zkTLS
       ↓
Daily Cron (scanner-claw --mode=incremental):
  增量获取新交易 → zkTLS 证明 → 追加本地归档
  optimizer-claw --mode=monitor: 检查 TLH 机会 → TG 推送
       ↓
Quarterly Archive (每季度 Day 1):
  完整数据 dump → Merkle Tree → TEE → IPFS
  "✅ Q1 2026 归档 | 253 trades | zkTLS ✅ | CID: Qm..."
       ↓
Year-End: Q1+Q2+Q3+Q4 = 完整年度数据集 | zkTLS 100%
```

| 对比 | Batch Mode (v1.0) | Continuous Mode (v1.1) |
|------|-------------------|----------------------|
| 数据保留 | API 仅 3 个月 | 每季度归档，永不过期 |
| zkTLS 覆盖 | 仅近 3 个月 | 100% 全年覆盖 |
| 完整性保证 | 依赖用户文件（可删改） | 系统采集 = 完整性由系统保证 |
| TLH 时机 | 年底才回顾 | 全年实时监控，最佳时机触发 |
| XLSX 定位 | 主要数据源 | 一次性 Bootstrap/迁移工具 |

**API 速率评估**：增量扫描每次约 35 weight（income=30 + balance=5），IP 限制 ~2400/min → 零压力。
**OpenClaw Cron**：Gateway 原生支持 cron 心跳，可配置 daily/quarterly 定时任务。

### ScannerClaw — 数据采集员
- **数据来源**：Binance Assets Skill（账户快照/充提记录/质押收益/交易手续费）+ Binance Spot Skill（交易历史）+ Derivatives Skill（合约盈亏）+ Margin Skill（杠杆记录）
- **链上补充**：binance-web3/query-address-info（链上钱包持仓），与 CEX 持仓合并分析
- **输出**：完整交易时间线，按子账户分层整理，区分现货/合约/Earn/链上来源
- **关键 API**：`/sapi/v1/accountSnapshot`（每日快照）、`/sapi/v1/capital/deposit/hisrec`（充值）、`/sapi/v1/capital/withdraw/history`（提现）、`/sapi/v1/asset/assetDividend`（质押收益）
- **运行模式（v1.1 Continuous Mode）**：
  - `--mode=batch`（默认，v1.0）：一次性全量扫描，适合 Demo / 首次使用
  - `--mode=incremental`：增量模式，仅获取上次扫描以来的新记录，每批 zkTLS 证明 → 追加归档
  - `--mode=archive`：季度归档模式，完整 dump 近 3 个月数据 → Merkle Tree → IPFS
  - `--xlsx`：Bootstrap/迁移模式，导入用户已有 XLSX 历史数据（信任等级: user_upload）

### ComplianceClaw — 合规分析师
- **核心原则**：税务计算不由 LLM 生成，由 JSON 规则引擎确定性运行，LLM 只负责解释和呈现结果
- **推荐引擎**：json-rules-engine（npm，3k+ Stars）或 Python business-rules
- **辖区模式**：
  - Japan 模式：双轨分类（特定暗号資産20%分离 vs 非特定暗号資産综合课税）+ 币币交换逐笔日元计价 + 3年损失结转追踪
  - Taiwan 模式：生成自查报告草稿，汇总应申报事项（质押收益、营业行为判定等）
  - Australia 模式：CGT 计算 + 12 个月折扣标注 + lot-level 成本基础追踪
  - Canada 模式：ACB 计算 + superficial loss rule 30 天检查
  - Singapore 模式：自动分类应税所得（质押 >$300 SGD / 借贷利息 / Launchpool 收益）

### OptimizerClaw — 策略规划师
- **适用辖区**：有资本利得税且 TLH 可行的市场（日/澳/加/英海外华人）
- **执行逻辑**：从亏损仓位识别 TLH 候选 → query-token-audit 过滤风险替代标的 → trading-signal 判断执行时机 → 输出行动清单（含预估税务影响 + 产生的现货交易量）
- **Binance Skills 调用**：query-token-audit（安全审计）、query-token-info（流动性/持有人）、trading-signal（机构资金动向）、crypto-market-rank（热度过滤）
- **Launchpool Hook**：TLH 省下的税金 → 候选质押进 Megadrop/Launchpool（用户确认后执行）→ "合规节税省下的钱，让币安帮您生钱"
- **运行模式（v1.1 Continuous Mode）**：
  - `--mode=analyze`（默认，v1.0）：一次性分析当前持仓亏损，适合 Demo / 用户主动请求
  - `--mode=monitor`：持续监控模式（Cron 每 6h），扫描未实现亏损 vs 阈值 → 达标时 TG 推送 TLH 机会 → 用户确认后执行
  - **全年监控优势**：实时捕获暴跌窗口（如 ETH 6 月闪崩），年底一次性分析会错过已反弹的 TLH 机会

### AuditorClaw — 执行审计员
- **可验证三件套**：zkTLS（Reclaim Protocol）证明数据来源真实 + TEE（Phala dStack）证明计算未被篡改 + Merkle/IPFS 证明审计链完整
- **执行方式**：每步操作生成 step_hash → 构建 MerkleTree → root_hash 绑定 TDX Quote → 打包上传 Pinata IPFS → 返回不可变 CID
- **技术集成**：Phala TEE 集成代码（dstack-sdk AsyncDstackClient）+ Reclaim zkFetch + ProofBundle Schema

## 四、技术栈

| 层 | 技术 | 作用 | 成熟度 |
|---|------|------|--------|
| Agent 框架 | OpenClaw（Node 22+） | 多 Agent 路由、SKILL.md 技能格式 | 黑客松指定 |
| 数据源 | Binance Skills Hub（12+ 技能） | CEX 交易/资产/合约/杠杆数据 + 链上分析 | 黑客松指定 |
| 税规引擎 | json-rules-engine / business-rules | 确定性税计算（零LLM幻觉） | npm 3k+ Stars |
| 数据证明 | Reclaim Protocol（@reclaimprotocol/zk-fetch） | zkTLS 数据来源证明 | SOC2/GDPR/ISO，300万+验证 |
| 计算证明 | Phala dStack SDK v0.5.3 | TEE 内运行税计算 + TDX Quote 远程证明 | SOC2，完整集成已有参考 |
| 审计存储 | merkletreejs + Pinata IPFS | Merkle Hash Chain + 不可变存储 | npm 23万周下载 / 免费1GB |
| LLM 通道 | GitHub Copilot（sessions_spawn 模型路由） | 机械层 Gemini 3 Flash/Haiku 0.33x，决策层 Gemini 3.1 Pro 1x | 生产环境验证 |

## 五、Binance Skills 完整融入方案

共 12+ 技能（binance/ 6个 CEX + binance-web3/ 6个链上），在 VeriTax 各 Claw 中的分工：

| Binance Skill | 归属 Claw | 用途 |
|--------------|-----------|------|
| assets（v1.0.0） | ScannerClaw | 账户快照、充提记录、质押收益、手续费 |
| spot（v1.0.2） | ScannerClaw + OptimizerClaw | 交易历史读取 + TLH 订单执行（OCO止损保护） |
| derivatives-usds-futures | ScannerClaw + ComplianceClaw | 合约盈亏记录 + 杠杆使用占比评估 |
| margin-trading | ScannerClaw + ComplianceClaw | 杠杆交易记录 + 风险评分因子 |
| query-address-info | ScannerClaw | 链上钱包持仓合并分析，防止漏报 |
| query-token-audit | OptimizerClaw | TLH 替代标的合约安全审计（过滤 rug pull） |
| query-token-info | OptimizerClaw | 替代标的流动性/持有人分布评估 |
| trading-signal | OptimizerClaw | 机构资金动向→最佳 TLH 执行时机 |
| crypto-market-rank | OptimizerClaw | 替代标的市场热度过滤 |
| meme-rush | ComplianceClaw | 识别高风险标的→警告合规风险 |
| alpha（v1.0.0） | MasterClaw | Binance Alpha 新项目信息 |
| square-post（v1.1） | MasterClaw | 合规建议文案发布到币安广场（可选） |

## 六、三层价值架构

```
Layer 1: Accounting（ScannerClaw）
  → 从 Binance 自动构建完整加密资产账本
  → 解决"数据在哪里"

Layer 2: Compliance（ComplianceClaw）
  → 多辖区税规引擎，告知"你需要交多少税"
  → 解决"怎么算"

Layer 3: Optimization（OptimizerClaw）
  → TLH 机会识别 + 持仓优化 + Launchpool Hook（用户确认后执行）
  → 解决"怎么在合规边界内优化税务成本"

叠加: Verifiable（AuditorClaw）
  → zkTLS + TEE + Merkle/IPFS
  → "verify me, don't trust me"
```

### 竞品对比 — VeriTax 的 5 个差异化窗口

| 差异点 | Koinly/CoinTracker/TokenTax | VeriTax |
|--------|---------------------------|---------|
| TLH | 只识别不执行 | 识别 + 用户确认后通过 Binance Spot Skill 执行 |
| TLH 监控 | 年底一次性回顾 | **全年实时监控 + TG 推送**（Continuous Mode） |
| 替代标的安全 | 不检查 | query-token-audit 过滤 rug pull |
| 跨辖区适配 | 主要美国 | 日/台/澳/加/英/新/马 多辖区规则引擎 |
| 数据完整性 | 依赖用户上传 CSV（可篡改） | **系统持续采集 + zkTLS 100% 覆盖**（Continuous Mode） |
| 中文支持 | ❌ 无 | ✅ 华语原生（零竞争） |

## 七、闭环与合规声明

### Launchpool Hook（闭环到币安核心盈利）
> "🦞主人，通过本次 TLH 操作，小龙虾成功为您合法抵扣了 $12k 税金。这笔省下来的资金可作为候选资金池。若您确认授权，我会将等额闲置 BNB/FDUSD 质押进最新的 Megadrop/Launchpool。税局没拿走的钱，让币安帮您生钱。"

### 免责条款（必须加，让产品能被部署的前提）
> "本工具提供合规参考建议，最终税务申报请咨询持牌税务师（CPA/CTA）。"

## 八、技术组件复用

VeriTax 的可验证层基于成熟的开源组件构建：
- SKILL.md 模板格式、openclaw.json 配置、AGENTS.md 路由规则（OpenClaw 原生标准）
- Phala TEE 完整集成代码（proof_generator.py + verifier.py + docker-compose）（dstack-sdk 官方文档模式）
- Reclaim zkFetch 集成（@reclaimprotocol/zk-fetch 官方 SDK）
- ProofBundle JSON Schema、.env 管理模式、Demo 脚本、部署脚本

> 公开调研与验证摘要见 [docs/public/RESEARCH_VALIDATION_APPENDIX.md](docs/public/RESEARCH_VALIDATION_APPENDIX.md)。


### Phase 0：项目骨架搭建（~1h）
- [ ] 初始化 VeriTax 目录结构（OpenClaw 标准工程结构）
- [ ] 创建 .env.example（Binance API Key/Secret/Testnet 配置）
- [ ] 创建 package.json（依赖：merkletreejs, pinata, @reclaimprotocol/zk-fetch）
- [ ] 创建 requirements.txt（依赖：dstack-sdk, python-dotenv, json-rules-engine 等价物）
- [ ] 创建 deploy_to_openclaw.sh、.gitignore

### Phase 1：OpenClaw 多Agent配置（~1.5h）
- [ ] 联网调研 OpenClaw 最新 CLI + multi-agent 文档
- [ ] 编写 AGENTS.md（MasterClaw 路由规则 → 4个子 Claw）
- [ ] 编写 MasterClaw/openclaw.json + SKILL.md（总控路由）
- [ ] 编写 ScannerClaw/SKILL.md（绑定 Binance assets + spot + derivatives + margin + query-address-info）
- [ ] 编写 ComplianceClaw/SKILL.md（绑定规则引擎 + meme-rush）
- [ ] 编写 OptimizerClaw/SKILL.md（绑定 query-token-audit + query-token-info + trading-signal + crypto-market-rank + spot）
- [ ] 编写 AuditorClaw/SKILL.md（绑定 Reclaim/Phala/IPFS 工具链）
- [ ] 安装 Binance Skills Hub：`npx skills add https://github.com/binance/binance-skills-hub`

### Phase 2：ScannerClaw 数据采集逻辑（~2h）
- [ ] 实现 Binance API 数据拉取模块（调用 assets + spot skill 对应的端点）
- [ ] 交易记录结构化：按时间线、子账户、资产类型整理
- [ ] 充提记/质押收益/手续费 汇总
- [ ] 链上钱包持仓合并（query-address-info）
- [ ] 输出标准化 JSON 税务数据集

### Phase 3：ComplianceClaw 税规引擎（~3h，核心）
- [ ] 搭建 JSON 规则引擎骨架（选定 npm json-rules-engine 或 Python 等价物）
- [ ] 实现 Japan 模式：特定/非特定暗号資産双轨 + 日元逐笔 + 3年损失结转 + 改革进度追踪推送
- [ ] 实现 Taiwan 模式：自查报告生成 + 应税所得分类（质押/Launchpool等）
- [ ] 实现 Australia 模式：CGT + 12月折扣 + lot-level 成本基础
- [ ] 实现 Canada 模式：ACB + superficial loss rule 30天
- [ ] 实现 Singapore 模式：所得类型自动分类（质押>$300SGD等）
- [ ] LLM 解释层：规则引擎输出 → 自然语言报告（带免责条款）
**TWD暂时为硬编码映射**

### Phase 4：OptimizerClaw TLH 引擎（~2h）
- [x] TLH 候选仓位识别（lot-level 亏损扫描）
- [x] 替代标的安全审计流程（query-token-audit → 过滤 rug pull）
- [x] 执行时机判断（trading-signal + crypto-market-rank）
- [x] TLH 执行闭环（Spot API 下单 --confirm + update_tlh_state 状态同步）
- [x] Launchpool Hook（省下税金 → 推荐质押）

### Phase 5：AuditorClaw 可验证层（~2h）
- [ ] 实现 Phala TEE 集成（dstack-sdk TDX Quote 生成 + 远程证明）
- [ ] Merkle Tree 构建（merkletreejs：每步 step_hash → tree → root）
- [ ] Pinata IPFS 上传（root_hash + TDX Quote + 报告打包）
- [ ] Reclaim zkFetch 数据来源证明（ScannerClaw 数据附带 zkTLS 证明）
- [ ] ProofBundle Schema 定义（适配税务审计场景）

### Phase 5.5：子账户 TLH 策略（TODO — 待实现）
> 设计依据与验证摘要见 docs/public/RESEARCH_VALIDATION_APPENDIX.md。
> Binance Sub-account API 需要企业/VIP 权限。
- [ ] Scanner: 调用 Sub-account List + Sub-account Transfer History API
- [ ] Optimizer: 按子账户分层选择 TLH 候选仓位（亏损账户优先）
- [ ] Executor: Sub-account Transfer API 实现跨子账户调仓
- [ ] 权限要求：Binance 企业账户或 VIP 级别 API 权限

### Phase 6：Demo 脚本 + 测试（~1.5h）
- [ ] 维护 demo_director.py 场景与演示脚本一致性（CLI 演示入口）
- [ ] Scanner --demo 模式（预置合成数据集）
- [ ] 编写至少 2 条完整 Demo 对话流程：
  · 台湾用户自查报告流程
  · 日本用户双轨合规计算 + TLH
- [ ] OpenClaw Gateway 启动 + 端到端测试
- [ ] README.md 编写

### Phase 7：Continuous Mode 迭代（v1.1）
> 核心迭代：从 Batch Mode 升级为全年持续监控 OS。
> 彻底消除 API 3 个月保留期限制，zkTLS 100% 覆盖。

**7.1 增量扫描引擎**
- [x] scanner.py 增加 `--mode=incremental`：基于上次扫描时间戳获取新记录
- [x] 本地归档存储结构：`~/.veritax/data/{year}/` daily 目录
- [x] 每批增量数据附带 SHA256 哈希（archive 模式调用完整 zkTLS）
- [x] 去重逻辑：基于 tranId / id 防止重复记录

**7.2 季度归档**
- [x] scanner.py 增加 `--mode=archive`：完整 dump 近 3 个月 → Merkle Tree → IPFS
- [x] 季度 ProofBundle 生成（SHA256 哈希 + Merkle Root + IPFS CID）
- [x] 归档存储：`~/.veritax/data/{year}/Q{n}/`
- [ ] 年度合并：4 个季度 Merkle Root → 年度 Merkle Tree（v1.2 迭代）

**7.3 TLH 持续监控 — 双层模型工作流**

核心设计：Flash (0.33x) 负责高频轮询，Pro (1x) 仅在阈值触发时介入决策。

```
step1 初始化 (Pro 1x, 手动/onboarding):
  → /api/v3/account 获取现货持仓 + /api/v3/ticker/price 获取市价
  → 结合 Scanner 历史成本基础，计算各持仓未实现盈亏
  → 分析 TLH 可行性 → 生成 monitor_config.json
  → 启动 cron job: veritax-monitor

step2 轮询 (Flash 0.33x, Cron every 1h):
  → 读取 monitor_config.json 阈值 + 成本基础
  → /api/v3/account (持仓量) + /api/v3/ticker/price (市价)
  → 计算 unrealized_pnl = price × qty - cost_basis
  → 对比 unrealized_pnl vs threshold
  → 无触发: 日志 "all clear" → 等待下次 cron
  → 有触发: sessions_spawn(Pro) → step3

step3 决策 (Pro 1x, sessions_spawn):
  → 确认亏损持续性（非瞬时闪跌）
  → 检查 wash sale 冷却期
  → 动态审计替代标的（query-token-audit + query-token-info + crypto-market-rank）
  → 计算预估税务影响 → announce 到 TG

step3.1 用户批准 → Pro 执行 Spot Skill 下单 → 更新 config → 回到 step2
step3.2 用户拒绝 → Pro 更新阈值（可调高） → 回到 step2
```

状态传递：A+B 混合方案。session:veritax-monitor 保持交互连贯 + monitor_config.json 文件持久化备份。

- [x] optimizer.py 增加 `--mode=monitor`：单次检查逻辑（读 config → 调 API → 计算未实现盈亏 → 比较阈值）
- [x] `fetch_spot_balances()` 封装 `/api/v3/account`（weight 20）+ `/api/v3/ticker/price`（weight 4）
- [x] 成本基础存储：cost_basis_utils.py（generate_from_dataset + update_from_trades）
- [x] monitor_config.json 读写函数（threshold / wash sale cooldown / executed TLH）
- [x] tlh_decision() Pro 决策流程：确认持续性 + wash sale 检查 + 替代标的审计 + 税务影响估算
- [x] TG 推送 TLH 机会通知（stdout announce 到 telegram channel）
- [x] execute_tlh() 原子化状态更新 + config 自动更新
- [x] wash sale / superficial loss rule 冷却期倒计时追踪（is_in_wash_sale_cooldown + check_pre_sale_window）

> **注意**：TLH 仅针对现货持仓（v1.0 不含杠杆现货，v1.2 迭代纳入 `/sapi/v1/margin/account`）。
> 合约仓位关闭即自动实现盈亏，无需 harvest。
> 替代标的由 Pro 在触发时动态审计（Binance Skills），不预先硬编码。

**7.3.1 TLH 监控 API 端点选型**

TLH 针对现货持仓。现货无 unrealizedProfit 字段，需三源计算：

| 端点 | Weight | 返回关键字段 | 用途 |
|------|--------|-------------|------|
| `GET /api/v3/account` | 20 | balances[].asset, free, locked | 现货持仓量 |
| `GET /api/v3/ticker/price?symbols=[...]` | 4 | symbol, price | 当前市价 |
| `GET /api/v3/myTrades` | 20/symbol | price, qty, isBuyer, time | 增量成本基础更新 |
| `GET /fapi/v3/balance` | 5 | asset, balance, crossUnPnl | 余额对账（辅助） |

**成本基础实时性：增量同步 + 变化检测**

```
每次 TLH 检查:
  1. /api/v3/account → 当前 qty
  2. 对比 config 中存储的 qty
  3a. qty 未变 → 用存储的 cost_basis（可靠）
  3b. qty 变化 → /api/v3/myTrades(fromId=last_trade_id) → 增量获取新交易
     → 重新计算加权平均买入价 → 更新 config
  4. unrealized_pnl = ticker_price × qty - cost_basis
```

常规 weight: 24 (account+ticker)。有新交易时: +20×N (N=变化 symbol 数)。

**7.3.2 monitor_config.json 结构**

```jsonc
{
  "version": 1,
  "updated_at": "2026-03-15T14:00:00Z",
  "check_interval_ms": 3600000,
  "jurisdiction": "AU",
  "wash_sale_rule_days": 30,
  "positions_watch": [
    {
      "symbol": "ETH",
      "quantity": 2.5,
      "cost_basis_unit": 3200.00,
      "asset_sector": "L1",
      "tlh_threshold_pnl": -500.00,
      "tlh_threshold_pct": -15,
      "substitute_blacklist": ["WETH"],
      "wash_sale_cooldown_until": null
    }
  ],
  "executed_tlh": [
    {
      "symbol": "SOL",
      "executed_at": "2026-02-10T09:30:00Z",
      "loss_harvested": -1200.00,
      "substitute": "AVAX",
      "wash_sale_end": "2026-03-12T09:30:00Z"
    }
  ],
  "last_evaluated": {
    "timestamp": "2026-03-15T14:00:00Z",
    "results": {}
  }
}
```

存储位置: `~/.openclaw/workspace/veritax-data/monitor_config.json`

**7.3.3 双层模型成本分析**

```
单层 (全 Pro 1x):  24次/天 × 30天 × ~1500 tokens × 1x = 1,080K tokens-1x/月
双层 (Flash+Pro):
  监控层: 24 × 30 × ~500 tokens × 0.33x = 119K tokens-eq/月
  决策层: ~2次/天 × 30 × ~2000 tokens × 1x = 120K tokens-1x/月
  总计: 239K tokens-eq/月 → 节省 ~78%
```

Pro 仅在 4 个场景调用: (1)初始化 (2)阈值触发 (3)执行确认 (4)季度复盘。
Compaction 也用 Flash 做摘要（不需要决策能力）。

**7.3.4 监控会话上下文管理**

多层存储: 热（会话上下文）→ 温（config 文件）→ 冷（memory 日志）→ 归档（IPFS）。

- 会话 `session:veritax-monitor` 保持交互连贯（Pro/Flash 共享）
- `monitor_config.json` 持久化阈值、已执行 TLH、wash sale 冷却期
- compaction 配置 `memoryFlush: true`，自动将关键状态写入 memory
- memoryFlush prompt 指示写入 monitor_thresholds（替代不存在的 postCompactionSections）
- 每日 ~7500 tokens 增长（无触发），约 5-7 天触发一次 compaction

**7.3.5 Wash Sale 辖区差异规则**

TLH 执行前必须检查 wash sale 窗口。各辖区规则差异显著：

| 辖区 | 规则名称 | 售前窗口 | 售后窗口 | 法源 | 实现要点 |
|------|---------|---------|---------|------|---------|
| 🇨🇦 Canada | Superficial Loss | 30天 | 30天 | ITA §54 | 总窗口 61 天（含当日），适用同一/同类资产，含关联人 |
| 🇬🇧 UK | 30-Day Rule | ❌ | 30天 | TCGA §106A | 售后 30 天内买入同一 token → 亏损被 bed-and-breakfast 抵消 |
| 🇦🇺 Australia | Part IVA | 无固定天数 | 无固定天数 | ITAA 1936 Part IVA | 通用反避税条款，若 dominant purpose = 税务利益则否认 |
| 🇯🇵 Japan | 无 | ❌ | ❌ | — | 目前无 wash sale 规则，TLH 无额外限制 |

**v1.0 实现策略**:
- 🇨🇦: 执行前调用 `/api/v3/myTrades(startTime=now-30d)` 检查售前窗口是否已买入同一 token
- 🇬🇧: 执行后标记 `wash_sale_end = sell_date + 30d`，冷却期内 monitor 禁止买回同一 token
- 🇦🇺: 选择不同板块替代标的（sector diversification），降低 Part IVA 风险
- 🇯🇵: 无需 wash sale 检查

**7.3.6 TLH 执行后状态同步（原子化多步更新）**

TLH 执行涉及多个状态变更，必须保证一致性。采用原子化多步更新：

```
Step A: Spot Sell（亏损资产）
  → /api/v3/order (MARKET SELL)
  → 记录 sell_order_id, executed_price, qty

Step B: Spot Buy（替代标的）
  → /api/v3/order (MARKET BUY)
  → 记录 buy_order_id, executed_price, qty

Step C: 更新 cost_basis
  → 删除旧 asset 的 cost_basis 记录
  → 新增替代标的的 cost_basis = buy_price × qty

Step D: 更新 monitor_config.json
  → positions_watch: 移除旧 asset，新增替代标的（继承阈值）
  → executed_tlh[]: 追加记录 {sell_asset, buy_asset, loss_amount, date, wash_sale_end}
  → 更新 last_known_trade_id（从 sell/buy order 获取）

Step E: 确认 & 通知
  → 验证 Steps A-D 全部成功
  → TG 推送执行报告（含税务影响金额）
```

**失败处理**:
- Step A 失败 → 全流程中止，无需回滚
- Step B 失败（卖出成功但买入失败）→ 标记 `status: "partial_executed"`，TG 通知用户手动处理买入
- Step C/D 失败 → 重试 3 次，仍失败则 TG 告警 + 标记 `state_dirty: true`（下次 monitor 运行时重新同步）

**7.4 OpenClaw Cron 配置**

三个 cron job 驱动 Continuous Mode:

| Job ID | 调度 | 会话 | 模型 | 用途 |
|--------|------|------|------|------|
| `veritax-monitor` | every 1h | session:veritax-monitor | Flash 0.33x | TLH 轮询 → 触发时 spawn Pro |
| `veritax-daily-scan` | cron 0 2 * * * (每日凌晨2点) | isolated | Flash 0.33x | 增量扫描 + zkTLS |
| `veritax-quarterly-archive` | cron 0 3 1 1,4,7,10 * | isolated | Flash 0.33x | 季度归档 → Merkle → IPFS |

Compaction 配置: model=Flash, memoryFlush=true（prompt 指示写入 monitor_thresholds 到 memory）
> 注: `postCompactionSections` 不存在于 OpenClaw API。通过 `memoryFlush.prompt` 指示
> 模型在压缩前将 monitor_config 阈值写入 memory/YYYY-MM-DD.md，达到同等效果。

- [x] openclaw.json 增加 cron 全局配置 + setup_cron.sh 安装 3 个 job
- [x] compaction 配置: memoryFlush（prompt 替代 postCompactionSections）
- [x] SKILL.md 更新：Continuous Mode 流程描述 + 新 CLI 参数文档
- [x] AGENTS.md 路由更新：支持 cron 触发的定时任务调度
