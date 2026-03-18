#!/bin/bash
export HTTP_PROXY="http://127.0.0.1:10809"
export HTTPS_PROXY="http://127.0.0.1:10809"
export http_proxy="http://127.0.0.1:10809"
export https_proxy="http://127.0.0.1:10809"
export GLOBAL_AGENT_HTTP_PROXY="http://127.0.0.1:10809"
export GLOBAL_AGENT_HTTPS_PROXY="http://127.0.0.1:10809"
export PATH="/home/skottbie/.local/share/pnpm:/usr/local/bin:/usr/bin:/bin:$PATH"
openclaw models auth login-github-copilot
