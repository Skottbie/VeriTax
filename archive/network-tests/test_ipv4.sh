#!/bin/bash
# Test socks-proxy-agent with IPv4 force
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy
cd /tmp

node --dns-result-order=ipv4first --input-type=module -e '
import { SocksProxyAgent } from "socks-proxy-agent";
import https from "https";
import dns from "dns";

// Force IPv4
dns.setDefaultResultOrder("ipv4first");

const agent = new SocksProxyAgent("socks5://127.0.0.1:10808");

for (let i = 0; i < 3; i++) {
  const start = Date.now();
  try {
    const result = await new Promise((resolve, reject) => {
      const req = https.get("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
        agent: agent,
        timeout: 30000,
        family: 4,
      }, (res) => {
        let data = "";
        res.on("data", chunk => data += chunk);
        res.on("end", () => resolve({ status: res.statusCode, data, time: Date.now()-start }));
      });
      req.on("error", e => reject(e));
      req.on("timeout", () => { req.destroy(); reject(new Error("timeout")); });
    });
    console.log(`[${i+1}] ✅ ${result.status} (${result.time}ms) ${result.data.substring(0,80)}`);
  } catch(e) {
    console.log(`[${i+1}] ❌ (${Date.now()-start}ms) ${e.message}`);
  }
}
' 2>&1
