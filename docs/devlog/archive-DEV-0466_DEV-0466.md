# DEV_LOG 归档：DEV-0466 ~ DEV-0466

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-04 15:30 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0466] v0.9.0 V5: Mac DMG 分发 — Electron 壳 + 内嵌后端（PyInstaller onedir / 首启引导 / hdiutil）

- **时间**: 2026-12-02
- **类型**: 新增桌面分发层（`desktop/` + 2 个构建脚本）+ 构建依赖登记；**无 backend 业务代码改动、无版本 bump**（`backend/version.py` 仍 0.8.12）
- **关联模块**: desktop:electron（main / preload / setup）· desktop:launcher（PyInstaller 入口）· scripts:build_v5_backend / build_v5_dmg · backend:requirements-dev · docs:权威PRD / CHANGELOG
- **关联文件**: `desktop/main.js`（新增）/ `desktop/preload.js` / `desktop/setup.html` / `desktop/setup.js` / `desktop/launcher.py` / `desktop/package.json` / `desktop/package-lock.json` / `desktop/.gitignore` / `scripts/build_v5_backend.sh` / `scripts/build_v5_dmg.sh` / `backend/requirements-dev.txt` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V5 / `docs/CHANGELOG.md`
- **触发**: v0.9.0 goal V5（owner 2026-12-02「启动 Mac DMG 交付形态（Electron 壳 + 内嵌后端）」）+ PRD R14「V5 开工前做打包可行性核验，不可行即回报」。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| 壳 | Electron 45.6.0 主进程：首启 `setup.html`（token/proxy，可跳过）→ spawn 内嵌后端 → 健康检查 → 开主窗；菜单含首启配置/数据目录/后端日志；单实例锁；退出 SIGTERM→5s SIGKILL | 数据根 = `app.getPath('userData')`（`~/Library/Application Support/Hotspot`），可用 `HOTSPOT_DESKTOP_DATA_DIR` / `HOTSPOT_DESKTOP_CONFIG` 覆盖（冒烟与运维） |
| 同源 | Electron 内置 http server（127.0.0.1:8790）提供 `frontend/dist`，SPA 深链回退 index；`/api` `/mcp` 反代到后端 127.0.0.1:8791（pipe，含 SSE） | **偏差①**：不改后端加 StaticFiles/CORS（外科手术式），同源反代让前端相对路径零改动 |
| 后端 | `desktop/launcher.py`（uvicorn 单 worker）+ `scripts/build_v5_backend.sh`：PyInstaller 6.22 onedir，`--collect-submodules backend/uvicorn/apscheduler` + **显式 `--add-data`**（migrations / backend/config / 仓库 config / compliance / retention），产物 **285MB** | **偏差②**：onedir 结构为 `backend-dist/hotspot-backend/hotspot-backend`；主进程先探测开发产物、再回落 `resources/backend/...`（`electron .` 在部分启动方式下 `app.isPackaged=true`，不能只靠它分支）；**F5 回改**：`--collect-data backend` 曾把 `hotspot.db`(129M)+`hotspot-warm.db`(113M)+`logs/`(152M) 打进包 → 改显式清单 + 出包泄漏闸（`*.db`/`*.log` 即失败） |
| 数据 | 首次启动：userData 下空 SQLite 自动跑 migration 001-149（实测 2.45MB）；wiki 目录自动建 `items/concepts/digest/sources/schema` | 离线（proxy=off、无 token）首启不崩：采集源失败仅日志；引擎 fail-closed 由 V4 运行态卡红字呈现 |
| DMG | `scripts/build_v5_dmg.sh`：前端 build → 后端冻结 → `electron-builder --mac --dir` → `hdiutil create -format UDZO`，产物 **255MB** | **偏差③**：electron-builder 的 `dmg` target 会拉取外网 dmgbuild-bundle，本机无输出挂起 → 改 `--dir` + macOS 原生 hdiutil（等价产物）；**偏差④**：npm 12 默认拦截 install scripts（Electron 二进制未下载）→ `npm install-scripts approve electron` + `node node_modules/electron/install.js`（`ELECTRON_MIRROR` 国内镜像）；`package.json` 写入 `allowScripts` 固定该批准；**偏差⑤**：`ELECTRON_MIRROR` 在构建脚本默认国内镜像（GitHub releases 在本机 600s 超时），可用 env 覆盖 |

- **验证（门禁，附复跑命令）**:
  1. **冻结后端**: `bash scripts/build_v5_backend.sh` → **285MB**；`_internal/` 含 migrations / backend/config / `config/llm.yaml` / `data/compliance` / `scripts/retention.json`；出包闸确认无 `*.db` / `*.log`。
  2. **打包 .app 冷启动**（空数据目录 `/tmp/v5pkg2`，产物 `desktop/release/mac-arm64/Hotspot.app`）：`/api/health` → `status=ok`（db ok，空库自动迁移）；`http://127.0.0.1:8790/` → 200；`/work` → index.html（SPA 回退）；`/api/agent-engine/status` → `running=false, token_configured=false`；离线采集失败仅写入 `backend.log`，进程不崩。
  3. **DMG**: `desktop/release/Hotspot-0.9.0.dmg` **255MB**；`hdiutil attach -readonly` 挂载成功，含 `Hotspot.app/Contents/Resources/{web,backend}`。
  4. **业务回归**: 本批未改 backend 业务代码；沿用 V4 全量 `pytest 4,956 passed / 5 skipped`、`vitest 768 passed`、`generate_meta --check` OK。
- **Rule 12 fail loud（未验证/未达成，逐项披露）**:
  1. **未签名/未公证**：干净 macOS 双击安装可能被 Gatekeeper 拦截；「干净机双击」出口条件需 owner 在目标机验收，本批只证产物存在与本地冷启动。
  2. **联网全链未验证**：本机离线，「采集→知识 intake→run」需 owner 配置 token/proxy 后在目标机执行。
  3. **token 明文落盘**：`desktop-config.json`（0600）；后续可接 `safeStorage`。
  4. **体积**：DMG 255MB / .app 579MB（后端 285MB 未裁剪）。
  5. **无自动化测试**：Electron 主进程以真实冷启动冒烟取证（静态/健康/反代/深链），未建 Electron 测试框架。
  6. **crawl4ai/playwright 浏览器未打包**：依赖 Chromium 的源报 `FileNotFoundError` 后降级（不崩）；全源采集需构建机装 playwright 浏览器后重打包。
- **F5 复核（`reviews/B-V5.md`）**: A/B/C 成立、D 无法判定（pytest 全量未由 reviewer 重跑）、E 不成立（工作树无关未跟踪产物，不随本批提交）；**不成立 1 = 冻结包夹带开发库/日志**（`--collect-data` 把 129M+113M DB 与 152M logs 打进 `_internal`）→ 已改显式 `--add-data` + 出包泄漏闸，冻结包 729MB→285MB、DMG 344MB→255MB，冷启动复测通过。
- **收口判定**: V5 代码态与本地构建/冷启动已达成；F5 唯一实质问题（数据夹带）已回改并复测；签名与干净机验收归 owner。
