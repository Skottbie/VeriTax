#!/bin/bash
# Force systemd --user to reload config (HUP = daemon-reload equivalent)
echo "Step 1: Sending SIGHUP to systemd --user (PID 235)..."
kill -HUP 235
echo "  Result: $?"
sleep 2

echo "Step 2: Killing current Gateway (PID 1668)..."
kill 1668 2>/dev/null
echo "  Result: $?"

echo "Step 3: Waiting 15s for auto-restart..."
sleep 15

echo "Step 4: Checking new Gateway PID..."
NEW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "  New PID: $NEW_PID"

if [ -n "$NEW_PID" ]; then
    echo "Step 5: Checking new Gateway env vars..."
    cat /proc/$NEW_PID/environ | xargs -0 -I{} echo "{}" | grep -iE "proxy.*10809|10809.*proxy" || echo "  (10809 NOT FOUND in env!)"
    cat /proc/$NEW_PID/environ | xargs -0 -I{} echo "{}" | grep -iE "proxy.*10808|10808.*proxy" && echo "  WARNING: still using 10808!"
fi
