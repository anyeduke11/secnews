/**
 * OrgProfileCard — 组织画像维护卡 (v0.8.10 P4, Q2=A 仅人工 CRUD)
 *
 * 挂在 设置 → 通用 区段。数据: GET /api/org-profiles; 写: POST / PATCH / DELETE。
 * 画像字段 (tech_stack / compliance_obligations) 是场景化建议确定性匹配的输入,
 * 因此这里只做人工维护, 不做 AI 自动补项 (Q2=A 已裁决)。
 */
import { useCallback, useEffect, useState } from 'react';
import {
  createProfile,
  deleteProfile,
  listProfiles,
  updateProfile,
  type OrgProfile,
  type OrgProfileStatus,
} from '../../api/orgProfile';
import { useConfirm } from '../../primitives/Confirm';

const TLP_OPTIONS = ['', 'WHITE', 'GREEN', 'AMBER', 'RED'];

const splitList = (raw: string): string[] =>
  raw.split(/[,，、]/).map(s => s.trim()).filter(Boolean);

interface FormState {
  name: string;
  industry: string;
  techStack: string;
  compliance: string;
  environment: string;
  tlp: string;
}

const EMPTY_FORM: FormState = {
  name: '',
  industry: '',
  techStack: '',
  compliance: '',
  environment: '',
  tlp: '',
};

export function OrgProfileCard() {
  const askConfirm = useConfirm();
  const [profiles, setProfiles] = useState<OrgProfile[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await listProfiles();
      setProfiles(Array.isArray(data.items) ? data.items : []);
    } catch (e) {
      setProfiles([]);
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const resetForm = () => { setForm(EMPTY_FORM); setEditingId(null); };

  const startEdit = (p: OrgProfile) => {
    setEditingId(p.id);
    setForm({
      name: p.name,
      industry: p.industry ?? '',
      techStack: p.tech_stack.join(', '),
      compliance: p.compliance_obligations.join(', '),
      environment: p.environment ?? '',
      tlp: p.tlp_preference ?? '',
    });
  };

  const submit = async () => {
    const name = form.name.trim();
    if (!name) { setError('画像名称不能为空'); return; }
    setSaving(true);
    setError(null);
    const input = {
      name,
      industry: form.industry.trim(),
      tech_stack: splitList(form.techStack),
      compliance_obligations: splitList(form.compliance),
      environment: form.environment.trim(),
      tlp_preference: form.tlp.trim(),
    };
    try {
      if (editingId) await updateProfile(editingId, input);
      else await createProfile(input);
      resetForm();
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (p: OrgProfile) => {
    const next: OrgProfileStatus = p.status === 'active' ? 'archived' : 'active';
    setError(null);
    try {
      await updateProfile(p.id, { status: next });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const remove = async (p: OrgProfile) => {
    if (!(await askConfirm({ title: '删除组织画像', message: `确定删除画像「${p.name || `#${p.id}`}」?`, danger: true }))) return;
    setError(null);
    try {
      await deleteProfile(p.id);
      if (editingId === p.id) resetForm();
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="st-card" data-testid="org-profile-card">
      <h3>组织画像</h3>
      <p className="st-raildesc">
        单位技术栈与合规义务 — 场景化建议的匹配输入, 仅人工维护
      </p>

      {error && <p className="st-raildesc" role="alert" style={{ color: 'var(--color-error)' }}>{error}</p>}

      <div className="space-y-1">
        <input
          className="st-input"
          placeholder="画像名称 (必填), 如: 某银行安全运营中心"
          value={form.name}
          onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
          aria-label="画像名称"
        />
        <input
          className="st-input"
          placeholder="行业, 如: 金融 / 能源 / 政务"
          value={form.industry}
          onChange={e => setForm(f => ({ ...f, industry: e.target.value }))}
          aria-label="行业"
        />
        <input
          className="st-input"
          placeholder="技术栈 (逗号分隔), 如: WAF, EDR, 零信任"
          value={form.techStack}
          onChange={e => setForm(f => ({ ...f, techStack: e.target.value }))}
          aria-label="技术栈"
        />
        <input
          className="st-input"
          placeholder="合规义务 (逗号分隔), 如: 等保2.0, 数据安全法"
          value={form.compliance}
          onChange={e => setForm(f => ({ ...f, compliance: e.target.value }))}
          aria-label="合规义务"
        />
        <input
          className="st-input"
          placeholder="环境描述, 如: 混合云 + 本地机房"
          value={form.environment}
          onChange={e => setForm(f => ({ ...f, environment: e.target.value }))}
          aria-label="环境描述"
        />
        <select
          className="st-input"
          value={form.tlp}
          onChange={e => setForm(f => ({ ...f, tlp: e.target.value }))}
          aria-label="情报分级偏好"
        >
          {TLP_OPTIONS.map(t => (
            <option key={t || 'none'} value={t}>{t ? `TLP:${t}` : '情报分级偏好 (可选)'}</option>
          ))}
        </select>
        <div className="flex items-center gap-2">
          <button type="button" className="st-btn" onClick={() => { void submit(); }} disabled={saving}>
            {saving ? '保存中…' : editingId ? '保存修改' : '新建画像'}
          </button>
          {editingId && (
            <button type="button" className="st-btn ghost" onClick={resetForm} disabled={saving}>
              取消
            </button>
          )}
        </div>
      </div>

      {profiles === null ? (
        <p className="st-raildesc">载入中…</p>
      ) : profiles.length === 0 ? (
        <p className="st-raildesc">暂无画像, 先新建一条以启用场景化建议。</p>
      ) : (
        <ul className="space-y-1" data-testid="org-profile-list">
          {profiles.map(p => (
            <li
              key={p.id}
              className="flex items-start justify-between gap-2 p-2 rounded border"
              style={{ borderColor: 'var(--sn-line, var(--line))' }}
              data-testid="org-profile-row"
            >
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium">
                  {p.name}
                  <span className="text-xs ml-2" style={{ color: 'var(--text-muted)' }}>
                    {p.status === 'active' ? '启用中' : '已归档'}
                  </span>
                </div>
                <div className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
                  {p.industry || '未填行业'} · {p.tech_stack.join(', ') || '未填技术栈'}
                </div>
                {p.compliance_obligations.length > 0 && (
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    合规: {p.compliance_obligations.join(', ')}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <button type="button" className="st-btn ghost" onClick={() => startEdit(p)}>编辑</button>
                <button type="button" className="st-btn ghost" onClick={() => { void toggleStatus(p); }}>
                  {p.status === 'active' ? '归档' : '启用'}
                </button>
                <button type="button" className="st-btn ghost" onClick={() => { void remove(p); }}>删除</button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}