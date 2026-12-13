# DEV_LOG 归档：DEV-0553 ~ DEV-0553

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 10:37 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0553] 2026-12-13 · v0.11.0 B4 FR-17：签名降级交付（D10=b）三文档 + 豁免登记

- **时间**: 2026-12-13 03:50–04:05
- **类型**: 文档交付（v0.11.0 B4，PRD FR-17；D10=b 裁决=未签名 DMG 降级交付+豁免登记，签名/公证留 v1.0.0）
- **关联文件**: `docs/v0.11.0/SIGNING_RUNBOOK.md`（新）、`docs/v0.11.0/INSTALL_UNNOTARIZED.md`（新）、`reviews/V0.11.0-FR17-EXEMPTION.md`（新）
- **问题描述**: DMG 无签名/公证，干净机 Gatekeeper 拦截即产品第一印象崩坏（R3）；D10=b 要求本版交付「可安装说明+演练文档+豁免登记」而非实际公证。
- **实现思路**: 三件套——① 签名流程 runbook（codesign 自底向上签 PyInstaller 树 → notarytool submit → log 下载 → staple → spctl 验证，六步序列 + entitlements 最小集 + v1.0.0 执行清单）；② 未签名安装说明（3 步：拖入 Applications → 右键打开绕过 Gatekeeper → curl /api/health 验证，FAQ 含「本地运行 ≠ 数据不出域」诚实声明）；③ 豁免登记表（构建可重复性引用 build_v5_dmg.sh 既有基线 0.9.0 267MB，本批零改动；干净机 checklist 3.1–3.8 待 owner 执行）。**外部事实纪律**：Apple 文档核实失败（developer.apple.com 域校验拒绝 + 搜索后端 401，写于 2026-12-13），runbook 顶部与豁免文件均标「未证实」+ 执行时官方复核要求，不按记忆伪造命令细节。
- **核心变更**: 纯文档三件，零代码；FR-17 的 B4 退出条件（安装说明+豁免登记+演练文档过审）由本批交付，notarized DMG 干净机双击留 v1.0.0。
- **测试验证**（实测）: 三文件行数与引用路径存在性核对（build_v5_dmg.sh / desktop/ 产物名 grep 命中）；豁免 checklist 3.1–3.8 均为可执行断言格式；`git status` 确认未触碰构建脚本。
- **潜在风险**: ① runbook 命令序列未经真机验证（无 Apple Developer 账号），v1.0.0 执行时须逐步官方文档复核——已在文档内显式声明；② 右键打开绕过步骤随 macOS 版本演进可能变化（Tahoe 系实测口径未知）；③ 干净机走查 checklist 依赖 owner 环境，未执行则 B6 发布门 FR-17 按「豁免登记成立」口径认。
