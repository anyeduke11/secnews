#!/usr/bin/env bash
# v0.9.0 V5 — 构建 Mac DMG (前端产物 + 冻结后端 + Electron .app + hdiutil)
#
# 为什么 DMG 用 hdiutil 而不是 electron-builder 的 dmg target:
#   electron-builder 的 dmg-builder 会额外从 GitHub 拉 dmgbuild-bundle,
#   在本机网络不可达时会无输出挂起; `--dir` 打包 .app 全本地可复跑,
#   DMG 用 macOS 原生 hdiutil 生成等价产物。
#
# 用法:
#   bash scripts/build_v5_dmg.sh          # 产出 desktop/release/Hotspot-<version>.dmg
#   bash scripts/build_v5_dmg.sh --dir    # 只打包 .app (供冷启冒烟)
#
# 前置: frontend/node_modules、desktop/node_modules (Electron)、.venv + pyinstaller
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR_ONLY="${1:-}"
VERSION="$(node -p "require('$ROOT/desktop/package.json').version")"

# Electron 二进制下载源: 默认国内镜像 (GitHub releases 在部分网络下会 600s 超时);
# 海外/自定义镜像可显式覆盖: ELECTRON_MIRROR=... bash scripts/build_v5_dmg.sh
export ELECTRON_MIRROR="${ELECTRON_MIRROR:-https://npmmirror.com/mirrors/electron/}"

echo "[v5] 1/4 构建前端产物"
cd "$ROOT/frontend"
npm run build

echo "[v5] 2/4 冻结内嵌后端"
bash "$ROOT/scripts/build_v5_backend.sh"

echo "[v5] 3/4 打包 Electron .app"
cd "$ROOT/desktop"
if [[ ! -d node_modules ]]; then
  echo "[v5] 缺少 desktop/node_modules — 先在 desktop/ 执行:"
  echo "      ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/ npm install"
  exit 1
fi
npx electron-builder --mac --dir

APP_PATH="$(find "$ROOT/desktop/release" -maxdepth 2 -name "Hotspot.app" -type d | head -1)"
if [[ -z "$APP_PATH" ]]; then
  echo "[v5] 未找到 Hotspot.app" >&2
  exit 1
fi

if [[ "$DIR_ONLY" == "--dir" ]]; then
  echo "[v5] 完成 (.app only): $APP_PATH"
  exit 0
fi

echo "[v5] 4/4 生成 DMG"
hdiutil create \
  -volname "Hotspot" \
  -srcfolder "$APP_PATH" \
  -ov -format UDZO \
  "$ROOT/desktop/release/Hotspot-$VERSION.dmg"

ls -lh "$ROOT/desktop/release/Hotspot-$VERSION.dmg"
