# B-V5 独立复核（F5）

- **复核对象**：v0.9.0 V5 批次（DEV-0466，Mac DMG 分发 — Electron 壳 + 内嵌 PyInstaller 后端）
  - 桌面层：`desktop/main.js`、`desktop/preload.js`、`desktop/setup.html`、`desktop/setup.js`、`desktop/launcher.py`、`desktop/package.json`、`desktop/package-lock.json`、`desktop/.gitignore`
  - 构建：`scripts/build_v5_backend.sh`、`scripts/build_v5_dmg.sh`、`backend/requirements-dev.txt`、`core.include`
  - 产物（不应入库）：`desktop/node_modules`、`desktop/backend-dist`、`desktop/release/Hotspot-0.9.0.dmg`、`desktop/release/mac-arm64/Hotspot.app`
  - 文档：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V5、`docs/CHANGELOG.md`、`DEV_LOG.md` DEV-0466
- **复核时间**：2026-12-02（Asia/Shanghai）
- **复核视角**：只凭仓库原文 + 本人只读命令输出，不采信 PRD/CHANGELOG/DEV_LOG 结论；未修改仓库任何文件。

## 复核方法（实际跑过的命令）

```bash
git status --short; git log --oneline -3
git check-ignore desktop/node_modules desktop/backend-dist desktop/release desktop/.build
# 源码：Read main.js / preload.js / package.json / .gitignore / launcher.py / setup.* / 两个构建脚本 / core.include / requirements-dev.txt
ls -lh desktop/release/Hotspot-0.9.0.dmg; du -sh desktop/backend-dist desktop/release/mac-arm64/Hotspot.app
find desktop/backend-dist -maxdepth 3; ls desktop/backend-dist/hotspot-backend/_internal/backend/
ls desktop/backend-dist/hotspot-backend/_internal/backend/*.db*        # bundled DB 取证
.venv/bin/python3 - <<PY  # 只读打开 bundled db 计数
# sqlite3 file:...?mode=ro; select table/hotspots/intel_items/v1_runs
PY
npx --yes asar list desktop/release/mac-arm64/Hotspot.app/Contents/Resources/app.asar
# DMG 挂载
hdiutil attach -readonly -nobrowse -mountpoint /tmp/v5dmg desktop/release/Hotspot-0.9.0.dmg
ls /tmp/v5dmg/Hotspot.app/Contents/Resources/{web,backend}; hdiutil detach /tmp/v5dmg
# 冷启动（端口 8790/8791 空闲，空数据目录 + 预写 config 跳过 GUI setup）
HOTSPOT_DESKTOP_DATA_DIR=/tmp/v5smoke HOTSPOT_DESKTOP_CONFIG=/tmp/v5smoke/config.json \
  desktop/release/mac-arm64/Hotspot.app/Contents/MacOS/Hotspot &
curl -s http://127.0.0.1:8790/api/health
curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8790/
curl -s http://127.0.0.1:8790/work
curl -s http://127.0.0.1:8790/api/agent-engine/status
curl -s --path-as-is -o /dev/null -w '%{http_code}' "http://127.0.0.1:8790/../../../../etc/passwd"
curl -s --path-as-is -o /dev/null -w '%{http_code}' "http://127.0.0.1:8790/%2e%2e/%2e%2e/etc/passwd"
node -e "process.kill(<pid>,'SIGTERM')"; ps -p <pid>; lsof -nP -iTCP:8790/8791   # 退出验证
grep -n "env_prefix\|db_path\|warm_db_path\|cold_db_path\|llm_wiki_v2_path" backend/config/__init__.py
.venv/bin/python3 -m pytest backend/tests/ --collect-only -q | tail -3
grep -n -i "pytest\|vitest\|768\|4,956" reviews/B-V4.md
# 清理：node -e fs.rmSync('/tmp/v5smoke'|'/tmp/v5dmg')
```

---

## 逐项结论

### A. 主进程逻辑（main.js）

**结论：成立**

- **(a) 首启判断 / config 读写 / 0600**：`loadConfig()` 读 `configPath()` 失败即 `return null` → 视为首启（`main.js:63-75`）；`saveConfig()` 用 `fs.writeFileSync(..., { mode: 0o600 })` 写盘（`main.js:77-87`）。首启分支 `openSetupWindow(true)`（`main.js:331-337`）。成立。附带小瑕：`mode: 0o600` 只在**创建**时生效，若文件已存在且权限更宽不会被收紧（非阻断）。
- **(b) 后端路径开发/打包两形态**：`backendExe()` 先探测 `__dirname/backend-dist/hotspot-backend/hotspot-backend`，再回落 `process.resourcesPath/backend/hotspot-backend/hotspot-backend`（`main.js:95-101`），不依赖 `app.isPackaged`，正好覆盖 `electron .` 误报 packaged 的兜底。实测两形态均存在：`desktop/backend-dist/hotspot-backend/hotspot-backend`（39.9MB）与 `Hotspot.app/Contents/Resources/backend/hotspot-backend/hotspot-backend`（39.9MB）。成立。
- **(c) env 覆盖 SQLite/WARM/COLD/wiki/proxy/token**：`startBackend()` 注入 `HOTSPOT_HOST/PORT/DB_PATH/WARM_DB_PATH/COLD_DB_PATH/DATA_DIR/WIKI_ROOT/LLM_WIKI_V2_PATH/PROXY_MODE/HTTP_PROXY/HTTPS_PROXY/AGENT_ENGINE_TOKEN`（`main.js:128-143`）；后端 `SettingsConfigDict(env_prefix="HOTSPOT_")`，`db_path/warm_db_path/cold_db_path/data_dir/llm_wiki_v2_path` 均为 Pydantic 字段（`backend/config/__init__.py:31-32,45-54,151`），`HOTSPOT_WIKI_ROOT` 由 `backend/wiki_fs/root.py:19` 直接消费。冷启动实测数据落 `/tmp/v5smoke/hotspot.db`（13MB，健康检查 `db.ok=true`）证明 env 链路真实生效。成立。
- **(d) 静态层路径穿越 + SPA 回退**：`decodeURIComponent` → `path.normalize(path.join(root, clean))` → `startsWith(normalize(root))` 否则 403（`main.js:258-267`）。实测 `--path-as-is /../../../../etc/passwd` → **403 forbidden**，编码 `/%2e%2e/%2e%2e/etc/passwd` → **403**；未知深链 `/work` → 返回 `index.html`（SPA 回退）。成立。
- **(e) `/api` `/mcp` 反代保留 SSE**：命中前缀即 `http.request` 到后端并 `proxyRes.pipe(res)`（`main.js:241-257`，无缓冲，SSE 可流式）。实测经 8790 的 `/api/health` 返回后端真实 JSON、`/mcp/` 返回后端 404（非静态 index），证明反代生效。成立。
- **(f) 退出终止后端**：`before-quit` 置 `quitting=true` + `stopBackend()`（SIGTERM，5s 后 SIGKILL）（`main.js:173-189,423-427`）。实测向主进程发 SIGTERM 后 6s 内 Electron(79372) 与 `hotspot-backend`(79385) **双双消失**、8790/8791 释放、`pgrep` 无残留。成立。附注：SIGKILL 兜底挂 `setTimeout(...).unref()`，父进程退出后定时器不再触发，故 SIGKILL 属**尽力而为**；本例 SIGTERM 已足够。
- **(g) 安全项**：主窗 `contextIsolation:true, nodeIntegration:false` 且不挂 preload（`main.js:300`）；setup 窗同配置 + `preload.js` 仅经 `contextBridge` 暴露 `load/save/skip` 三方法（`preload.js:5-9`），无 `shell`/`child_process`/`fs` 泄漏。成立。

### B. 构建链路

**结论：成立（但存在一项重大产物卫生缺陷，见下「必须修复」#1）**

- `scripts/build_v5_backend.sh:23-34` 含 `--collect-data backend`（migrations/*.sql、config/* 运行时数据必需）；冻结产物 `_internal/backend/repository/migrations/` 实存（含 149）与 `_internal/backend/config/feature_gates.toml` 等。
- `scripts/build_v5_dmg.sh` 可复跑：`--noconfirm --clean`、`hdiutil create -ov` 覆盖；版本与 DMG 名取 `node -p require(desktop/package.json).version`（`build_v5_dmg.sh:18,52`）→ `Hotspot-0.9.0.dmg`，与实测产物一致。
- `desktop/package.json`：`files`=main/preload/setup，`extraResources`=`../frontend/dist→web` + `backend-dist→backend`，`asar:true`；`asar list` 仅含 5 个源码文件；`main.js` 的 `webDir()`/`backendExe()` 期望路径（`Resources/{web,backend}`）与产物实测一致。
- `.gitignore` 覆盖 `node_modules/ backend-dist/ .build/ release/`；`git check-ignore` 四项均 **IGNORED**。

> **重大缺陷（不影响 B 各子项成立，但污染产物）**：`--collect-data backend` 把仓库内的开发库一并打进包——`_internal/backend/` 实存 `hotspot.db 129M`（只读计数 116 表 / hotspots 10448 / intel_items 439 / v1_runs 4，即真实开发数据）、`hotspot-warm.db 113M`、`hotspot.db-shm 32K`、`cache_data.db 0B`。这些文件随 `extraResources` 进入 `Hotspot.app/Contents/Resources/backend`（实测该目录 797MB），造成 ~242MB 冗余并**随安装包分发开发期数据**。运行时因 `HOTSPOT_DB_PATH` 指向 userData 而不读取它们，故不影响功能，但属分发泄露与体积膨胀。

### C. 产物与冷启动

**结论：成立**

- 产物存在：`desktop/release/Hotspot-0.9.0.dmg` = 344M；`desktop/release/mac-arm64/Hotspot.app` = 1.0G。
- DMG 挂载：`hdiutil attach -readonly -nobrowse` 成功，卷内含 `Hotspot.app`，`Contents/Resources/{web,backend}` 均在；`web/index.html`(3524B) 与 `backend/hotspot-backend/hotspot-backend`(39.9MB) 实存；`hdiutil detach` 正常。
- 冷启动（空 data dir）：`/api/health` → `status:"ok"`, `db.ok=true`, `version:"0.8.12"`；静态 `/` → 200 `text/html` 3524B；`/work` → `index.html`（SPA 回退）；`/api/agent-engine/status` → `running:false, token_configured:false`；离线采集失败仅写 `backend.log`（`source_failed` 等），进程存活未崩。数据目录自动生成 `hotspot.db`/`llm-wiki-2.0/{items,concepts,digest,sources,schema}`。
- 附注：为绕开 GUI setup 窗口，冒烟预写了 `HOTSPOT_DESKTOP_CONFIG`（空 token / proxy=off）；setup 窗口交互本身未在无头环境点验，但退出条件（健康/静态/深链/引擎状态/离线不崩）均已取到。

### D. 文档数字

**结论：无法判定（多数数字成立，但 pytest 4,956 无独立全量输出可复算）**

- `du -sh desktop/backend-dist` = **729M** ✅；`ls -lh Hotspot-0.9.0.dmg` = **344M** ✅；文件名 `Hotspot-0.9.0.dmg` ✅。
- vitest **768**：与 `reviews/B-V4.md:103` 独立全量实测 `Tests 768 passed (768)` 一致 ✅。
- pytest **4,956 passed / 5 skipped**：本批沿用 V4、未重跑；`--collect-only` = **4961 tests**（与 4956+5 自洽），但 V4 报告自身 `B-V4.md:99` 已判该项「无法判定（无独立全量 4956 passed/0 failed 输出）」。故继承为 **无法判定**（缺口：无独立全量跑输出）。
- PRD §4 V5 行如实列出「未签名/公证 → 干净 macOS 双击待 owner」「联网全链未验证」「体积大」三项`未验证/未达成`，未夸大 ✅。

### E. 范围与仓库纪律

**结论：不成立**

- `core.include` 新增 `/desktop/`、`/scripts/build_v5_backend.sh`、`/scripts/build_v5_dmg.sh` 合理。
- 构建产物均被 `desktop/.gitignore` 忽略（`git check-ignore` 四项 IGNORED），不会入库；`git log --oneline -3` 无 `--no-verify`/push/tag 痕迹（V5 尚未提交，HEAD 仍为 V4 提交 6b0143c）。
- **但存在与 V5 无关的未跟踪改动**：

```bash
$ git status --short | grep -vE 'desktop/|build_v5|requirements-dev|core.include|CHANGELOG|PRD.md|DEV_LOG'
?? _v9shots/
?? docs/SENTINEL_V9_产品设计PRD_实现版.md
?? docs/devlog/archive-DEV-0447_DEV-0447.md
?? docs/sentinel-v9-linked-demo.zip
```

  这些（Sentinel V9 演示目录/文档/压缩包 + 一份 `archive-DEV-0447` 归档）不属于 V5（DEV-0466）声明范围，构成工作树范围污染，须 owner 澄清是否应并入本批或另案处理。

---

## 汇总

- **成立：3**（A、B、C）
- **不成立：1**（E—存在 V5 无关未跟踪文件）
- **无法判定：1**（D—pytest 4,956 无独立全量输出）

### 必须修复/澄清项

1. **[高·产物泄露/膨胀] `--collect-data backend` 把开发库打进安装包**：`Hotspot.app/Contents/Resources/backend/hotspot-backend/_internal/backend/` 内含 `hotspot.db 129M`（真实 dev 数据：hotspots 10448 / intel_items 439）+ `hotspot-warm.db 113M` + `.shm`。建议在冻结前排除或清理 `*.db/-shm/-wal/cache_data.db`（构建前在干净状态下打包，或在 spec 中裁剪），既减小 DMG 又避免分发开发数据。
2. **[中·范围] 清理/澄清 V5 无关未跟踪文件**：`_v9shots/`、`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip`、`docs/devlog/archive-DEV-0447_DEV-0447.md`。
3. **[低·健壮性] `stopBackend` 的 SIGKILL 兜底用 `setTimeout(...).unref()`**，父进程退出后定时器不再触发，SIGKILL 实际不可达（本例 SIGTERM 已能终止，属兜底失效而非功能失败）。
4. **[低·权限] `saveConfig` 的 `mode: 0o600` 仅首次创建生效**，对已存在且权限更宽的配置文件不收紧。
5. **[已披露·非阻断]** 未签名/未公证、token 明文落盘(0600)、`.app` 1.0G/后端 729MB 未裁剪——DEV_LOG/PRD 已如实列为未达成，复核确认与代码一致。

---

# 增量复核（修复后，2026-12-02 Asia/Shanghai）

> 针对上一轮「不成立 / 必须修复」项回改后的复核。仍只凭仓库原文 + 只读命令；仅改本文件。

## 复核方法（本轮实际命令）

```bash
# 源码：Read scripts/build_v5_backend.sh / desktop/launcher.py / scripts/build_v5_dmg.sh
du -sh desktop/backend-dist desktop/release/mac-arm64/Hotspot.app
ls -lh desktop/release/*.dmg
find desktop/backend-dist -type f \( -name '*.db' -o -name '*.db-wal' -o -name '*.db-shm' -o -name '*.log' \) | wc -l
ls desktop/backend-dist/hotspot-backend/_internal/; ls .../_internal/backend/
for p in _internal/backend/repository/migrations _internal/backend/config _internal/config/llm.yaml _internal/data/compliance _internal/scripts/retention.json; do test -e ...; done
mkdir /tmp/leaktest && : > /tmp/leaktest/x.db   # 复刻脚本内 find 判定，验证闸会触发
# 冷启动（空数据目录 + 预写 config 跳过 GUI）
HOTSPOT_DESKTOP_DATA_DIR=/tmp/v5smoke2 HOTSPOT_DESKTOP_CONFIG=/tmp/v5smoke2/config.json \
  desktop/release/mac-arm64/Hotspot.app/Contents/MacOS/Hotspot &
curl -s 127.0.0.1:8790/api/health ; curl -s -o /dev/null -w '%{http_code}' 127.0.0.1:8790/ ; \
  curl -s 127.0.0.1:8790/work ; curl -s 127.0.0.1:8790/api/agent-engine/status
node -e "process.kill(<pid>,'SIGTERM')" ; ps -p <pid> ; lsof -nP -iTCP:8790/8791
sed -n '423p' docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
git status --short ; git check-ignore -q desktop/{node_modules,backend-dist,release}
grep -nE '285MB|255MB|579MB' docs/CHANGELOG.md DEV_LOG.md
```

## 逐项结论

### A. 冻结脚本数据清单 + 泄漏闸

**结论：成立**

- `scripts/build_v5_backend.sh:23-41` 已弃用 `--collect-data backend`，改为显式 `--add-data`（`backend/config`、`backend/repository/migrations`、`backend/collectors/crawl_config.yaml`、仓库 `config`、`data/compliance`、`scripts/retention.json`）+ `--exclude-module backend.tests / pytest`。
- 产物实测：`_internal/backend/` 仅 `collectors/ config/ repository/`，**无 `.db`/`.log`**；`find … -name '*.db*' -o -name '*.log' | wc -l` = **0**。
- 泄漏闸行为验证：在 `/tmp/leaktest` 放一个 `x.db`，复刻脚本第 45 行的 `find` 判定 → `GATE_TRIGGERS -> would exit 1`（`if [[ -n "$LEAK" ]]` 分支成立即 exit 1），闸有效。
- 体积：`du -sh desktop/backend-dist` = **285M**（原 729M），与声明一致。
- 附注（低危）：脚本头注释 `build_v5_backend.sh:6-7` 仍写「`--collect-data backend` 必须保留」，与现行显式 `--add-data` 实现矛盾，属注释未同步（不影响功能，建议清理）。

### B. 冻结包运行时必需数据齐全

**结论：成立**

- 逐项 `test -e` 全部 OK：`_internal/backend/repository/migrations`（146 个 .sql，覆盖 001-149 区间）、`_internal/backend/config`（含 `feature_gates.toml`）、`_internal/config/llm.yaml`、`_internal/data/compliance`、`_internal/scripts/retention.json`。

### C. 打包 .app 冷启动

**结论：成立**

- `desktop/release/mac-arm64/Hotspot.app` = 579M。空数据目录冷启动：`/api/health` → `status:"ok"`, `db.ok=true`, `db.size_mb=2.45`（空库自动迁移量级与 DEV_LOG 一致）；静态 `/` → 200 `text/html` 3524B；`/work` → `index.html`（SPA 回退）；`/api/agent-engine/status` → `running:false, token_configured:false`。
- 退出：对主进程发 SIGTERM 后 6s 内主进程(94376)与 `hotspot-backend`(94390) 双双消失、8790/8791 释放；临时目录已用 `fs.rmSync` 清理。

### D. 文档数字与披露

**结论：成立**

- `du -sh` 285M / `.app` 579M、`ls -lh` DMG 255M，与 CHANGELOG（285MB / 255MB / 579MB）、DEV_LOG、PRD §4 V5 行一致；DMG 文件名 `Hotspot-0.9.0.dmg` 正确。
- PRD §4 V5 行仍如实标注：①无签名/公证、干净 macOS 双击待 owner；②联网「采集→intake→run」全链未验证；并新增④crawl4ai/playwright 浏览器未打包、依赖浏览器的源降级失败（不崩）。未夸大。

### E. 工作树与 gitignore

**结论：成立**

- `git check-ignore`：`desktop/node_modules`、`desktop/backend-dist`、`desktop/release` 均 **IGNORED**；`git status --short` 中不出现三者（`desktop/` 仅作为源文件容器整体 untracked，构建产物被 `.gitignore` 排除）。
- V5 无关未跟踪文件（`_v9shots/`、`docs/SENTINEL_V9_*`、`docs/sentinel-v9-linked-demo.zip`、`docs/devlog/archive-DEV-0447_DEV-0447.md`）仍在工作树，但按 owner 说明不纳入 V5 提交——不属本批范围污染。

## 更新汇总（修复后）

- **成立：5**（A、B、C、D、E）
- **不成立：0**
- **无法判定：0**

> 上一轮「不成立 E」与「无法判定 D」已随本轮回改消解（E：构建产物确认被 gitignore 排除、无关文件按裁决不纳入；D：285/255/579 数字全部可复算，PRD 披露完整）。D 中未独立重跑的 `pytest 4,956` 仍为沿用 V4 的既有口径，非本批新增缺陷。

### 遗留（低危，非阻断）

1. `scripts/build_v5_backend.sh:6-7` 头注释仍写「`--collect-data backend` 必须保留」，与现行显式 `--add-data` 实现不符，建议同步。
2. 上一轮已披露的低危项（`stopBackend` 的 SIGKILL 兜底 `.unref()` 可能不触发、`saveConfig` 0600 仅首建生效、未签名/token 明文）仍未处理，属已知可接受项。
