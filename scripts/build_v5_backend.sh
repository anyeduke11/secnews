#!/usr/bin/env bash
# v0.9.0 V5 — 冻结内嵌后端 (PyInstaller onedir)
#
# 产物: desktop/backend-dist/hotspot-backend (+ _internal/)
# 依赖: .venv 内已安装 pyinstaller (6.22+)
# 说明: 运行时数据一律显式 --add-data (migrations/*.sql / backend/config /
#       仓库 config/llm.yaml / data/compliance / scripts/retention.json);
#       禁止 --collect-data backend — 会把开发库/日志打进包 (F5 B-V5)。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python3"

if [[ ! -x "$PY" ]]; then
  echo "[build_v5_backend] 缺少 $PY" >&2
  exit 1
fi
if ! "$PY" -m PyInstaller --version >/dev/null 2>&1; then
  echo "[build_v5_backend] 未安装 pyinstaller: $PY -m pip install pyinstaller" >&2
  exit 1
fi

cd "$ROOT"
"$PY" -m PyInstaller \
  --noconfirm --clean --onedir \
  --name hotspot-backend \
  --paths "$ROOT" \
  --collect-submodules backend \
  --collect-submodules uvicorn \
  --collect-submodules apscheduler \
  --exclude-module backend.tests \
  --exclude-module pytest \
  --add-data "$ROOT/backend/config:backend/config" \
  --add-data "$ROOT/backend/repository/migrations:backend/repository/migrations" \
  --add-data "$ROOT/backend/collectors/crawl_config.yaml:backend/collectors" \
  --add-data "$ROOT/config:config" \
  --add-data "$ROOT/data/compliance:data/compliance" \
  --add-data "$ROOT/scripts/retention.json:scripts" \
  --distpath "$ROOT/desktop/backend-dist" \
  --workpath "$ROOT/desktop/.build" \
  --specpath "$ROOT/desktop/.build" \
  "$ROOT/desktop/launcher.py"

# 安全闸 (F5 B-V5): 冻结包绝不允许夹带开发库/日志 (--collect-data 曾把
# backend/hotspot*.db 129M+113M 与 logs/ 打进 _internal; 本脚本改为显式 add-data)。
LEAK="$(find "$ROOT/desktop/backend-dist" -type f \( -name "*.db" -o -name "*.db-wal" -o -name "*.db-shm" -o -name "*.log" \) | head -5)"
if [[ -n "$LEAK" ]]; then
  echo "[build_v5_backend] 冻结包含数据库/日志, 拒绝出包:" >&2
  echo "$LEAK" >&2
  exit 1
fi

du -sh "$ROOT/desktop/backend-dist/hotspot-backend"
