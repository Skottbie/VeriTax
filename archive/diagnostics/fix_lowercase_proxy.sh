#!/bin/bash
# Update override.conf to also include lowercase proxy vars
cat > ~/.config/systemd/user/openclaw-gateway.service.d/override.conf << 'EOF'
[Service]
Environment="GLOBAL_AGENT_HTTP_PROXY=http://127.0.0.1:10809"
Environment="GLOBAL_AGENT_HTTPS_PROXY=http://127.0.0.1:10809"
Environment="GLOBAL_AGENT_NO_PROXY=localhost,127.0.0.1,::1,10.0.0.0/8,192.168.0.0/16"
Environment="HTTP_PROXY=http://127.0.0.1:10809"
Environment="HTTPS_PROXY=http://127.0.0.1:10809"
Environment="http_proxy=http://127.0.0.1:10809"
Environment="https_proxy=http://127.0.0.1:10809"
Environment="NODE_OPTIONS=--dns-result-order=ipv4first --no-warnings"
EOF
echo "override.conf updated"
cat ~/.config/systemd/user/openclaw-gateway.service.d/override.conf

# Reload systemd and restart
echo ""
echo "Sending SIGHUP to systemd --user..."
kill -HUP 235
sleep 2
echo "Killing Gateway PID 2220..."
kill 2220
sleep 15

NEW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "New Gateway PID: $NEW_PID"
if [ -n "$NEW_PID" ]; then
    echo "Proxy env vars:"
    cat /proc/$NEW_PID/environ | xargs -0 -I{} echo "  {}" | grep -i proxy
fi
