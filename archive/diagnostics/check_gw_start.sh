#!/bin/bash
echo "=== Gateway cmdline ==="
cat /proc/1668/cmdline | xargs -0 echo
echo ""
echo "=== DBUS socket ==="
ls -la /run/user/$(id -u)/bus 2>&1
echo ""
echo "=== /run/user contents ==="
ls /run/user/$(id -u)/ 2>&1
echo ""
echo "=== systemd status check ==="
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS="unix:path=${XDG_RUNTIME_DIR}/bus"
systemctl --user is-active openclaw-gateway 2>&1
echo ""
echo "=== ppid of 1668 ==="
cat /proc/1668/stat | awk '{print "PPID:", $4}'
