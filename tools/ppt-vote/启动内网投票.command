#!/bin/zsh
cd -- "${0:A:h}" || exit 1
for runtime in "$(command -v node)" /opt/homebrew/bin/node /usr/local/bin/node /Applications/ChatGPT.app/Contents/Resources/node; do
  if [[ -x "$runtime" && -f "$runtime" ]]; then
    exec "$runtime" ./vote.cjs --lan
  fi
done
echo '启动电脑需要 Node.js 18 或更新版本。也可以直接打开 HTML 文件离线投票。'
read -r 'answer?回车退出'
