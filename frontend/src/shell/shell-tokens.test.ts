/**
 * 壳层 token 转发悬空引用守卫 (V9-B3 / DEV-0471)
 *
 * WHY: B2 (8fd5aba) 把 shell.css 的 `--sn-*` 转发目标改成一套 tokens.css 里不存在的
 * 词汇 (`--border-default` / `--bg-success` / `--paper-accent` …)。CSS 自定义属性引用
 * 未定义名 = guaranteed-invalid, 消费处 `border:1px solid var(--sn-line)` 会退化成
 * currentcolor —— 而 vitest(jsdom) 不求值 CSS 变量, tsc / build / generate_meta 四门
 * 全绿也照不出来 (本批靠浏览器外审计脚本才发现)。本测试把该审计机械化。
 *
 * 口径:
 *  - 定义域 = frontend/src 下全部 .css (tokens.css 三主题块 + index.css + 各域样式);
 *  - 检查域 = 壳层与页面域样式 (shell/*.css、components/sentinel/*.css、
 *    components/knowledge/home/*.css、settings/settings-shell.css);
 *  - 只判**无 fallback** 的 `var(--x)` —— `var(--sn-dot, var(--sn-ink-3))` 这类
 *    由 TSX 内联 style 注入的槽位有兜底, 属合法用法;
 *  - 〔2026-12-03 更正〕index.css `--layer-color` / `--layer-accent` 曾被登记为
 *    「历史债悬空引用」, 复核证实为**误报**: LayerCard.tsx:108-109 按 props 条件
 *    注入这两个 inline 变量, 消费选择器全部带 `[style*="--layer-*"]` 守卫,
 *    与 `--sn-dot` 同属合法槽位模式, 无需修复 (DEV-0475)。
 */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join, relative } from 'node:path';
import { describe, expect, it } from 'vitest';

const SRC = join(dirname(fileURLToPath(import.meta.url)), '..');

function cssFiles(dir: string, out: string[] = []): string[] {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) cssFiles(p, out);
    else if (name.endsWith('.css')) out.push(p);
  }
  return out;
}

/** `--x:` 形式的定义行 (跳过纯注释行, 避免注释里的示例名被当成定义) */
function definedNames(files: string[]): Set<string> {
  const set = new Set<string>();
  for (const f of files) {
    const lines = readFileSync(f, 'utf8').split('\n');
    lines.forEach((ln, i) => {
      const prev = i > 0 ? lines[i - 1] : '';
      const inBlockComment = /\/\*/.test(prev) && !/\*\//.test(prev) && !/\*\//.test(ln);
      if (ln.trimStart().startsWith('*') || inBlockComment) return;
      for (const m of ln.matchAll(/(^|[\s;{,])(--[A-Za-z0-9_-]+)\s*:/g)) set.add(m[2]);
    });
  }
  return set;
}

/** 无 fallback 的 var() 引用 → Map<token, ["相对路径:行号", …]> */
function bareRefs(files: string[]): Map<string, string[]> {
  const refs = new Map<string, string[]>();
  for (const f of files) {
    readFileSync(f, 'utf8')
      .split('\n')
      .forEach((ln, i) => {
        if (ln.trimStart().startsWith('*') || ln.trimStart().startsWith('/*')) return;
        for (const m of ln.matchAll(/var\(\s*(--[A-Za-z0-9_-]+)\s*\)/g)) {
          const key = m[1];
          const at = `${relative(SRC, f)}:${i + 1}`;
          const list = refs.get(key) ?? [];
          list.push(at);
          refs.set(key, list);
        }
      });
  }
  return refs;
}

describe('壳层/资讯域 CSS 不得引用未定义的自定义属性 (DEV-0471)', () => {
  const allCss = cssFiles(SRC);
  const defined = definedNames(allCss);
  const checked = allCss.filter(
    f => /\/shell\/[^/]+\.css$/.test(f)
      || /\/components\/sentinel\/[^/]+\.css$/.test(f)
      // V9-B5 (DEV-0473): 知识主页样式独立成文件, 纳入同一令牌守卫
      || /\/components\/knowledge\/home\/[^/]+\.css$/.test(f)
      // V9-B6 (DEV-0474): 设置页 V9 段落在 settings-shell.css 内
      || /\/components\/settings\/settings-shell\.css$/.test(f),
  );

  it('检查域非空 (路径规则失效时不得静默通过)', () => {
    expect(allCss.length).toBeGreaterThan(5);
    expect(checked.length).toBeGreaterThanOrEqual(3);
  });

  it('无 fallback 的 var(--x) 引用全部有定义', () => {
    const dangling: string[] = [];
    for (const [name, where] of bareRefs(checked)) {
      if (!defined.has(name)) dangling.push(`${name} <- ${where.join(', ')}`);
    }
    expect(dangling).toEqual([]);
  });

  /* 作用域门 (F5 复核 B2 项): 上一条只判"全局有没有定义", 判不出跨作用域借用 ——
     `--sn-bg-panel` / `--sn-sans` 只定义在 `.settings-shell` 块内, 在 `.sentinel` 下依旧
     guaranteed-invalid (background 退化初值、font-family 退化浏览器默认衬线), 全局扫描却是"有定义"。
     架构契约 (shell.css 文件头) = .sentinel 的 --sn-* 只能由 shell 层转发, 故按来源文件收口。
     例外: settings-shell.css 是自洽的平行 token 体系 (`.settings-shell` 作用域内自定义
     字号/间距/圆角档, tokens.css 头注释已登记), 不参与本门 (仍受上一条全局定义检查)。 */
  it('.sentinel 作用域的 --sn-* 必须由 shell 层转发定义 (不得借 .settings-shell 的名字)', () => {
    const shellDefined = definedNames(checked.filter(f => /\/shell\/[^/]+\.css$/.test(f)));
    const sentinelScoped = checked.filter(f => !/\/settings\/settings-shell\.css$/.test(f));
    const leaked: string[] = [];
    for (const [name, where] of bareRefs(sentinelScoped)) {
      if (!name.startsWith('--sn-')) continue;
      if (shellDefined.has(name)) continue;
      leaked.push(`${name} <- ${where.join(', ')}`);
    }
    expect(leaked).toEqual([]);
  });
});
