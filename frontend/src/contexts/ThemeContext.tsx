import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';

// Stage1 拆分: 主题状态从 App.tsx 抽出, App 回归 "组合 + 路由" 职责。
// 基线: light-first (v1.9 日报版), CSS 侧 :root 默认亮色 token, 与这里对齐消除首屏闪色。
// P2 (2026-09-13): ThemeMode 扩展第 3 值 'paper' — 暖米黄纸底 + 深褐墨 + 衬线字体,
//   仅覆写 bg/ink/font 6 个核心 token, 其它链 token (mint/amber/red/分类色) 沿用亮色值;
//   接入详见 frontend/src/index.css `:root[data-theme="paper"]` 块.
// R0 (2026-11-30 视觉重做): 新增第 4 意图 'system' (跟随 OS prefers-color-scheme)。
//   意图/解析分离: context.theme 与 localStorage 存「意图」(含 system);
//   <html data-theme> 只写「解析值」(light|dark|paper) → CSS 三态块零改动。
//   防首屏闪烁由 index.html <head> 内联 IIFE 以同一解析逻辑先行落 attribute。

export type ThemeMode = 'dark' | 'light' | 'paper' | 'system';
/** 实际写入 <html data-theme> 的解析值 (system 按 OS 偏好映射 light/dark) */
export type ResolvedTheme = 'dark' | 'light' | 'paper';

const THEME_CYCLE: ThemeMode[] = ['light', 'dark', 'paper', 'system'];
const STORE_KEY = 'hotspot-theme';

function prefersDark(): boolean {
  try {
    return typeof window !== 'undefined'
      && typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-color-scheme: dark)').matches;
  } catch {
    return false;
  }
}

/** 意图 → 解析值 (纯函数; 测试与文档口径的单一映射) */
export function resolveTheme(mode: ThemeMode, sysDark: boolean): ResolvedTheme {
  return mode === 'system' ? (sysDark ? 'dark' : 'light') : mode;
}

interface ThemeContextValue {
  /** 用户意图 (含 'system'); 设置页高亮/轮换以此为准 */
  theme: ThemeMode;
  /** 实际生效值 (仅 light/dark/paper); 视觉分支消费此字段 */
  resolved: ResolvedTheme;
  /** 四态轮换: light → dark → paper → system → light */
  cycleTheme: () => void;
  /** 直接切到指定意图 (设置页快捷按钮用) */
  setTheme: (mode: ThemeMode) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: 'light',
  resolved: 'light',
  cycleTheme: () => {},
  setTheme: () => {},
});

export function useTheme() {
  return useContext(ThemeContext);
}

function getInitialTheme(): ThemeMode {
  try {
    const saved = localStorage.getItem(STORE_KEY);
    if (saved === 'light' || saved === 'dark' || saved === 'paper' || saved === 'system') return saved;
  } catch {}
  // v1.9 Editorial: 日报版 (light) 为新默认, 夜读/纸面/跟随系统可切换
  return 'light';
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeMode>(getInitialTheme);
  const [sysDark, setSysDark] = useState(prefersDark);
  const resolved = resolveTheme(theme, sysDark);

  useEffect(() => {
    // data-theme 只落解析值 — 'system' 意图永不进 attribute (CSS 侧无 system 块)
    document.documentElement.setAttribute('data-theme', resolved);
    try { localStorage.setItem(STORE_KEY, theme); } catch {}
  }, [theme, resolved]);

  // system 意图下 OS 偏好实时生效; jsdom/老浏览器无 addEventListener 时守卫跳过
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    if (typeof mq.addEventListener !== 'function') return;
    const onChange = (e: MediaQueryListEvent) => setSysDark(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  // P5-6: 监听 SettingsPage 的 theme-changed 事件 (此前双轨 — 设置页
  // 切主题后首页状态不一致, 刷新才一致); R0 白名单扩至四态
  useEffect(() => {
    const onThemeChanged = (e: Event) => {
      const next = (e as CustomEvent<{ theme?: ThemeMode }>).detail?.theme;
      if (next === 'dark' || next === 'light' || next === 'paper' || next === 'system') setThemeState(next);
      // 老路径兼容: 直接读 storage
      try {
        const saved = localStorage.getItem(STORE_KEY);
        if (saved === 'dark' || saved === 'light' || saved === 'paper' || saved === 'system') setThemeState(saved);
      } catch {}
    };
    window.addEventListener('theme-changed', onThemeChanged as EventListener);
    return () => window.removeEventListener('theme-changed', onThemeChanged as EventListener);
  }, []);

  const cycleTheme = useCallback(() => {
    setThemeState(t => {
      const idx = THEME_CYCLE.indexOf(t);
      const next = THEME_CYCLE[(idx + 1) % THEME_CYCLE.length];
      return next ?? 'light';
    });
  }, []);

  const setTheme = useCallback((mode: ThemeMode) => setThemeState(mode), []);

  return React.createElement(
    ThemeContext.Provider,
    { value: { theme, resolved, cycleTheme, setTheme } },
    children
  );
}
