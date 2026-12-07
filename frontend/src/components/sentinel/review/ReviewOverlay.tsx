/**
 * ReviewOverlay — 复习栈页内全屏弹层 (2026-09-21 复习栈能力丰富设计稿 §4.2)
 *
 * 单弹层三视图, 页内 state 切换, 零新增路由:
 *  - session 会话视图: 翻卡 (正面=标题+类型+领域徽标, 背面=摘要 excerpt+SM-2 参数),
 *    空格翻面, 1/3/5 评分进下一张; 结束汇总页: 已评数 / 评分分布 / 每张可撤销。
 *  - data 数据视图: 7 日到期预报柱状 / 复习历史流 / 保留率 30d / 评分分布 / 在册+暂停计数。
 *  - manage 管理视图: 全部卡片表格 (暂停/恢复/删除) + 搜索加卡
 *    (GET /api/search?sources=hotspot,knowledge → POST /api/reviews/{type}/{id},
 *    type 按 search 来源映射 hotspot→hotspot, knowledge→knowledge_item)。
 *
 * 视觉: 沿用 sentinel 设计语言, ac-rv-* 命名空间 (sentinel-action.css);
 * 网络调用: 全部经 api/action.ts 强类型函数, 与 SentinelActionPage 同款。
 *
 * B5 (2026-11-18) 绞杀者拆分: 原 584 行单文件按天然边界拆为 review/ 下 4 个文件
 * (reviewModel / ReviewSessionView / ReviewDataView / ReviewManageView),
 * 本文件只保留弹层壳 (tab 切换 + Escape 关闭) 与视图组合; DOM / class / aria 逐字一致。
 */
import '../sentinel-action.css';
import { RV_TABS, type RvView } from './reviewModel';
import { Dialog } from '../../../primitives/Dialog';
import { useTablistNav, tabIdOf, panelIdOf } from '../../../hooks/useTablistNav';
import { ReviewSessionView } from './ReviewSessionView';
import { ReviewDataView } from './ReviewDataView';
import { ReviewManageView } from './ReviewManageView';
import { Icon } from '../../../primitives/Icon';

export type { RvView };

const RV_TAB_KEYS: RvView[] = RV_TABS.map(t => t.key);

/* =====================================================================
 * 弹层壳 (三视图切换 + Escape 关闭)
 * ==================================================================== */
export function ReviewOverlay({
  open,
  view,
  onViewChange,
  onClose,
  onDataChanged,
}: {
  open: boolean;
  view: RvView;
  onViewChange: (v: RvView) => void;
  onClose: () => void;
  onDataChanged: () => void;
}) {
  // Escape / 遮罩关闭 / 焦点圈定由 Dialog 原语统一承担 (DEV-0514 D-5);
  // portal={false} 原位渲染 — ac-rv-* 与 --sn-* 变量都依赖 .sentinel 祖先作用域。
  const onTablistKeyDown = useTablistNav<RvView>({
    keys: RV_TAB_KEYS,
    active: view,
    onSelect: onViewChange,
    tabId: k => tabIdOf('rv', k),
  });
  return (
    <Dialog
      open={open}
      onClose={onClose}
      ariaLabel="复习栈工作台"
      portal={false}
      overlayClassName="p-6 bg-[color-mix(in_srgb,var(--sn-ink)_48%,transparent)]"
      className="ac-rv-modal"
    >
        <header className="ac-rv-head">
          <div className="ac-rv-tabs" role="tablist" aria-label="复习栈视图" onKeyDown={onTablistKeyDown}>
            {RV_TABS.map(t => (
              <button
                key={t.key}
                type="button"
                role="tab"
                id={tabIdOf('rv', t.key)}
                aria-controls={panelIdOf('rv', t.key)}
                aria-selected={view === t.key}
                tabIndex={view === t.key ? 0 : -1}
                className={`ac-rv-tab${view === t.key ? ' is-active' : ''}`}
                onClick={() => onViewChange(t.key)}
              >
                {t.label}
              </button>
            ))}
          </div>
          <button type="button" className="ac-rv-close" aria-label="关闭复习栈" onClick={onClose}>
            <Icon name="x" size={16} />
          </button>
        </header>
        <div
          className="ac-rv-body"
          role="tabpanel"
          id={panelIdOf('rv', view)}
          aria-labelledby={tabIdOf('rv', view)}
        >
          {view === 'session' && <ReviewSessionView onDataChanged={onDataChanged} />}
          {view === 'data' && <ReviewDataView />}
          {view === 'manage' && <ReviewManageView onDataChanged={onDataChanged} />}
        </div>
    </Dialog>
  );
}
