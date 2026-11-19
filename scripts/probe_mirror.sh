#!/bin/bash
UA="Mozilla/5.0"
urls=(
"https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.5.3/examples/simple_trainer.py"
"https://ghproxy.net/https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.5.3/examples/simple_trainer.py"
"https://gh-proxy.com/https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.5.3/examples/simple_trainer.py"
"https://cdn.jsdelivr.net/gh/nerfstudio-project/gsplat@v1.5.3/examples/simple_trainer.py"
"https://gitee.com/explore"
)
for u in "${urls[@]}"; do
  code=$(timeout 15 curl -sL -A "$UA" -o /tmp/probe.out -w "%{http_code}:%{size_download}" "$u" 2>&1)
  echo "$code  <-  $u"
done
