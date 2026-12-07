# DEV_LOG 归档：DEV-0490 ~ DEV-0490

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 01:06 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0490] Lucide 图标系统：全站行内 SVG → name 化 Icon（外部会话改动，本会话登记收口）

- **时间**: 2026-12-04
- **类型**: 前端图标体系重构批；无版本 bump
- **来源**: 外部并行会话产出的工作区改动（81 文件 +364/−623 + 新增 `frontend/src/components/icons/`），非本会话发起；owner 裁决「保留并修复后分开提交」（承 DEV-0480 外部遗留先例）。
- **内容**:
  1. **图标注册表**: 新增 `components/icons/` — `IconGlyphs.tsx`（pinned Lucide ISC SVG 本地渲染，零运行时请求）+ `iconNames.ts`（IconName 联合类型）+ `LUCIDE_LICENSE.txt` + `README.md`。
  2. **Icon 原语 API 破坏性变更**: `primitives/Icon.tsx` 由 `<Icon size>{children-svg}</Icon>` → `<Icon name size className style strokeWidth>`；`Icon.test.tsx` 同步。
  3. **全站消费迁移**: 73 components + 6 primitives + 4 shell 文件行内 SVG 改 name 化调用（tsc 0 反证无漏改残留 children 式用法）。
  4. **侧栏导航图标**: `menuOf.ts` LAYER_DEFS 增 `icon: IconName`（radar/briefcase-business/library/settings）；`MenuNav.tsx` navitem 渲染 `<Icon className="sn-navicon"/>` + brandmark 改 `shield-check`；shell.css navitem 转 flex + `.sn-navicon` 透明度档。
- **本会话修复**: `AppShell.test.tsx` navitem textContent 断言加 `.trim()`（Icon 化后 JSX 缩进引入前导空白，守卫意图「4 项文本正确」不变）。
- **验证**: tsc 0 · vitest **114f/799t/0f**（修复前 1 failed = AppShell.test 空白断言）· build 0 · e2e **19/19**。
- **挂账**: ① IconName 注册表覆盖面 = 外部会话迁移时用到的图标集，新增图标须进 `iconNames.ts` + `IconGlyphs.tsx` 双登记；② 侧栏 navitem 图标为外部会话自加（NAV4 守卫只锁 layer/label/to，不锁 icon 字段，兼容）。
- **关联文件**: `frontend/src/components/icons/*`(新增) · `primitives/Icon.tsx`(+test) · 81 消费文件 · `shell/{menuOf.ts,MenuNav.tsx,shell.css,AppShell.test.tsx}`
