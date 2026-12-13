/**
 * MCPSettingsCard — MCP Server 设置卡片 (Sentinel V2)。
 *
 * 嵌入 SettingsPanel 抽屉中, 提供:
 * 1. 启用 toggle: PUT /api/settings/mcp/enabled
 * 2. 工具清单 (MCP_TOOLS 注册表, 21 个, 分读/写) — FR-18: 每行带单工具启停
 *    switch (PUT /api/settings/mcp/tools/{name}/enabled, 重启后生效)
 * 3. 复制配置 JSON 按钮 (供 Claude Desktop / Trae / Cursor / Workbuddy 4 个 AI Agent)
 *
 * 不调 LLM, 同步直返, 全部本地 SQLite 读 mcp_tool_registry 表。
 *
 * V2 设计:
 * - st-head 头部 + StatusBadge 状态徽章 (B10: st-chip → L1 原语)
 * - st-rule: 启用 toggle / transport hints / 复制按钮
 * - st-section 列表展示工具, 读 / 写分类
 * - Sentinel 5 disciplines: zero-neon / semantic-3-color / mono-data / mute-text / reduced-motion
 */
import { useEffect, useState, useCallback } from 'react';
import { getMCPConfig, getMCPStatus, getMCPTools, putMCPEnabled, putMCPToolEnabled } from '../../api/settings';
import type { MCPTool } from '../../api/settings';
import { getApiErrorMessage } from '../../lib/api';
import { Icon } from '../../primitives/Icon';
import { StatusBadge } from '../../primitives/StatusBadge';
import { DataTable, type DataTableColumn } from '../../primitives/DataTable';
import '../settings/settings-shell.css';

/**
 * B12: 工具清单列定义 (类型章 READ/WRITE · 名称 mono+title · 状态开关)。
 *
 * FR-18: 状态列由只读 ON/OFF 徽章升级为可操作 switch —— 每个工具的启停
 * 落库 mcp_tool_registry.enabled (后端在启动期按此过滤 MCP 暴露面,
 * 与全局「启用 MCP」同为重启生效)。onToggleTool 失败时父级回滚乐观更新。
 */
const buildToolColumns = (
  onToggleTool: (tool: MCPTool, next: boolean) => void,
  busyTool: string | null,
): DataTableColumn<MCPTool>[] => [
  {
    key: 'type',
    header: '类型',
    align: 'left',
    width: 60,
    render: t =>
      t.category === 'write' ? (
        <StatusBadge tone="warn" dot blink>WRITE</StatusBadge>
      ) : (
        <StatusBadge tone="ok" dot>READ</StatusBadge>
      ),
  },
  {
    key: 'name',
    header: '名称',
    align: 'left',
    render: t => (
      <span style={{ fontFamily: 'var(--sn-mono)', fontSize: 11 }} title={t.description}>
        {t.name}
      </span>
    ),
  },
  {
    key: 'status',
    header: '状态',
    align: 'left',
    width: 92,
    render: t => (
      <button
        type="button"
        role="switch"
        aria-checked={t.enabled}
        aria-label={`启停工具 ${t.name}`}
        disabled={busyTool === t.name}
        className="st-switch"
        style={{ width: 32, height: 16 }}
        onClick={() => onToggleTool(t, !t.enabled)}
        title={t.enabled ? '已暴露给 AI Agent · 点击停用 (重启后生效)' : '已停用 · 点击恢复暴露 (重启后生效)'}
      />
    ),
  },
];

interface MCPSettingsCardProps {
  open: boolean;
}

export function MCPSettingsCard({ open }: MCPSettingsCardProps) {
  // R2-P1-1 回改: null = 状态未知 (ungated 读面未返回 server_enabled 前不得虚显「已启用」)
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [tools, setTools] = useState<MCPTool[]>([]);
  const [loading, setLoading] = useState(false);
  const [saved, setSaved] = useState(false);
  const [toast, setToast] = useState<string>('');
  // FR-18: 单工具启停进行中的 name (按钮禁用防连点)
  const [busyTool, setBusyTool] = useState<string | null>(null);
  // 后端构造的 stdio 配置 (含服务端推导的 cwd), 拉取失败时 copyConfig 走无 cwd 兜底
  const [stdioConfig, setStdioConfig] = useState<string | null>(null);
  const [sseUrl, setSseUrl] = useState<string>('http://127.0.0.1:8000/mcp/sse');

  // Load MCP status + tools on mount
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      try {
        // apiFetch 统一封装: 非 ok 抛错 → 失败的一路置 null 跳过 (对应原 res.ok 分支检查)
        const [statusData, toolsData, configData] = await Promise.all([
          getMCPStatus().catch(() => null),
          getMCPTools().catch(() => null),
          getMCPConfig().catch(() => null),
        ]);
        if (cancelled) return;
        // 清单端点已迁 ungated (R2-P1-1): server_enabled 优先, gated status 兜底
        if (typeof toolsData?.server_enabled === 'boolean') {
          setEnabled(toolsData.server_enabled);
        } else if (statusData) {
          setEnabled(Boolean(statusData.enabled));
        }
        if (toolsData) {
          setTools(toolsData.tools || []);
        }
        // registry 未 seed 等如实提示 (note 由后端给)
        if (toolsData?.note) console.info('mcp tools note:', toolsData.note);
        if (configData) {
          if (configData.stdio?.mcpServers) {
            setStdioConfig(JSON.stringify(configData.stdio, null, 2));
          }
          const url = configData.sse?.mcpServers?.hotspot?.url;
          if (url) setSseUrl(url);
        }
      } catch (err) {
        console.warn('MCPSettingsCard load failed', err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [open]);

  // Toggle handler
  const onToggle = useCallback(
    async (next: boolean) => {
      setLoading(true);
      try {
        await putMCPEnabled(next);
        setEnabled(next);
        setSaved(true);
        setTimeout(() => setSaved(false), 2000);
      } catch (err) {
        console.warn('toggle failed', err);
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  /** FR-18: 单工具启停 — 乐观更新, PUT 失败回滚并 toast 如实报错。 */
  const onToggleTool = useCallback(
    async (tool: MCPTool, next: boolean) => {
      setBusyTool(tool.name);
      const prev = tools;
      setTools(ts => ts.map(t => (t.name === tool.name ? { ...t, enabled: next } : t)));
      try {
        await putMCPToolEnabled(tool.name, next);
        setToast(`工具 ${tool.name} 已${next ? '启用' : '停用'} (重启后生效)`);
      } catch (err) {
        setTools(prev);
        // R2-P3-3: 透传后端信封文案 (409「registry 未 seed…」), 不吞 detail
        const why = getApiErrorMessage(err) || '未知错误';
        setToast(`工具 ${tool.name} 启停失败 (${why}), 已回滚`);
        console.warn('mcp tool toggle failed', err);
      } finally {
        setBusyTool(null);
        setTimeout(() => setToast(''), 2500);
      }
    },
    [tools],
  );

  // Copy stdio config to clipboard
  const copyConfig = useCallback(async () => {
    // 优先用后端 /api/settings/mcp/config 构造的配置 (cwd 由服务端推导, 随部署位置自适应);
    // 拉取失败时兜底为无 cwd 版本 (需用户自行在项目根目录启动)。
    const text = stdioConfig ?? JSON.stringify(
      { mcpServers: { hotspot: { command: 'python', args: ['-m', 'backend.mcp_stdio_main'] } } },
      null,
      2,
    );
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        setToast('已复制 stdio 配置到剪贴板');
      } else {
        // Fallback for older browsers
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        setToast('已复制 (fallback)');
      }
      setTimeout(() => setToast(''), 2500);
    } catch (err) {
      setToast('复制失败');
      setTimeout(() => setToast(''), 2500);
    }
  }, [stdioConfig]);

  const readTools = tools.filter((t) => t.category === 'read');
  const writeTools = tools.filter((t) => t.category === 'write');

  return (
    <div className="settings-shell" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--sn-row)' }}>
      <div className="st-head">
        <h2 className="st-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Icon name="wrench" size={16} />
          MCP Server
        </h2>
        <p className="st-sub2">
          暴露 {readTools.length || 0} 读 + {writeTools.length || 0} 写共 {tools.length || 0} 个工具给 AI Agent (Claude Desktop / Cursor / Trae / Workbuddy)，
          可在下表逐个启停。
          关闭后 AI 仍可对话, 但读不到数据库, 写不了 Wiki; 排查 AI 工具有无响应时第一检查这里.
          stdio 用于本地 IDE, sse 用于远端调用; 启停变更重启后生效。
        </p>
        <div className="st-headops">
          <StatusBadge tone={enabled === null ? 'warn' : enabled ? 'ok' : 'neutral'} dot>
            {enabled === null ? '状态未知' : enabled ? '已启用' : '已禁用'}
          </StatusBadge>
        </div>
      </div>

      {/* 启用 toggle + 保存提示 */}
      <div className="st-section">
        <div className="st-section-body">
          <div className="st-rule">
            <span className="st-label">启用 MCP</span>
            <div className="st-ctrl">
              <button
                role="switch"
                aria-checked={Boolean(enabled)}
                disabled={loading}
                className="st-switch"
                onClick={() => onToggle(!(enabled ?? false))}
                style={{ width: 32, height: 16 }}
              />
              {saved && (
                <span className="st-ab-msg ok inline-flex items-center gap-1"><Icon name="check-circle" size={12} />已保存 (重启后生效)</span>
              )}
              {toast && (
                <span className="st-ab-msg mute">{toast}</span>
              )}
            </div>
          </div>

          {/* Transport hints */}
          <div className="st-rule">
            <span className="st-label">传输方式</span>
            <div className="st-ctrl" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 4 }}>
              <span style={{ fontFamily: 'var(--sn-mono)', fontSize: 11, color: 'var(--sn-ink-2)' }}>
                stdio: <code style={{ color: 'var(--sn-mint)' }}>python -m backend.mcp_stdio_main</code>
              </span>
              <span style={{ fontFamily: 'var(--sn-mono)', fontSize: 11, color: 'var(--sn-ink-2)' }}>
                sse: <code style={{ color: 'var(--sn-mint)' }}>{sseUrl}</code>
              </span>
            </div>
          </div>

          {/* Copy config */}
          <div className="st-rule" style={{ borderBottom: 'none' }}>
            <span className="st-label">接入配置</span>
            <div className="st-ctrl">
              <button
                className="st-btn"
                onClick={copyConfig}
                aria-label="复制 stdio 配置"
              >
                <Icon name="copy" size={12} />
                复制 stdio 配置 (Claude Desktop / Trae / Cursor / Workbuddy)
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Tools list */}
      <div className="st-section">
        <h3 style={{ margin: '0 0 var(--sn-row) 0', fontSize: 'var(--sn-fs-h3)', color: 'var(--sn-ink)' }}>
          工具清单 · {tools.length}
        </h3>
        <div className="st-section-body" style={{ padding: 0 }}>
          <DataTable columns={buildToolColumns(onToggleTool, busyTool)} rows={[...readTools, ...writeTools]} rowKey={t => t.name} stickyHeader={false} />
        </div>
      </div>
    </div>
  );
}