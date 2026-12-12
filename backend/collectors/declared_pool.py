"""声明池 (declared pool) — 与「本轮抓取集」分离的源状态 (DEV-0535)。

``BaseCollector.sources`` 历史上同时承担两个角色:

- **声明池** — 本 collector *拥有* 哪些源 (类常量 + 用户注入 + catchup 过滤
  后的结果); 归属隔离 / 常量回填 / renderer 查找都应以它为准;
- **本轮抓取集** — ``collect()`` 每轮用 ``crawler_sources`` 装载结果覆盖。

两者混用一个字段导致自噬: 某一轮装载返回 ``[]`` (paper 行全部 cadence 未
到期) 时声明池一起被清空, 下一轮白名单为空 → 永久 0 源 (PAPER 5 provider
从第 2 个 tick 起停摆, B-0534 复核实测)。

本模块只用描述符把两件事拆开:

- 外部/子类给 ``sources`` 赋值 → 同步刷新 ``_declared_pool`` 快照;
- ``collect()`` 内部改写本轮抓取集 → 走 :meth:`DeclaredPoolMixin._set_fetch_sources`,
  只动实例 ``sources``, 不动声明池。

行为对既有调用方 (catchup 先改 ``sources`` 再调 ``collect``, 测试直接读/写
``collector.sources``) 完全透明。
"""
from __future__ import annotations


class DeclaredPoolMixin:
    """把 ``sources`` 拆成「声明池快照 + 本轮抓取集」的 mixin。"""

    def _init_declared_pool(self) -> None:
        """实例初始化时把类常量拷成自有副本 (避免就地 append 污染类常量)。

        不调用时 ``_declared_sources()`` 会回退到类常量**引用**, 一旦有调用方
        ``collector.sources.append(...)`` 就会改到类级 list, 所有后续实例共享
        污染 (HEAD 既有隐患)。这里显式落一份实例副本。

        同时记下"基线池" (未注入手工源时的声明池): 手工源同步永远以它为基准,
        这样"撤销注入"只需要回到基线, 不可能误删既有源。
        """
        self.sources = list(getattr(type(self), "sources", None) or [])
        self.__dict__["_baseline_pool"] = list(self.sources)

    def __setattr__(self, name: str, value) -> None:
        if name == "sources":
            self.__dict__["_declared_pool"] = list(value or [])
        object.__setattr__(self, name, value)

    @staticmethod
    def _source_key(src: dict) -> tuple[str, str]:
        """源的身份键 = (name, url)。同名同 URL 才算同一个源。

        不能用裸 URL: 不同源可以 legitimately 共用同一入口 (例如手工添加
        某一栏目页与既有源的站点首页), 按 URL 剔除会误删既有源 (B-0536 复核
        P1-A); 反过来只用 name 会漏掉同名不同 URL 的情形。
        """
        return (
            str(src.get("name") or "").strip(),
            str(src.get("url") or "").strip(),
        )

    def _sync_custom_sources(self, extra: list[dict]) -> None:
        """把声明池同步成「基线池 + 本次启用的手工源」。

        每轮采集都调一次, 因此必须**幂等**:

        - 基准恒为**基线池** (``_baseline_pool``): 它不含任何手工源, 所以
          增删手工源不会累积、也不会误删既有源 (声明池只做「增/撤增」, 不做
          「删」—— 任何删除动作都可能误伤既有源, B-0536 复核 P1-A 的教训);
        - 本轮的 ``extra`` 按 (name, url) 身份键与基线去重后追加; ``extra``
          为空时结果就是基线本身 → 等价于「撤销注入」。

        关键点 (B-0535 复核 P1): 基准必须是**基线池**, 不能读 ``self.sources``。
        后者是上一轮的抓取集 (cadence 未到期时为 ``[]``), 用它当基准会把声明
        池截断成空。

        **同 URL 去重不在这里做** —— 它属于「本轮抓取什么」的决策, 在
        ``BaseCollector.collect()`` 的最终抓取集上统一处理。放在声明池里会
        导致「合法共用入口的两个源被删掉一个」(B-0537 复核 P1) 与「表行不在
        常量时仍双抓」两个方向的错误。
        """
        baseline = self.__dict__.get("_baseline_pool")
        if baseline is None:
            baseline = list(getattr(type(self), "sources", None) or [])
            self.__dict__["_baseline_pool"] = list(baseline)
        merged = list(baseline)
        seen = {self._source_key(s) for s in merged}
        for src in extra or []:
            if not isinstance(src, dict):
                continue
            key = self._source_key(src)
            if not key[0]:
                # 无名字的源无法被健康度/去重/日志识别, 直接跳过 (base.collect
                # 的 `_src_by_name` 也以 name 为键, 无名源无意义)
                continue
            if key in seen:
                continue
            merged.append(src)
            seen.add(key)
        # 走 __setattr__: 声明池与本轮抓取集一起重置 (下一轮 collect 会再覆盖抓取集)
        self.sources = merged

    def _declared_sources(self) -> list[dict]:
        """本 collector 的声明池 (未显式赋值时取类常量)。"""
        pool = self.__dict__.get("_declared_pool")
        if pool is None:
            pool = list(getattr(type(self), "sources", None) or [])
        return pool

    def _set_fetch_sources(self, value: list[dict]) -> None:
        """改写「本轮抓取集」, 不动声明池。"""
        self.__dict__["sources"] = value

    @staticmethod
    def _fetch_endpoint(src: dict) -> str:
        """源真正出网的端点 = rss_url > api_url > url。

        去重必须按**实际抓取目标**而不是展示用 ``url``: arXiv 的 14 个领域源
        共用展示页 ``https://arxiv.org/``, 真正区分它们的是各自的
        ``rss_url`` 检索式。按 ``url`` 去重会把 14 个领域砍到 1 个
        (2026-12-09 全量实测 arXiv 轮转用例变红)。``fetch_source`` 的分支
        顺序同样是 rss → json(api) → html(url), 与此保持一致。
        """
        return str(
            src.get("rss_url") or src.get("api_url") or src.get("url") or ""
        ).strip()

    def _finalize_fetch_sources(self, only_source: str | None = None) -> None:
        """「本轮抓取集」的唯一收尾口径 —— 两条装载路径 (registry / 常量回退)
        出来后统一在这里处理, 避免规则只覆盖其中一条:

        1. **显式排除集** (catchup 的 dead 过滤)。放在 registry 出口时对
           「常量回退」路径完全失效 —— 生产 ``ai_security`` 无表行, 死源
           仍每轮被采 (B-0537 复核 P1 实锤)。
        2. **同一端点只抓一次**。放在声明池里会误删「合法共用入口」的源
           (B-0537 复核 P1), 这里只影响本轮抓取, 不改归属池。

        ``only_source`` 强刷豁免排除集: 健康机探活死源必须能命中。
        """
        excluded = set() if only_source is not None else self._excluded_names()
        logger = getattr(self, "logger", None)
        kept: list[dict] = []
        seen: set[str] = set()
        for src in self.sources:
            name = src.get("name")
            if name in excluded:
                if logger is not None:
                    logger.debug(f"excluded by catchup dead-filter: {name!r}")
                continue
            endpoint = self._fetch_endpoint(src)
            if endpoint:
                if endpoint in seen:
                    if logger is not None:
                        logger.debug(
                            f"skip duplicate endpoint in fetch set: {name!r} {endpoint}"
                        )
                    continue
                seen.add(endpoint)
            kept.append(src)
        self._set_fetch_sources(kept)

    def _set_exclusions(self, names) -> None:
        """设置本轮排除的源名 (catchup 的 dead 过滤)。

        必须用**显式排除集**表达, 不能靠把名字从声明池里删掉:
        ``_load_sources_from_registry`` 的出口规则里有一条「未被任何常量认领的
        源归主 collector」, 删掉名字后表行会被这条规则重新纳入, 过滤等于没做
        (B-0536 复核 P2-1 实锤: dead 源仍被采集)。
        """
        self.__dict__["_excluded_set"] = set(names or ())

    def _excluded_names(self) -> set[str]:
        """本轮排除的源名 (未设置时为空集)。"""
        return self.__dict__.get("_excluded_set") or set()


__all__ = ["DeclaredPoolMixin"]
