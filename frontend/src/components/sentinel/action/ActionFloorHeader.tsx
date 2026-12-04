import { Icon } from '../../../primitives/Icon';
/**
 * ActionFloorHeader — 行动层页头 + 数据源降级提示条 (B5 从 SentinelActionPage 抽出)
 *
 * 纯展示: kicker / 标题 / 副标题为静态文案; notice 由容器 load() 的失败计数驱动。
 * 两个兄弟节点用 Fragment 返回, DOM 结构与拆分前一致。
 */

interface ActionFloorHeaderProps {
  /** 有 N 个数据源本次未返回时的提示文案 (null = 不渲染提示条) */
  notice: string | null;
}

export function ActionFloorHeader({ notice }: ActionFloorHeaderProps) {
  return (
    <>
      <header className="ac-head">
        <div>
          <span className="ac-kicker">ACTION FLOOR</span>
          <h1 className="ac-h1">今日<b>行动</b><span> / 04</span></h1>
          <p className="ac-sub">案件从主张到产物的执行闭环在上方指挥台推进；复习栈与判读队列在其下同步维护。</p>
        </div>
      </header>

      {notice && (
        <p className="ac-banner" role="status">
          <Icon name="alert-triangle" size={13} />
          {notice}
        </p>
      )}
    </>
  );
}
