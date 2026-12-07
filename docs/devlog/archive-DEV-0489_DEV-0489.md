# DEV_LOG 归档：DEV-0489 ~ DEV-0489

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 00:38 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0489] topbar meta (主题+时钟) 换行档右靠

- **时间**: 2026-12-04
- **类型**: 前端顶栏布局微调批；无版本 bump
- **触发**: owner 圈选 `.sn-meta` ×3「位置迁移到右侧合适位置，美观合理」——≤1150 换行档下工具组整行下沉后，meta 紧跟面包屑靠左，右端空荡。
- **内容**: `shell.css` @1150 媒体块内 `.sentinel .sn-meta{margin-left:auto}` — 换行档钉第一行右端；**单行档不加** auto margin（会与 `.sn-toolbar` flex:1 抢自由空间导致工具组塌缩，实施时自查纠正）。
- **验证**: tsc 0 · vitest 114f/799t/0f · build 0 · e2e 19/19；6 档宽度探针（1440/1200/1100/850/640/390）：metaGapToRight = 顶栏 padding 精确值 (38/38/24/18/18/18) / metaOnRow1=true / searchW>60 不塌缩 / 溢出 0 / errs=0（截图 `/tmp/dev0489-w*.png`）。
- **挂账**: 无。
- **关联文件**: `frontend/src/shell/shell.css`
