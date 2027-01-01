/**
 * useUrlSearchParam — 读取当前 URL 查询参数, 运行期 query 变化时触发重渲染。
 *
 * 在 react-router 路由树内优先读 LocationContext (导航/回退都会更新);
 * 脱离路由上下文渲染时 (如组件级单测) 回退读 window.location.search,
 * 并监听 popstate 以响应浏览器前进/后退。
 */
import { useContext, useEffect, useReducer } from 'react';
import { UNSAFE_LocationContext } from 'react-router-dom';

export function useUrlSearchParam(name: string): string {
  const locationCtx = useContext(UNSAFE_LocationContext) as
    | { location?: { search?: string } }
    | null;
  const routerSearch = locationCtx?.location?.search;
  const [, forceUpdate] = useReducer((n: number) => n + 1, 0);

  useEffect(() => {
    if (routerSearch !== undefined) return;
    window.addEventListener('popstate', forceUpdate);
    return () => window.removeEventListener('popstate', forceUpdate);
  }, [routerSearch]);

  const search = routerSearch ?? (typeof window !== 'undefined' ? window.location.search : '');
  return new URLSearchParams(search).get(name) ?? '';
}
