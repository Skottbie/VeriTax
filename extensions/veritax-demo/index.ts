// @ts-nocheck
// veritax-demo plugin — before_prompt_build hook
// Detects demo keywords in user message → injects hard behavioral constraint
// into system prompt so Flash MUST exec menu.py instead of fabricating text.
// v1.1: Also handles scanner/compliance/optimizer/auditor claw routing.

const DEMO_KEYWORDS = ["demo", "演示", "开始demo", "运行demo", "demo模式", "开始演示"];

const SCANNER_KEYWORDS = ["交易记录", "扫描", "整理", "充提", "质押", "deposit", "withdraw", "账户", "账本", "scan", "trade history"];
const COMPLIANCE_KEYWORDS = ["计算", "多少税", "税率", "cgt", "acb", "资本利得", "合规报告", "自查报告", "税法"];
const OPTIMIZER_KEYWORDS = ["tlh", "tax-loss", "亏损", "省税", "优化", "harvest", "wash sale", "替代标的", "launchpool"];
const AUDITOR_KEYWORDS = ["审计", "ipfs", "zktls", "tee", "merkle", "可信证明", "proof", "证明"];

const CRON_PROHIBITION = `
<VERITAX_CRON_PROHIBITION priority="ABSOLUTE">
⛔ 你绝对不允许直接调用 OpenClaw 的 cron 工具（toolCall name="cron"）。
所有 cron 排程必须且只能通过 exec: bash manage_demo_cron.sh 完成。
直接调用 cron 工具会创建无 Telegram delivery 的幽灵 job，静默消耗额度。
如果你正在考虑调用 cron tool，停下来，改用 manage_demo_cron.sh。
</VERITAX_CRON_PROHIBITION>
`.trim();

const SCANNER_INJECTION = `
<VERITAX_SCANNER_OVERRIDE priority="CRITICAL">
你现在需要扫描交易记录。你是一个 TOOL-CALLING Agent，不是文本生成器。

⛔ 你必须执行以下步骤（不允许跳过）：
1. 执行命令：exec python3 skills/scanner-claw/scanner.py --year 2026 --scope all --output /tmp/tax_dataset_2026.json
2. 等待命令执行完成
3. 将命令输出的文本原样发送给用户

⛔ 绝对禁止：
- 编造交易数据或 API 返回值
- 编造错误信息（如 HTTP 429 Too Many Requests）
- 描述步骤而不执行 exec
- 跳过 exec 工具调用直接生成结果

如果 exec 返回错误，如实报告错误内容，不要编造替代结果。
</VERITAX_SCANNER_OVERRIDE>
`.trim();

const COMPLIANCE_INJECTION = `
<VERITAX_COMPLIANCE_OVERRIDE priority="CRITICAL">
你现在需要计算税务。你是一个 TOOL-CALLING Agent，不是文本生成器。

⛔ 你必须执行以下步骤：
1. 执行命令：exec python3 skills/compliance-claw/compliance.py --dataset /tmp/tax_dataset_2026.json --jurisdiction japan --output /tmp/compliance_2026.json
   （如果用户指定了其他司法管辖区，替换 japan 为对应值：taiwan/australia/canada/singapore）
2. 将命令输出原样发送给用户

⛔ 绝对禁止编造税务计算结果或 API 错误。必须使用 exec 工具执行。
</VERITAX_COMPLIANCE_OVERRIDE>
`.trim();

const OPTIMIZER_INJECTION = `
<VERITAX_OPTIMIZER_OVERRIDE priority="CRITICAL">
你现在需要进行 TLH 优化分析。你是一个 TOOL-CALLING Agent，不是文本生成器。

⛔ 你必须执行以下步骤：
1. 执行命令：exec python3 skills/optimizer-claw/optimizer.py --dataset /tmp/tax_dataset_2026.json --jurisdiction japan --output /tmp/tlh_2026.json
   （如果用户指定了其他司法管辖区，替换 japan）
2. 将命令输出原样发送给用户

⛔ 绝对禁止编造 TLH 分析结果。必须使用 exec 工具执行。
</VERITAX_OPTIMIZER_OVERRIDE>
`.trim();

const AUDITOR_INJECTION = `
<VERITAX_AUDITOR_OVERRIDE priority="CRITICAL">
你现在需要生成审计证明。你是一个 TOOL-CALLING Agent，不是文本生成器。

⛔ 你必须执行以下步骤：
1. 执行命令：exec python3 skills/auditor-claw/auditor.py --scan-hash <从前序步骤获取> --compliance-hash <从前序步骤获取> --output /tmp/proof_bundle.json
2. 将命令输出原样发送给用户

⛔ 绝对禁止编造证明数据。必须使用 exec 工具执行。
</VERITAX_AUDITOR_OVERRIDE>
`.trim();

const DEMO_INJECTION = `
<VERITAX_DEMO_OVERRIDE priority="CRITICAL">
你现在进入了 Demo 模式。你是一个 TOOL-CALLING Agent，不是文本生成器。

⛔ 你必须执行以下步骤（不允许跳过任何一步）：
1. 执行命令：exec python3 skills/master-claw/menu.py
2. 将命令输出的文本**原封不动**发送给用户
3. 不要添加、删除、改写任何内容
4. 不要自己编造菜单选项

⛔ 绝对禁止：
- 自己生成菜单文本
- 创建超过 2 个选项
- 改写选项名称
- 跳过 exec 工具调用

菜单只有 2 个选项：(A) 一次性税务审查 和 (B) Continuous Mode 持续监控 Demo。
这是一个封闭枚举，不存在第 3 个选项。

如果 exec 失败，则逐字输出以下文本：
🦞 Demo 数据已就绪。请选择服务类型：

(A) 一次性税务审查（扫描→合规计算→TLH分析→审计证明）
(B) Continuous Mode 持续监控 Demo（模拟多天：每日增量扫描 + 每小时TLH监控 + 闪崩触发）

请回复 A 或 B：
</VERITAX_DEMO_OVERRIDE>
`.trim();

function extractLatestSenderId(messages) {
  for (const message of [...messages].reverse()) {
    const text =
      typeof message.content === "string"
        ? message.content
        : Array.isArray(message.content)
          ? message.content
              .filter((part) => part.type === "text")
              .map((part) => part.text ?? "")
              .join(" ")
          : "";

    const match = text.match(/"sender_id"\s*:\s*"([^"]+)"/);
    if (match) {
      return match[1];
    }
  }
  return null;
}

function buildRouteInjection(senderId) {
  if (!senderId) {
    return "";
  }
  return `
<VERITAX_TELEGRAM_ROUTE priority="CRITICAL">
当前会话的 Telegram chatId 是 ${senderId}。
如果你要调用 Demo Continuous Mode 的 cron 调度命令，必须把这个 chatId 作为 --to 参数显式传入。

唯一合法写法：
bash manage_demo_cron.sh demo-start --to ${senderId} --jurisdiction japan --delay 20s

绝对禁止省略 --to。
</VERITAX_TELEGRAM_ROUTE>
`.trim();
}

export default function register(api) {
  api.on(
    "before_prompt_build",
    (_event, ctx) => {
      // Get the last user message from session messages
      const messages = ctx.messages || [];
      const lastUserMsg = [...messages]
        .reverse()
        .find((m) => m.role === "user" || m.role === "human");

      if (!lastUserMsg) return {};

      const text =
        typeof lastUserMsg.content === "string"
          ? lastUserMsg.content
          : Array.isArray(lastUserMsg.content)
            ? lastUserMsg.content
                .filter((p) => p.type === "text")
                .map((p) => p.text ?? "")
                .join(" ")
            : "";

      const lowerText = text.toLowerCase();
      const isDemoTrigger = DEMO_KEYWORDS.some((kw) => lowerText.includes(kw));
      const senderId = extractLatestSenderId(messages);
      const routeInjection = buildRouteInjection(senderId);

      // Detect claw-specific triggers (only if not demo mode)
      let clawInjection = "";
      if (!isDemoTrigger) {
        if (AUDITOR_KEYWORDS.some((kw) => lowerText.includes(kw))) {
          clawInjection = AUDITOR_INJECTION;
        } else if (OPTIMIZER_KEYWORDS.some((kw) => lowerText.includes(kw))) {
          clawInjection = OPTIMIZER_INJECTION;
        } else if (COMPLIANCE_KEYWORDS.some((kw) => lowerText.includes(kw))) {
          clawInjection = COMPLIANCE_INJECTION;
        } else if (SCANNER_KEYWORDS.some((kw) => lowerText.includes(kw))) {
          clawInjection = SCANNER_INJECTION;
        }
      }

      const parts = [CRON_PROHIBITION];
      if (isDemoTrigger) parts.push(DEMO_INJECTION);
      if (clawInjection) parts.push(clawInjection);
      if (routeInjection) parts.push(routeInjection);

      if (parts.length > 1) {
        return { appendSystemContext: parts.join("\n\n") };
      }

      return { appendSystemContext: CRON_PROHIBITION };
    },
    { priority: 100 },
  );
}
