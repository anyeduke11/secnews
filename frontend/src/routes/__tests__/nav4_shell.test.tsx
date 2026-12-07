/**
 * NAV 壳守卫 (V9-B2 NAV4 口径, 裁决留痕: docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md §5)
 *
 * 方向锁演进: 2026-09-13 四菜单 → 2026-12-01 owner 裁决 R4 三菜单 →
 * 2026-12-02 V9-B2 owner 再裁决回到 **四菜单** (资讯雷达 / · 工作台 /work ·
 * 知识库 /knowledge · 设置 /settings), 并把壳形态从「顶部报头 + 吸顶圆条」
 * 整体迁到 V9 demo 的 232px 暗色侧栏 + 60px sticky 顶栏 (demo 桌面**层叠生效**档,
 * L54-L56 后置顶层 refinement (L57 为独立 @media) 顶掉 L8/L9/L10 的 236px/72px/1500px 死声明, 见 DEV-0470)。
 * 只改导航层, 不动路由树: /action /deep /report /tags /search 等旧路径全部保留直达,
 * /judge → /, /cases → /action, /work/graph → /knowledge/graph 重定向不变。
 * 任何会话想再改一级菜单数量 / 退回顶部报头壳 / 复活平行入口, 此测试先红。
 */

import { describe, it, expect } from "vitest";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = process.cwd();
const ROUTES_TSX = readFileSync(join(ROOT, "src/routes/index.tsx"), "utf-8");
const LAZY_TS = readFileSync(join(ROOT, "src/routes/lazy-imports.ts"), "utf-8");
// B2 (2026-11-17): 壳本体按五层架构拆入 src/shell/ (types/menuOf/pipe/PipeBar/MenuNav/AppShell),
// components/sentinel/SentinelShell.tsx 曾降为 4 导出的兼容桥。
// B8-a (2026-11-19): 6 处旧 import 已全量改指, 兼容桥物理删除 —— 本守卫的壳源码集合不变,
// 断言条目与强度不变 (源码方向锁);
// 运行时行为 (tab 高亮 / chips 顺序 / gate 过滤 / 收起持久化) 由 shell/AppShell.test.tsx 覆盖。
const SHELL_FILES = ["types.ts", "menuOf.ts", "pipe.tsx", "PipeBar.tsx", "MenuNav.tsx", "AppShell.tsx"];
const SHELL_TSX = SHELL_FILES
  .map(f => readFileSync(join(ROOT, "src/shell", f), "utf-8"))
  .join("\n");
// B8-c (2026-11-19): 设置域 API 单体 (api/settings.ts 847 行) 拆为薄 barrel + settings/* 子模块,
// B9-a (2026-11-19): 子模块由 11 个按业务域合并为 5 个 —— 守卫对"域模块集合"整体断言
// (条目与强度不变)。
const SETTINGS_MODULES = [
  "core.ts", "ops.ts", "security.ts", "intelligence.ts", "knowledge.ts",
];
// B6-d (2026-11-19): 壳层样式与资讯域样式已拆为两文件, 守卫按"拼接整体"断言 (条目与强度不变)
const SHELL_CSS = readFileSync(join(ROOT, "src/shell/shell.css"), "utf-8");
const SENTINEL_CSS_FILE = readFileSync(join(ROOT, "src/components/sentinel/sentinel.css"), "utf-8");
const SENTINEL_CSS = `${SHELL_CSS}\n${SENTINEL_CSS_FILE}`;
const THEME_CONTEXT = readFileSync(join(ROOT, "src/contexts/ThemeContext.tsx"), "utf-8");
const INDEX_CSS = readFileSync(join(ROOT, "src/index.css"), "utf-8");
// B1 (2026-11-17): :root 变量已迁至 tokens/tokens.css, 守卫按"全局 CSS"整体断言
const TOKENS_CSS = readFileSync(join(ROOT, "src/tokens/tokens.css"), "utf-8");
const GLOBAL_CSS = `${INDEX_CSS}\n${TOKENS_CSS}`;
const LAYOUT_TSX = readFileSync(join(ROOT, "src/components/PageLayout.tsx"), "utf-8");

/** 取路由声明所在行 (本项目路由 element 单行书写) */
function routeLine(path: string): string | undefined {
  return ROUTES_TSX.split("\n").find(l => l.includes(`path="${path}"`));
}

describe("NAV4 (V9-B2): 四菜单 SentinelShell", () => {
  const menus: Array<[string, string, RegExp]> = [
    ["/", "data", /SentinelHomePage/],
    ["/work", "work", /WorkbenchPage/],
    ["/knowledge", "knowledge", /KnowledgePage/],
    ["/settings", "settings", /SettingsPage/],
  ];
  for (const [path, _layer, pageRe] of menus) {
    it(`${path} 必须由对应页面承载`, () => {
      const line = routeLine(path);
      expect(line).toBeTruthy();
      if (line) expect(line).toMatch(pageRe);
    });
  }

  it("旧直达路由保留 (V9-B2: 只改导航层, 不动路由树)", () => {
    for (const [path, pageRe] of [
      ["/action", /SentinelActionPage/],
    ] as Array<[string, RegExp]>) {
      const line = routeLine(path);
      expect(line).toBeTruthy();
      if (line) expect(line).toMatch(pageRe);
    }
  });

  it("SentinelShell 四菜单导航必须指向 / /work /knowledge /settings, 且无 action tab", () => {
    const block = /const LAYER_DEFS[\s\S]*?^\];/m.exec(SHELL_TSX);
    expect(block).toBeTruthy();
    if (block) {
      // 一级入口数量硬门 = 4 (owner 2026-12-02 再裁决, 第 5 个需再裁决)
      expect(block[0].match(/layer: '/g)).toHaveLength(4);
      expect(block[0]).toMatch(/layer: 'data',[^\n]*to: '\/'/);
      expect(block[0]).toMatch(/layer: 'work',[^\n]*to: '\/work'/);
      expect(block[0]).toMatch(/layer: 'knowledge',[^\n]*to: '\/knowledge'/);
      expect(block[0]).toMatch(/layer: 'settings',[^\n]*to: '\/settings'/);
      // 侧栏自上而下顺序锁: 资讯雷达 → 工作台 → 知识库 → 设置
      expect(block[0]).toMatch(/layer: 'data',[\s\S]*layer: 'work',[\s\S]*layer: 'knowledge',[\s\S]*layer: 'settings',/);
      // 行动不设一级入口 (2026-09-13 裁决: 同一对象不在两个一级菜单里各出现一次)
      expect(block[0]).not.toMatch(/layer: 'action',/);
      // 旧三层映射必须消失
      expect(block[0]).not.toMatch(/to: '\/judge'/);
    }
  });

  it("menuOf() 必须覆盖 27 条路由归属 (无 null 悬空)", () => {
    const menuOfBlock = /export function menuOf[\s\S]*?^\}/m.exec(SHELL_TSX);
    expect(menuOfBlock).toBeTruthy();
    // 至少覆盖关键路径前缀
    const src = menuOfBlock?.[0] ?? "";
    expect(src).toContain("pathname.startsWith('/knowledge')");
    expect(src).toContain("pathname.startsWith('/action')");
    expect(src).toContain("pathname.startsWith('/settings')");
    expect(src).toContain("pathname.startsWith('/secnews')");
  });
});

describe("NAV4 §5: 旧路径重定向 (透传 query)", () => {
  it("路由表 1 path 1 声明 (P0-8/E10 审计验收: 双声明时扁平 redirect 先匹配胜出, 后者永不可达)", () => {
    // 提取全部 path="..." 声明 (含条件渲染块内的), 每 path 必须恰好出现一次
    const paths = [...ROUTES_TSX.matchAll(/path="([^"]+)"/g)].map(m => m[1]);
    const seen = new Map<string, number>();
    for (const p of paths) seen.set(p, (seen.get(p) ?? 0) + 1);
    const dupes = [...seen.entries()].filter(([, n]) => n > 1);
    expect(dupes, `以下 path 声明了多次: ${dupes.map(([p, n]) => `${p}×${n}`).join(", ")}`).toEqual([]);
  });

  it("/judge → / (QueryRedirect 透传 query)", () => {
    const line = routeLine("/judge");
    expect(line).toBeTruthy();
    expect(line).toContain("QueryRedirect");
    expect(line).toContain('to="/"');
  });

  it("/cases → /action (QueryRedirect 透传 query)", () => {
    const line = routeLine("/cases");
    expect(line).toBeTruthy();
    expect(line).toContain("QueryRedirect");
    expect(line).toContain('to="/action"');
  });

  it("/judge/graph → /knowledge/graph (301 redirect)", () => {
    const line = routeLine("/judge/graph");
    expect(line).toBeTruthy();
    expect(line).toContain("/knowledge/graph");
  });

  it("/knowledge/graph 必须由 SentinelGraphPage 承载", () => {
    const line = routeLine("/knowledge/graph");
    expect(line).toBeTruthy();
    expect(line).toMatch(/SentinelGraphPage/);
  });
});

describe("NAV4 §4 (V9-B2): 页面壳高亮归属", () => {
  const expectLayer: Array<[string, string]> = [
    ["src/components/sentinel/SentinelHomePage.tsx", 'layer="data"'],
    ["src/components/sentinel/SentinelActionPage.tsx", 'layer="work"'],
    ["src/components/sentinel/WorkbenchPage.tsx", 'layer="work"'],
    ["src/components/sentinel/SentinelGraphPage.tsx", 'layer="knowledge"'],
    ["src/components/v1/CaseDetailPage.tsx", 'layer="work"'],
  ];
  for (const [file, layer] of expectLayer) {
    it(`${file} 必须使用 ${layer}`, () => {
      const src = readFileSync(join(ROOT, file), "utf-8");
      expect(src).toContain("<SentinelShell");
      expect(src).toContain(layer);
    });
  }
});

describe("NAV4 §5: SecNewsShell 拆挂 (6 视图 + redirect)", () => {
  it("SecNewsShell 不再被 routes/index.tsx 路由引用 (退役过渡)", () => {
    expect(ROUTES_TSX).not.toMatch(/<P\.SecNewsShell\s*\/>/);
    expect(ROUTES_TSX).not.toMatch(/<Route\s+path="\/secnews"\s+element=.*SecNewsShell/);
  });

  it("/secnews index → / (C-1/D5: 旧 feed 首页并入资讯雷达)", () => {
    const line = ROUTES_TSX.split("\n").find(l => l.includes('path="/secnews"'));
    expect(line).toBeTruthy();
    expect(line).toMatch(/Navigate.*"\/"/);
  });

  const directRoutes: Array<[string, RegExp]> = [
    ["/secnews/pipeline", /SecNewsPipeline/],
    ["/secnews/analytics", /SecNewsAnalytics/],
    ["/secnews/observability", /SecNewsObservability/],
  ];
  for (const [path, pageRe] of directRoutes) {
    it(`${path} 必须直接挂 PageLayout, 由对应页面承载`, () => {
      const line = routeLine(path);
      expect(line).toBeTruthy();
      expect(line).toMatch(pageRe);
      expect(line).not.toMatch(/SecNewsShell/);
    });
  }

  // C-1 (v0.9.0 R2 / D5): 无入口页降级为重定向 — 页面组件已删, 不得复活
  const c1Redirects: Array<[string, string]> = [
    ["/secnews/feed", "/"],
    ["/secnews/knowledge", "/knowledge"],
    ["/secnews/analyze", "/action"],
    ["/knowledge/khub", "/knowledge"],
    ["/knowledge/heatmap", "/knowledge"],
    ["/extract", "/tags"],
    ["/reader/:id", "/knowledge/deep-read/"],
  ];
  for (const [path, target] of c1Redirects) {
    it(`C-1/D5: ${path} 必须保留重定向 → ${target}`, () => {
      const line = routeLine(path);
      expect(line, `路由 ${path} 缺失`).toBeTruthy();
      if (path === "/reader/:id") {
        // 参数重定向由 DeepReadRedirect 生成目标, 目标字面量在组件定义里
        expect(line).toContain("DeepReadRedirect");
        expect(ROUTES_TSX).toContain("/knowledge/deep-read/");
      } else {
        expect(line).toContain(target);
        expect(line, `${path} 又挂了真实页面`).toMatch(/Navigate|QueryRedirect/);
      }
    });
  }

  it("C-1/D5: 七个已删页面组件不得在 routes 层复活 (lazy export 已清)", () => {
    for (const name of ["SecNewsFeed", "SecNewsKnowledge", "SecNewsAnalyze", "ExtractPage", "KnowledgeHubPage", "AttentionHeatmap", "DeepReaderPage"]) {
      expect(LAZY_TS).not.toMatch(new RegExp(`export const ${name}\\b`));
    }
  });

  const redirectedRoutes = ["/secnews/image", "/secnews/settings"];
  for (const path of redirectedRoutes) {
    it(`${path} 必须 redirect 到 /settings (永久合并)`, () => {
      const line = routeLine(path);
      expect(line).toBeTruthy();
      expect(line).toContain("/settings");
    });
  }
});

describe("P2 死代码清理: 更多菜单物理删除, 不得复活", () => {
  it("SentinelMoreMenu 函数已删除", () => {
    expect(SHELL_TSX).not.toMatch(/function\s+SentinelMoreMenu\s*\(/);
  });

  it("UTILITY_GROUPS 常量已删除", () => {
    expect(SHELL_TSX).not.toMatch(/const\s+UTILITY_GROUPS/);
  });

  it("SentinelShell 不再 import Link (更多菜单用过的唯一消费者)", () => {
    expect(SHELL_TSX).not.toMatch(/import\s+[^;]*\bLink\b[^;]*from\s+['"]react-router-dom['"]/);
  });

  it("sentinel.css 已清 .sn-more / .sn-menu 孤儿样式", () => {
    expect(SENTINEL_CSS).not.toMatch(/\.sn-more\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sn-menu\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sn-menu-item\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sn-menu-note\b/);
  });

  it("PageLayout 注释明确写「更多菜单物理删除」字样 (新人接手护栏)", () => {
    expect(LAYOUT_TSX).toMatch(/更多菜单.*物理删除/);
  });
});

describe("P2 纸面版 theme 入口接入", () => {
  it("ThemeMode 三态扩展: light / dark / paper", () => {
    expect(THEME_CONTEXT).toMatch(/type\s+ThemeMode\s*=\s*['"]dark['"]\s*\|\s*['"]light['"]\s*\|\s*['"]paper['"]/);
  });

  it("ThemeContext 暴露 cycleTheme (三态轮换)", () => {
    expect(THEME_CONTEXT).toMatch(/cycleTheme\s*:\s*\(\)\s*=>\s*void/);
    expect(THEME_CONTEXT).toMatch(/const\s+cycleTheme\s*=\s*useCallback/);
  });

  it("全局 :root[data-theme=\"paper\"] 块已加 (暖米黄纸底 + 衬线字体)", () => {
    expect(GLOBAL_CSS).toMatch(/:root\[data-theme=['"]paper['"]\]\s*\{/);
    expect(GLOBAL_CSS).toMatch(/--font-serif/);
  });

  it("SentinelShell 主题按钮改为 cycleTheme + 三 svg 显隐", () => {
    expect(SHELL_TSX).toMatch(/cycleTheme/);
    expect(SHELL_TSX).toMatch(/tb-paper/);
    expect(SHELL_TSX).toMatch(/theme === 'paper'/);
  });

  it("paper 主题覆写 sentinel 控件色 token (readmore/empty-cta; DEV-0487: sticky 控制条已收编顶栏, 负向守卫防复活)", () => {
    expect(SENTINEL_CSS).not.toMatch(/\.controlbar/);
    expect(SENTINEL_CSS).toMatch(/html\[data-theme=['"]paper['"]\]\s+\.sentinel\s+\.readmore/);
    expect(SENTINEL_CSS).toMatch(/html\[data-theme=['"]paper['"]\]\s+\.sentinel\s+\.empty-cta/);
  });
});

describe("NAV4 P3 (2026-09-13): 临时页面 /maint /knowledge/canvas 注册与归属", () => {
  it("/maint 路由声明存在 (设置菜单「扩展域」段)", () => {
    const line = ROUTES_TSX.split("\n").find(l => l.includes('path="/maint"'));
    expect(line).toBeTruthy();
  });

  it("DEV-0295: /knowledge/canvas 已退役 — 重定向 /knowledge/graph (demo 页删除, InfiniteCanvas 组件保留)", () => {
    const line = ROUTES_TSX.split("\n").find(l => l.includes('path="/knowledge/canvas"'));
    expect(line).toContain('QueryRedirect');
    expect(line).toContain('/knowledge/graph');
    // 页面组件物理删除
    expect(existsSync(join(ROOT, "src/components/KnowledgeCanvasPage.tsx"))).toBe(false);
    // 菜单不再有「画布」入口
    expect(SHELL_TSX).not.toMatch(/label:\s*['"]画布['"]/);
  });

  it("menuOf() 识别 /maint → settings", () => {
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/maint['"]\)/);
  });

  // B3 (2026-11-17): 端点 URL 从组件迁入域 API 模块 (FRONTEND_REWRITE_V1_PLAN §5),
  // 守卫改为双向断言: 组件走域模块 (不得直调 lib/api) + 域模块仍含 3 个真实端点。
  // B8-c (2026-11-19): api/settings.ts 拆为薄 barrel + settings/* 子模块 (G5 缺口),
  // 端点正文落在子模块内 → 守卫改为对"域模块集合"整体断言 (条目与强度不变, 同 B6-d CSS 先例)。
  it("MaintPage 走 /api/maintenance/* 真实端点 (3 工具卡映射, 经 api/settings 域模块)", () => {
    const maint = readFileSync(join(ROOT, "src/components/MaintPage.tsx"), "utf-8");
    expect(maint).toMatch(/from ['"]\.\.\/api\/settings['"]/);
    expect(maint).not.toMatch(/from ['"]\.\.\/lib\/api['"]/);

    const domain = readFileSync(join(ROOT, "src/api/settings.ts"), "utf-8")
      + SETTINGS_MODULES.map(f => readFileSync(join(ROOT, "src/api/settings", f), "utf-8")).join("\n");
    expect(domain).toMatch(/\/api\/maintenance\/health/);
    expect(domain).toMatch(/\/api\/maintenance\/vacuum/);
    expect(domain).toMatch(/\/api\/maintenance\/cleanup/);
    // v0.8.8 C2.1: 备份卡整块退役 (端点随 backup_service 一并删除)
    expect(domain).not.toMatch(/\/api\/maintenance\/backups/);
    expect(domain).not.toMatch(/\/api\/maintenance\/backup-verify/);
  });
});

describe("NAV4 §5: menuOf 全分支归属守卫 (21 个未测分支)", () => {
  // 文本层断言: 壳源码集合 (src/shell/*) 必须显式包含对应 startsWith 分支.
  // 运行时层由 shell/AppShell.test.tsx 已有的 /settings /action /report 覆盖 (运行时行为验证).

  it("knowledge 分支覆盖 /knowledge /deep /reviews /reader /tags /extract /search", () => {
    // line 86: /knowledge /deep /reviews /reader → knowledge
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/knowledge['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/deep['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/reviews['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/reader['"]\)/);
    // line 91: /tags /extract /search → knowledge
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/tags['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/extract['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/search['"]\)/);
    // 2026-11-19: /dashboard /skill-store 随技能/看板域删除, 不再归属 knowledge
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/dashboard['"]\)/);
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/skill-store['"]\)/);
  });

  it("action 分支覆盖 /action /report (R-13: /todos 已退役, R-14: /garden 已退役)", () => {
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/action['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/report['"]\)/);
    // 反向断言: 退役路径不再由 menuOf 归属
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/todos['"]\)/);
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/garden['"]\)/);
  });

  it("settings 分支覆盖 /settings /maint (2026-11-19: /secrets /sync /skills /codegarden 已退役)", () => {
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/settings['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/maint['"]\)/);
    // 反向断言: 四域删除后不再由 menuOf 归属
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/secrets['"]\)/);
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/sync['"]\)/);
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/skills['"]\)/);
    expect(SHELL_TSX).not.toMatch(/startsWith\(['"]\/codegarden['"]\)/);
  });

  it("data 分支覆盖 / /judge /history /quality; /cases 改归 work (redirect → /action)", () => {
    expect(SHELL_TSX).toMatch(/pathname\s*===\s*['"]\/['"]/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/judge['"]\)/);
    // NAV4: /cases → work (行动队列深链域)
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/cases['"]\)\)\s*return\s*'work'/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/quality['"]\)/);
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/history['"]\)/);
  });

  it("secnews 子视图归属 (NAV4): knowledge/analyze→knowledge, observability→settings, 其余→data", () => {
    expect(SHELL_TSX).toMatch(/sub\s*===\s*['"]knowledge['"]\s*\|\|\s*sub\s*===\s*['"]analyze['"]/);
    expect(SHELL_TSX).toMatch(/sub\s*===\s*['"]observability['"]/);
    expect(SHELL_TSX).toMatch(/return\s+'data'/);
  });

  it("/oauth-callback 等未命中路径 → menuOf 返回 null (兜底分支)", () => {
    // 注: /oauth-callback 路由已于 2026-11-19 随密钥域退役; 断言仅锁 menuOf 兜底返回值
    // menuOf 末尾必须是 `return null;` 而不是 `return undefined;` 或 `return 'data';`
    expect(SHELL_TSX).toMatch(/return\s+null\s*;?\s*\n\s*\}\s*\n/);
  });
});

describe("B2 (2026-11-17): 全局 Toast 提到 App 根", () => {
  it("App 根组合 ToastProvider; 布局壳与路由表不再自包 (单一 Provider)", () => {
    const app = readFileSync(join(ROOT, "src/App.tsx"), "utf-8");
    expect(app).toMatch(/<ToastProvider>/);
    // 仅锁"是否自包 Provider"(import / JSX), 注释里提到字样不算
    expect(LAYOUT_TSX).not.toMatch(/import[^;]*ToastProvider|<ToastProvider/);
    expect(ROUTES_TSX).not.toMatch(/import[^;]*ToastProvider|<ToastProvider/);
  });
});

describe("V9-B2 壳形态: 232px 侧栏 + 60px 顶栏 + 二级导航条 (DEV-0470, demo 层叠生效值)", () => {
  it("壳层用 V9 类名, 编辑部 masthead/bandnav/pressbar 与旧哨兵类名清空", () => {
    expect(SHELL_TSX).toMatch(/className="sentinel sn-shell"/);
    expect(SHELL_TSX).toMatch(/className=\{`sn-sidebar\$\{drawerOpen \? ' open' : ''\}`\}/);
    expect(SHELL_TSX).toMatch(/<header className="sn-topbar">/);
    expect(SHELL_TSX).toMatch(/<nav className="sn-subtabs" aria-label="二级导航">/);
    expect(SHELL_TSX).toMatch(/className="sn-system-card"/);
    // 反向锁: 旧壳形态不得复活 (源码注释里提到历史字样不算 JSX 用法)
    expect(SHELL_TSX).not.toMatch(/className=\{?['"`]masthead/);
    expect(SHELL_TSX).not.toMatch(/className=\{?['"`]bandnav/);
    expect(SHELL_TSX).not.toMatch(/className=\{?['"`]pressbar/);
    expect(SHELL_TSX).not.toMatch(/className=\{?['"`]appbar/);
    expect(SHELL_TSX).not.toMatch(/layer-link/);
    expect(SHELL_TSX).not.toMatch(/className=\{?['"`]pipeline/);
    expect(SHELL_TSX).not.toMatch(/bn-chip/);
  });

  it("shell.css 落 V9 侧栏样式, 编辑部/旧哨兵选择器清空", () => {
    // 网格挂在同元素 (.sentinel.sn-shell), 用后代选择器会永不命中 → 侧栏壳失效
    expect(SHELL_CSS).toMatch(/\.sentinel\.sn-shell\{display:grid;grid-template-columns:232px/);
    expect(SHELL_CSS).toMatch(/\.sentinel \.sn-sidebar\{/);
    expect(SHELL_CSS).toMatch(/\.sentinel \.sn-topbar\{/);
    expect(SHELL_CSS).toMatch(/\.sentinel \.sn-subtabs\{/);
    expect(SHELL_CSS).toMatch(/\.sentinel \.sn-system-card\{/);
    expect(SHELL_CSS).toMatch(/--sn-topbar-h:60px/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.masthead\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.bandnav\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.pressbar\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.nv\.active::after/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.appbar\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.layer-link\b/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.pipeline\b/);
  });

  it("V9 demo 壳层**生效**断点 1150 / 900 / 850 / 560 全落 shell.css (≤900 侧栏转 off-canvas 抽屉)", () => {
    expect(SHELL_CSS).toMatch(/@media\(max-width:1150px\)\{/);
    expect(SHELL_CSS).toMatch(/@media\(max-width:900px\)\{/);
    expect(SHELL_CSS).toMatch(/@media\(max-width:850px\)\{/);
    expect(SHELL_CSS).toMatch(/@media\(max-width:560px\)\{/);
    // 抽屉档必须整体落在 @900 块内 (demo L57)。反向锁一律用 `[^}]*` 限定在规则块内 ——
    // 用 `[\s\S]*?` 会跨档吞到 @850/@560, 把档位改错也测不出来 (变异实验见 reviews/V9-B2.md)。
    const drawer900 = /@media\(max-width:900px\)\{([\s\S]*?)^\}/m.exec(SHELL_CSS);
    expect(drawer900, "shell.css 必须存在 @media(max-width:900px) 抽屉档").toBeTruthy();
    expect(drawer900![0]).toMatch(/\.sentinel\.sn-shell\{display:block\}/);
    expect(drawer900![1]).toMatch(/\.sentinel \.sn-sidebar\{[^}]*width:232px;transform:translateX\(-100%\)/);
    // open 态必须与 off-canvas 同档 (修复 demo 只在 @850 定义 .open → 851~900 关得上开不了的死区)
    expect(drawer900![1]).toMatch(/\.sentinel \.sn-sidebar\.open\{transform:none\}/);
    expect(drawer900![1]).toMatch(/\.sentinel \.mobile-menu\{display:grid\}/);
    const bp850 = /@media\(max-width:850px\)\{([\s\S]*?)^\}/m.exec(SHELL_CSS);
    expect(bp850, "shell.css 必须存在 @media(max-width:850px) 档").toBeTruthy();
    expect(bp850![1]).not.toMatch(/\.sn-sidebar\.open/);
    // topbar gap: demo L9 顶层生效 20px, @850 才收窄 12px
    expect(SHELL_CSS).toMatch(/\.sentinel \.sn-topbar\{[^}]*gap:20px/);
    // 内容列内边距 = demo L55 生效值 (max-width 与 padding 成对落地, 缺一即表意不完整)
    expect(SENTINEL_CSS).toMatch(/\.sentinel \.layout\{[^}]*padding:28px 32px 48px/);
    // DEV-0481: 左右内边距收归 .tool-main (shell/polish 层 --page-gutter), TSX 不再带 px-*
    expect(LAYOUT_TSX).toMatch(/className="tool-main max-w-\[var\(--shell-w\)\] mx-auto pt-7 pb-12"/);
    expect(LAYOUT_TSX).not.toMatch(/tool-main[^"]*px-[0-9]/);
    expect(SHELL_CSS).toMatch(/\.sentinel \.tool-main\{font-family:var\(--font-mono\)/);
    // 反向锁: demo 死声明 (被后置顶层 L55/L57 顶掉的 200px 收窄 / 236px / 62px) 不得复活
    expect(SHELL_CSS).not.toMatch(/grid-template-columns:200px/);
    expect(SHELL_CSS).not.toMatch(/--sn-topbar-h:62px/);
    expect(SHELL_CSS).not.toMatch(/width:236px/);
    expect(SENTINEL_CSS).not.toMatch(/padding:34px 38px 50px/);
    // 反向锁: 面包屑按 demo L9 默认可见, 不得回退成「默认隐藏 + min-width 门槛」
    expect(SHELL_CSS).not.toMatch(/@media\(min-width:8\d\dpx\)\{/);
  });

  it("侧栏品牌区与分组: Logo → /work, 工作空间三项 + 系统单列, 底部系统卡", () => {
    expect(SHELL_TSX).toMatch(/className="brand" href="\/work"/);
    expect(SHELL_TSX).toMatch(/className="brandmark"/);
    expect(SHELL_TSX).toMatch(/<span className="brandname">SecNews</);
    expect(SHELL_TSX).toMatch(/className="navlabel">工作空间 \/ WORKSPACE</);
    expect(SHELL_TSX).toMatch(/className="navlabel system">系统 \/ SYSTEM</);
    expect(SHELL_TSX).toMatch(/className="sidebar-bottom">\{heartbeat\}/);
    // demo 侧栏仅 4 个一级 navitem, 不含任何二级项
    expect(SHELL_TSX).toMatch(/WORKSPACE_LAYERS\.map\(def => navItem\(def, true\)\)/);
    expect(SHELL_TSX).toMatch(/SYSTEM_LAYERS\.map\(def => navItem\(def, false\)\)/);
  });

  it("窄屏抽屉: 汉堡键接管一级导航可达性 (demo 无折叠偏好, 不得复活 bandnav-collapsed)", () => {
    expect(SHELL_TSX).toMatch(/className="mobile-menu"/);
    expect(SHELL_TSX).toMatch(/aria-controls="sn-sidebar"/);
    expect(SHELL_TSX).toMatch(/aria-expanded=\{drawerOpen\}/);
    expect(SHELL_TSX).toMatch(/className="sn-scrim"/);
    expect(SHELL_CSS).toMatch(/\.sentinel \.sn-scrim\{display:none\}/);
    expect(SHELL_TSX).not.toMatch(/bandnavCollapsed/);
  });

  it("SUBNAV_DEFS 覆盖四菜单, gate chip 与路由 features.* 条件同源", () => {
    expect(SHELL_TSX).toMatch(/const SUBNAV_DEFS: Record<PrimaryLayer, BandItem\[\]>/);
    for (const key of ["data", "work", "knowledge", "settings"]) {
      const block = new RegExp(`\\n  ${key}: \\[[\\s\\S]*?\\n  \\],`).exec(SHELL_TSX);
      expect(block, `SUBNAV_DEFS.${key} 缺失`).toBeTruthy();
    }
    // 兼容别名不得成为二级导航键; 2026-11-19 退役域 gate 不得复活
    expect(SHELL_TSX).not.toMatch(/\n  judge: \[/);
    expect(SHELL_TSX).not.toMatch(/\n  action: \[/);
    expect(SHELL_TSX).toMatch(/gate: 'secnews'/);
    expect(SHELL_TSX).not.toMatch(/gate: 'codegarden'/);
    expect(SHELL_TSX).not.toMatch(/gate: 'sync'/);
  });

  it("二级导航条按层显式计数 3 / 3 / 5 / 3 (V9-B2 收编清单 + C-1 挂回系统观测; 增删条目须同批改此门)", () => {
    const block = /const SUBNAV_DEFS[\s\S]*?^\};/m.exec(SHELL_TSX);
    expect(block).toBeTruthy();
    const count = (key: string) => {
      const seg = new RegExp(`\\n  ${key}: \\[([\\s\\S]*?)\\n  \\],`).exec(block?.[0] ?? "");
      return [...(seg?.[1] ?? '').matchAll(/\{ label:/g)].length;
    };
    expect(count('data')).toBe(3);
    expect(count('work')).toBe(3);
    expect(count('knowledge')).toBe(5);
    expect(count('settings')).toBe(3); // C-1/D5「挂 1」: + 系统观测
  });

  it("二级导航 current 判定走 chipIsCurrent 前缀匹配; 归属复用 menuOf (工具页自动高亮)", () => {
    expect(SHELL_TSX).toMatch(/function chipIsCurrent/);
    expect(SHELL_TSX).toMatch(/const activeLayer = layer \?\? menuOf\(pathname\)/);
  });

  it("PageLayout 内容容器: 宽度单一来源 var(--shell-w)=1240px (demo 层叠生效值), 硬编码宽度不得复活", () => {
    expect(LAYOUT_TSX).toMatch(/max-w-\[var\(--shell-w\)\]/);
    expect(TOKENS_CSS).toMatch(/--shell-w: 1240px/);
    // 反向锁: 旧壳宽 1580 与误读基础档得出的 1500 都不得写回
    expect(LAYOUT_TSX).not.toMatch(/max-w-\[(1580|1500)px\]/);
    // 内层容器宽度必须走令牌, 不得再各写各的 1240
    // 注: 断言用 `[^}]*` 把范围锁在 .layout 规则块内 — 之前写 `[\s\S]*?` 会跨规则
    // 一路吞到文件末尾, 命中 sentinel.css 的 `@media (max-width:1240px)` 断点而误报。
    expect(SENTINEL_CSS).toMatch(/\.sentinel \.layout\{[^}]*max-width:var\(--shell-w\)/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.layout\{[^}]*max-width:1240px/);
    expect(SENTINEL_CSS).not.toMatch(/\.sentinel \.endnote\{[^}]*max-width:1240px/);
  });

  it("阅读栏宽度单一来源 var(--read-w)=896px; 页级文本流页面不得再裸写 max-w-4xl (DEV-0482)", () => {
    expect(TOKENS_CSS).toMatch(/--read-w: 896px/);
    for (const f of [
      "src/components/search/UnifiedSearchPage.tsx",
      "src/components/tags/TagsPage.tsx",
    ]) {
      const src = readFileSync(join(ROOT, f), "utf-8");
      expect(src, `${f} 阅读栏未接 --read-w`).toContain("max-w-[var(--read-w)]");
      expect(src, `${f} 裸 max-w-4xl 复活`).not.toMatch(/max-w-4xl/);
    }
  });

  it("/report 样式族自持 + Tab 走 .ed-tabs 编辑语汇 (DEV-0482)", () => {
    const src = readFileSync(join(ROOT, "src/components/report/ReportPage.tsx"), "utf-8");
    expect(src).toContain("import '../shared/editorial/pages.css'");
    expect(src).toMatch(/className=\{`ed-tab\$\{/);
  });
});

describe("Phase 4 新增视图: 路由注册 + menuOf 归属 + 未实现登记 (DEV-0183; C-1/D5 收编)", () => {
  it("活跃视图路由声明存在 (均在现有四菜单下, 无新一级入口)", () => {
    // C-1/D5: khub 与 reader 已降级为重定向 (断言在上方 C-1 redirects 块)
    for (const p of ["/knowledge/library", "/action/events", "/quality"]) {
      const line = routeLine(p);
      expect(line, `路由 ${p} 缺失`).toBeTruthy();
    }
  });

  it("/quality/rejection 旧深链重定向 设置→运维 (2026-10-01 拒收日志迁 /settings?cat=ops)", () => {
    const line = routeLine("/quality/rejection");
    expect(line).toBeTruthy();
    expect(line).toContain('to="/settings?cat=ops"');
    expect(line).not.toMatch(/QualityRejectionPage/);
  });

  it("menuOf 覆盖 /reader → knowledge (清样深读归知识菜单)", () => {
    expect(SHELL_TSX).toMatch(/startsWith\(['"]\/reader['"]\)/);
  });

  it("V9-B2 收编: khub/library 退出二级导航, events 以「通稿审核」回归 work 域; 直达路由保留", () => {
    // chip 层收编: 两个旧 chip 不再出现在 SUBNAV_DEFS
    for (const chip of ["/knowledge/khub", "/knowledge/library"]) {
      expect(SHELL_TSX).not.toContain(`to: '${chip}'`);
    }
    // /action/events 以 work 域「通稿审核」回归二级导航, 直达路由不变
    expect(SHELL_TSX).toContain("to: '/action/events'");
    // 路由层不动: khub 页仍在, events 子路由仍在
    expect(ROUTES_TSX).toMatch(/path="\/knowledge\/khub"/);
    expect(ROUTES_TSX).toMatch(/path="\/action\/events"/);
    // /work 能力卡承接: 通稿审核 / 质量校对 / 发行统计 经落地页导航卡进入
    // V9-B4 (DEV-0472): 能力卡数据源随 workbench 双 tab 拆分迁至 work/WorkActionTab.tsx
    const work = readFileSync(join(ROOT, "src/components/sentinel/work/WorkActionTab.tsx"), "utf-8");
    for (const to of ["/action/events", "/quality", "/secnews/analytics"]) {
      expect(work).toContain(`to: '${to}'`);
    }
  });

  it("视图组件文件存在且带 colocated test (C-1/D5 后 khub/reader 已删)", () => {
    const files = [
      "src/components/knowledge/KnowledgeLibraryPage.tsx",
      "src/components/events/EventsReviewPage.tsx",
      "src/components/quality/QualityDashboardPage.tsx",
    ];
    for (const f of files) {
      expect(() => readFileSync(join(ROOT, f), "utf-8"), `${f} 缺失`).not.toThrow();
      expect(() => readFileSync(join(ROOT, f.replace(/\.tsx$/, ".test.tsx")), "utf-8")).not.toThrow();
    }
  });

  it("未实现端点 TODO 全部闭环 (library 接真实数据)", () => {
    const library = readFileSync(join(ROOT, "src/components/knowledge/KnowledgeLibraryPage.tsx"), "utf-8");
    expect(library).not.toContain("backend not implemented");
  });

  it("C 收口回归 (DEV-0193): 视图不得自嵌 SentinelShell — PageLayout 已提供壳, 自嵌=用户可见的侧栏/顶栏/系统卡双份", () => {
    const files = [
      "src/components/knowledge/KnowledgeLibraryPage.tsx",
      "src/components/events/EventsReviewPage.tsx",
      "src/components/quality/QualityDashboardPage.tsx",
    ];
    for (const f of files) {
      const src = readFileSync(join(ROOT, f), "utf-8");
      expect(src, `${f} 自嵌了 SentinelShell (双壳回归)`).not.toContain("SentinelShell");
    }
  });

  it("UNIMPLEMENTED 台账存在且保留历史记录 (khub/reader 标 C-1 退役)", () => {
    const ledger = readFileSync(join(ROOT, "../docs/UNIMPLEMENTED.md"), "utf-8");
    for (const key of ["library", "events", "quality"]) {
      expect(ledger).toContain(key);
    }
    for (const key of ["khub", "reader"]) {
      expect(ledger).toContain(key);
    }
    expect(ledger).toContain("C-1");
  });
});

describe("NAV4 §4/§7 (V9-B2): /action 子路由拆分 + 埋点接线 + R3 前端侧对应项", () => {
  it("/action 拆 3 子路由: index 队列 / overview / console 均在 /action 父路由下挂载", () => {
    const line = routeLine("/action");
    expect(line).toBeTruthy();
    expect(line).toMatch(/SentinelActionPage/);
    // 父路由闭合标签内必须有子路由声明 (layout + Outlet 模式)
    const actionBlock = /path="\/action"[\s\S]*?<\/Route>/.exec(ROUTES_TSX);
    expect(actionBlock, "/action 未以嵌套路由声明").toBeTruthy();
    expect(actionBlock?.[0]).toMatch(/<Route\s+index\s+element=/);
    expect(actionBlock?.[0]).toMatch(/path="overview"/);
    expect(actionBlock?.[0]).toMatch(/path="console"/);
    const view = (f: string) => readFileSync(join(ROOT, "src/components/sentinel/action", f), "utf-8");
    expect(view("ActionQueueView.tsx")).toMatch(/JudgingQueuePanel|ApprovalInbox/);
    expect(view("ActionOverviewView.tsx")).toMatch(/ExecOverviewPanel|WorkflowOverviewPanel/);
    expect(view("ActionConsoleView.tsx")).toMatch(/ActionCommandConsole|ReviewStackPanel/);
  });

  it("SentinelActionPage 变布局壳: 自带 Outlet, 原 11 块内容迁出", () => {
    const layout = readFileSync(join(ROOT, "src/components/sentinel/SentinelActionPage.tsx"), "utf-8");
    expect(layout).toMatch(/<Outlet\s*\/>/);
    expect(layout).not.toMatch(/ReviewStackPanel/);
    expect(layout).not.toMatch(/ApprovalInbox/);
  });

  it("埋点接线 (spec §7): 壳层 page_view, 侧栏 tab / 二级导航 chip 点击走 trackNav", () => {
    const appShell = readFileSync(join(ROOT, "src/shell/AppShell.tsx"), "utf-8");
    const menuNav = readFileSync(join(ROOT, "src/shell/MenuNav.tsx"), "utf-8");
    expect(appShell).toMatch(/trackNav\('page_view'/);
    expect(menuNav).toMatch(/trackNav\('tab_click'/);
    expect(menuNav).toMatch(/trackNav\('chip_click'/);
    // V9-B2: 侧栏 nav「主导航」+ 二级条「二级导航」两条 aria 轨都在; 四菜单为正向口径
    expect(menuNav).toMatch(/aria-label="主导航"/);
    expect(menuNav).toMatch(/aria-label="二级导航"/);
    expect(SHELL_TSX).toMatch(/四菜单/);
  });

  it("首屏推手轨 (spec §4): AdviceDigestCard / AiPulseCard 挂首页 rail 且点击接 trackNav", () => {
    const home = readFileSync(join(ROOT, "src/components/sentinel/SentinelHomePage.tsx"), "utf-8");
    expect(home).toMatch(/<AiPushTrack\s*\/>/);
    const digest = readFileSync(join(ROOT, "src/components/sentinel/ai-push/AdviceDigestCard.tsx"), "utf-8");
    const pulse = readFileSync(join(ROOT, "src/components/sentinel/ai-push/AiPulseCard.tsx"), "utf-8");
    expect(digest).toMatch(/trackNav\('card_click'/);
    expect(pulse).toMatch(/trackNav\('card_click'/);
    // IntelQueuePanel 链路徽标 (采集→知识→建议)
    const intel = readFileSync(join(ROOT, "src/components/v1/panels/IntelQueuePanel.tsx"), "utf-8");
    expect(intel).toMatch(/intel-chain-badge/);
  });

  it("R3 前端侧对应项: trackNav 只打 /api/v1/nav/events 白名单端点, 无其它写端点", () => {
    const track = readFileSync(join(ROOT, "src/lib/navTrack.ts"), "utf-8");
    expect(track).toContain("/api/v1/nav/events");
    // navTrack 内不得出现其它 API 路径 (埋点是唯一写出口)
    const apiPaths = [...track.matchAll(/['"]\/api\/[^'"]+/g)].map(m => m[0].slice(1));
    expect([...new Set(apiPaths)]).toEqual(["/api/v1/nav/events"]);
  });

  it("normalizeLayer: knowledge/action/judge 兼容别名归一主层 (B4 迁移期护栏)", () => {
    const menuSrc = readFileSync(join(ROOT, "src/shell/menuOf.ts"), "utf-8");
    expect(menuSrc).toMatch(/export function normalizeLayer/);
  });
});

describe("Phase 5 无限画布: graph/kcanvas 双模式 (DEV-0184)", () => {
  it("DEV-0295: KnowledgeCanvasPage 已退役 — canvas 双模式断言随之移除, graph 画布模式为唯一承载", () => {
    // 页面删除后 InfiniteCanvas 只剩真实数据消费方 (graph)
    const graph = readFileSync(join(ROOT, "src/components/sentinel/SentinelGraphPage.tsx"), "utf-8");
    expect(graph).toMatch(/from ['"][./]*shared\/editorial\/InfiniteCanvas['"]/);
  });

  it("SentinelGraphPage 画布模式开关: SVG 直排保留为默认 (降级路径)", () => {
    const graph = readFileSync(join(ROOT, "src/components/sentinel/SentinelGraphPage.tsx"), "utf-8");
    expect(graph).toMatch(/const \[canvasMode, setCanvasMode\] = useState\(false\)/);
    expect(graph).toMatch(/画布模式/);
    expect(graph).toMatch(/from ['"][./]*shared\/editorial\/InfiniteCanvas['"]/);
  });

  it("共享 InfiniteCanvas 提供画布坐标 context (节点拖拽换算) 与重置交互", () => {
    const comp = readFileSync(join(ROOT, "src/components/shared/editorial/InfiniteCanvas.tsx"), "utf-8");
    expect(comp).toMatch(/export function useCanvasCoords/);
    expect(comp).toMatch(/onDoubleClick/);
    expect(comp).toMatch(/data-canvas-node/);
  });
});

describe("v0.9.0 R1 收口: CR-3 路由数量守卫 (DEV-0500, 独立复核补)", () => {
  it("routes/index.tsx `<Route` 计数只降不升 (基线 55 = R2 C-2 收口态, 自 57 下调)", () => {
    // CR-3 (计划 §7 新增门): 路由树数量以静态源码计数锁定上限, 防止任何批次
    // 悄悄加一级页。若合法收缩路由, 下调基线并在 DEV_LOG 留痕。
    // 57 → 55: C-2 把 4 个加工页子路由合并为 1 个流水线页 + 1 个 * 兜底重定向。
    const count = (ROUTES_TSX.match(/<Route/g) ?? []).length;
    expect(count).toBeLessThanOrEqual(55);
  });
});

describe("v0.9.0 R2 · C-2: 知识加工 4 页合并为知识流水线 (DEV-0502)", () => {
  it("/knowledge/pipeline 路由存在且挂 KnowledgePipeline", () => {
    const line = routeLine("/knowledge/pipeline");
    expect(line).toBeTruthy();
    expect(line).toMatch(/KnowledgePipeline/);
  });

  it("旧 4 深链由单段动态兜底重定向到 ?step=<key> (不新增逐条路由)", () => {
    expect(ROUTES_TSX).toMatch(/<Route path=":legacyStep" element=\{<LegacyKnowledgeRedirect \/>\} \/>/);
    for (const [p, key] of [
      ["/knowledge/import", "import"],
      ["/knowledge/process", "process"],
      ["/knowledge/compile", "compile"],
      ["/knowledge/compound", "compound"],
    ]) {
      expect(ROUTES_TSX).toContain(`'${p}': '${key}'`);
    }
    expect(ROUTES_TSX).toContain("`/knowledge/pipeline?step=${step}`");
  });

  it("4 个旧加工页惰性导出不得复活 (组件仅作为流水线步骤正文复用)", () => {
    for (const name of ["KnowledgeImport", "KnowledgeProcess", "KnowledgeCompile", "KnowledgeCompound"]) {
      expect(LAZY_TS).not.toMatch(new RegExp(`export const ${name}\\b`));
    }
    expect(LAZY_TS).toMatch(/export const KnowledgePipeline\b/);
  });

  it("步骤真源 = KNOWLEDGE_AREAS 4 项 (导入/处理/编译/复利), 步骤条 aria 完整", () => {
    const pipeline = readFileSync(join(ROOT, "src/components/knowledge/KnowledgePipeline.tsx"), "utf-8");
    for (const key of ["import", "process", "compile", "compound"]) {
      expect(pipeline).toContain(`'${key}'`);
    }
    expect(pipeline).toContain('aria-label="知识流水线步骤"');
    expect(pipeline).toContain("aria-current");
  });
});
