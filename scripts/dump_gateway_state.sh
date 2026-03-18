#!/bin/bash
set -e
ps -ef | grep openclaw-gateway | grep -v grep || true
echo '---'
ss -tlnp | grep 18789 || true
echo '---'
ss -tlnp | grep 10809 || true
