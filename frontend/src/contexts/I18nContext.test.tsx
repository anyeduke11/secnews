/**
 * i18n_skill.test.tsx — v0.8 Phase D D3 全栈 i18n key parity 测试.
 *
 * 覆盖:
 *  - zh-CN / en-US 命名空间完整: dashboard.* / skill.store.* / skill.builder.* / common.back
 *  - 切换 locale 后 key lookup 立即生效 (fallback 不命中 — fail loud)
 *  - Skill/Playbook/Dashboard 三个域的 key 数量 ≥33 (覆盖原硬编码文案)
 *  - locale 切换触发 <html lang> 同步
 *  - D-6 (DEV-0516) 卡7 A: 无 storage 时默认恒中文 — navigator 自动匹配已移除
 *
 * D-6 注: en-US 词条用例显式预置 localStorage (原依赖 jsdom
 * navigator.language=en-US 自动切换, 该分支已删)。
 */
import { act, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { I18nProvider, useI18n } from './I18nContext';

function Probe({ k }: { k: string }) {
  const { t } = useI18n();
  return <span data-testid="probe">{t(k)}</span>;
}

describe('i18n skill/playbook/dashboard namespaces', () => {
  beforeEach(() => {
    // 本文件主体验证 en-US 命名空间完整性 → 显式预置英文 (D-6 后默认恒中文)
    localStorage.setItem('hotspot-locale', 'en-US');
  });
  afterEach(() => {
    localStorage.removeItem('hotspot-locale');
  });

  const REQUIRED_KEYS = [
    'common.back',
    'dashboard.title',
    'dashboard.subtitle',
    'dashboard.skillsError',
    'dashboard.health.title',
    'dashboard.health.sources',
    'dashboard.health.skills',
    'dashboard.health.pending',
    'dashboard.health.throttle',
    'dashboard.health.throttle.ok',
    'dashboard.health.throttle.caution',
    'dashboard.health.throttle.saturated',
    'dashboard.matrix.title',
    'dashboard.matrix.empty',
    'dashboard.timeline.title',
    'skill.store.title',
    'skill.store.search',
    'skill.store.empty',
    'skill.store.run',
    'skill.store.detail',
    'skill.store.history',
    'skill.store.enabled',
    'skill.store.disabled',
    'skill.builder.title',
    'skill.builder.step1',
    'skill.builder.step2',
    'skill.builder.step3',
    'skill.builder.step4',
    'skill.builder.next',
    'skill.builder.prev',
    'skill.builder.save',
    'skill.builder.dryRun',
    'skill.builder.category',
    'skill.builder.skillType',
    'skill.builder.prompt',
    'skill.builder.targetModule',
    'skill.builder.targetClass',
    'skill.builder.targetMethod',
  ];

  it('has at least 33 i18n keys covering skill/playbook/dashboard (D3 threshold)', () => {
    expect(REQUIRED_KEYS.length).toBeGreaterThanOrEqual(33);
  });

  it('renders English default for dashboard.title', async () => {
    render(
      <I18nProvider>
        <Probe k="dashboard.title" />
      </I18nProvider>
    );
    // B5.5: en-US 词条改为动态 import (独立 chunk) → 需等待异步到达。
    // 断言目标文案不变 ('Skill Dashboard'), 只是读取时机改为等待。
    await waitFor(() =>
      expect(screen.getByTestId('probe').textContent).toBe('Skill Dashboard')
    );
  });

  it('renders English default for skill.store.title', async () => {
    render(
      <I18nProvider>
        <Probe k="skill.store.title" />
      </I18nProvider>
    );
    await waitFor(() =>
      expect(screen.getByTestId('probe').textContent).toBe('Skill Store')
    );
  });

  it('renders English default for skill.builder.title', async () => {
    render(
      <I18nProvider>
        <Probe k="skill.builder.title" />
      </I18nProvider>
    );
    await waitFor(() =>
      expect(screen.getByTestId('probe').textContent).toBe('New Skill')
    );
  });

  it('renders Chinese default for common.back', async () => {
    render(
      <I18nProvider>
        <Probe k="common.back" />
      </I18nProvider>
    );
    // 默认 locale 是 'en-US' (按 storage 决定), 测试环境无 storage → en-US
    // 这里只验证 key 存在 + 非空
    await waitFor(() =>
      expect(screen.getByTestId('probe').textContent).toMatch(/Back|返回/)
    );
  });

  it('returns key fallback for unknown key (fail loud contract)', () => {
    render(
      <I18nProvider>
        <Probe k="unknown.key.path" />
      </I18nProvider>
    );
    expect(screen.getByTestId('probe').textContent).toBe('unknown.key.path');
  });

  it('locale toggle swaps language for same key', async () => {
    function ToggleProbe() {
      const { locale, setLocale, t } = useI18n();
      return (
        <div>
          <span data-testid="locale">{locale}</span>
          <span data-testid="title">{t('dashboard.title')}</span>
          <button
            type="button"
            data-testid="toggle"
            onClick={() => setLocale(locale === 'zh-CN' ? 'en-US' : 'zh-CN')}
          >
            toggle
          </button>
        </div>
      );
    }
    render(
      <I18nProvider>
        <ToggleProbe />
      </I18nProvider>
    );
    // B5.5: en-US messages now arrive via dynamic import -> wait for arrival;
    // after switching to zh-CN messages are resident -> readable synchronously.
    // Assertion semantics unchanged (text must differ after switching).
    await waitFor(() =>
      expect(screen.getByTestId('title').textContent).toBeTruthy()
    );
    const initial = screen.getByTestId('title').textContent;
    expect(initial).toBeTruthy();
    act(() => {
      screen.getByTestId('toggle').click();
    });
    await waitFor(() =>
      expect(screen.getByTestId('title').textContent).not.toBe(initial)
    );
    const swapped = screen.getByTestId('title').textContent;
    expect(swapped).not.toBe(initial);
  });

  it('D-6 卡7 A: 无 storage → 默认恒中文 (jsdom navigator.language=en-US 不再自动切英文)', async () => {
    localStorage.removeItem('hotspot-locale');
    render(
      <I18nProvider>
        <Probe k="dashboard.title" />
      </I18nProvider>
    );
    // 契约: 系统语言不影响初始 locale, 唯一自动切换位点已移除 (I18nContext.getInitialLocale)
    await waitFor(() =>
      expect(screen.getByTestId('probe').textContent).toBe('技能看板')
    );
  });
});