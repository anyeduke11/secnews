// 拆分自 ItemDetailDialog.tsx: 弹窗顶部标题栏 (图标 + 标题 + 关闭按钮), 纯展示件。
import { Icon } from '../primitives/Icon';

type ItemDetailDialogHeaderProps = {
  onClose: () => void;
};

export function ItemDetailDialogHeader({ onClose }: ItemDetailDialogHeaderProps) {
  return (
    <div className="flex items-center justify-between mb-3">
      <h3 className="text-sm font-bold flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
        <Icon name="file-text" size={16} />
        条目详情
      </h3>
      <button
        onClick={onClose}
        className="btn-ghost px-2 py-0.5 text-xs"
        aria-label="关闭"
      >
        <Icon name="x" size={14} />
      </button>
    </div>
  );
}