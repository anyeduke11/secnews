"""集中配置中心（Pydantic Settings）

- 单例 config 直接 import 使用
- 环境变量前缀：HOTSPOT_*
- 默认读取项目根目录下的 .env

Note: This file was merged from ``backend/config.py`` to resolve a
conflict between the ``backend/config`` module and the
``backend/config/`` package (Phase 16 Hybrid AI).
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
# 仓库根 (backend/ 的上级) — .env 所在地, 相对路径的稳定锚点 (P0-9/F0-12a)
_REPO_ROOT = BASE_DIR.parent

# v0.6.3 P1-2: 显式加载仓库根 .env —— 此前仅 pydantic-settings 读 HOTSPOT_*
# 前缀字段, 而 LLM provider 凭据 (SENSENOVA_API_KEY 等) 走 os.getenv,
# 生效与否全凭 crawl4ai 库侧 load_dotenv 是否被顺带 import (审计发现 #5
# "凭据加载靠巧合")。override=False: 真实环境变量始终优先于 .env。
load_dotenv(BASE_DIR.parent / ".env", override=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="HOTSPOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    # 默认仅监听回环地址：全 API 无认证，绑 0.0.0.0 会把写接口暴露给整个局域网。
    # 确需局域网访问时显式设置 HOTSPOT_HOST=0.0.0.0。
    host: str = "127.0.0.1"
    port: int = 8000

    # Paths
    log_dir: Path = BASE_DIR / "logs"
    db_path: Path = BASE_DIR / "hotspot.db"
    # v0.8.8 P2.5 C2.1: backup_dir 已移除 — 备份链退役, 备份语义由「可拷贝」
    # 改为「可重建」(冷层 llm-wiki-2.0/feed/ → 热层, 见 scripts/rebuild_hot_index.py)
    # v1.0 T01: data 目录单一配置源 (export 缓存等), 测试环境经 HOTSPOT_DATA_DIR 隔离
    data_dir: Path = BASE_DIR / "data"
    # v0.5 M2-T6: 分类型存储 (HOT/WARM/COLD/FROZEN)
    # 默认与 hotspot.db 同目录, 启动期 ATTACH
    warm_db_path: Path = BASE_DIR / "hotspot-warm.db"
    cold_db_path: Path = BASE_DIR / "hotspot-cold.db"
    # COLD 加密 master key (env HOTSPOT_COLD_DB_KEY); 留空 = 不加密 (dev)
    cold_db_key: str = ""

    # Cache
    cache_ttl_seconds: int = 300
    cache_maxsize: int = 64

    # Collection
    # cadence 修正批: 300→1800。5 分钟全量轮询 87 源(含 62 个敌对性政企站)
    # 是 crawler_runs 噪声与封禁风险的根源; 资讯时效目标 30 分钟。
    # per-source 差异节奏走 crawler_sources.cadence_seconds (migration 109)。
    collect_interval_seconds: int = 1800
    # v0.4.0 注: collect_timeout_seconds / collect_single_source_timeout 为预留 —
    # 抓取超时目前在 fetchers.py 内按路径各自设置, 待统一 BackendSession 接线后启用
    collect_timeout_seconds: int = 60
    collect_single_source_timeout: int = 30
    # v0.8.7 P3-D (DEV-0290): gate_detect 限频预算可调。
    # 旧值 6/60s 系「商汤免费 rpm」时代常量; 现 gate 走付费 sensenova key
    # (flash-lite, max_tokens=8), 采集爆发期 (catchup/夜间批) 单小时 300+ 调用
    # 全被限频 → gate 检测能力空转 (t24 观测 398 rate_limited/24h)。
    # 默认 20/60s = 1200/h 上限, env HOTSPOT_GATE_RATE_MAX 可调; ollama 不受限频。
    gate_rate_max: int = 20
    gate_rate_window_s: int = 60
    # v0.8.8 P4 R-10: 七段主干链路埋点开关 (trunk stage span → audit_log)。
    # 默认开; env HOTSPOT_TRUNK_TRACE=0 可关。关闭后主链行为不变 (span 写入
    # 本身 fail-open, 双保险见 observability_records.stage_span)。
    trunk_trace_enabled: bool = True
    # v1.8: 启动时自动追抓「本周一 → 现在」(真实全网抓取);
    # 测试环境必须关闭 (conftest autouse fixture), env HOTSPOT_CATCHUP_ON_STARTUP 可覆盖
    catchup_on_startup: bool = True

    # Logging
    log_level: str = "INFO"
    log_max_bytes: int = 50 * 1024 * 1024  # 50MB
    log_backup_count: int = 5

    # Proxy
    proxy_mode: str = "off"  # off / auto / manual

    # Quality
    quality_strict_mode: bool = False
    quality_min_score: int = 50
    # v0.4.0 注: quality_url_check_enabled 为预留 — URL 内容校验由 collect_all
    # 尾部 post-ingest 链统一执行 (独立调度已收敛); interval 同样由链内节奏决定
    quality_url_check_enabled: bool = True
    quality_url_check_timeout: int = 8
    quality_url_check_interval_seconds: int = 300
    # v0.4.0: 接线到 source_reputation_rebuild 调度间隔
    quality_reputation_interval_seconds: int = 21600

    # v1.4 Knowledge
    local_wiki_enabled: bool = False
    local_wiki_path: str = ""
    local_wiki_readonly: bool = True
    # v1.4 Phase 1c Group N: Obsidian watchdog (knowledge/ .md file watcher)
    knowledge_watchdog_enabled: bool = True

    # v1.7 Phase 6 Task 6.2: Feature Flags
    # 控制 v1.7 新功能的启用状态; 默认开启已稳定功能, 未稳定功能默认关闭
    feature_tag: bool = True              # 标签系统 (Phase 1)
    feature_auto_extract: bool = True      # 三层自动提取 (Phase 1)
    feature_annotation: bool = True      # 笔记/标注 (Phase 2)
    feature_unified_search: bool = True   # 统一跨层搜索 (Phase 3)
    feature_tech_stack: bool = True       # 技术栈管理 (Phase 2)
    # 待观察功能 (默认关闭, 验证后再开启)
    # P0-3 (2026-08-15): 以下三个 flag 对应的前端 UI 均已可达 (ReviewMode/
    # AlertMode/RecommendationSidebar), flag=False 时路由不注册 → 前端 404。
    # 后端实现完备 (数据流断裂问题由 Phase 3 修复), 因此改为默认开启,
    # 消除"页面可达但 API 404"的脱钩。
    feature_review: bool = True           # SM-2 间隔复习 (Phase 2)
    feature_alert: bool = True            # 告警规则 + SSE (Phase 3)
    feature_recommendation: bool = True   # 个性化推荐 (Phase 4)
    feature_personalization: bool = False # 个人画像 EMA (Phase 4)
    feature_source_health: bool = True    # 数据源健康指示 (Phase 4)
    feature_digest: bool = True          # 每日简报 (Phase 4)
    # v1.8: feature_kv_cache 已删除 (kv_cache_service 于 Phase 7 移除)
    # v1.7 Phase 7 Option A: MCP server 替代 Phase 5 内部 hotspot-agent
    feature_mcp: bool = True       # MCP Server (Phase 7, 替代 feature_agent)
    # v0.9.0 V2 (owner 裁决, docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md):
    # pi 执行体默认开 — 与 feature gate `agent_engine` 语义对齐 (消除「引擎控制面开、
    # 执行体关」的相反叙述, PRD §3.6 #2 / R11 / V2-5)。gate 是控制面开关
    # (路由注册 + autostart + job 调度), 本开关是执行体的二次确认开关, 两者同时为真
    # 才实际执行 (见 execution_runner.execute_plan 双闸)。
    # 回滚方式: HOTSPOT_PI_EXECUTOR_ENABLED=false (仅停执行体) 或回关 gate
    # (backend/config/feature_gates.toml `agent_engine = false`, 连带控制面与 job)。
    # 边界契约 (目录 allowlist / 命令黑名单 / 工具白名单 / 审计+快照) 见
    # docs/v0.9.0/V0.9.0_PI_SCOPE.md §1 B1~B4。
    pi_executor_enabled: bool = True
    # v0.6.3: feature_workbench_ui 已删除 — workbench 5 视图并入 SecNews 看板

    # v0.5 M3.5: llm-wiki-2.0 知识真源（md 文件优先, SQLite 退化为索引）
    # 默认开启；env HOTSPOT_LLM_WIKI_V2=false 退回 v0.4 knowledge/ 路径
    # 关闭后 wiki_archiver / retention_engine job 跳过调度，ai_hub 仍可写
    # （但写入目标改为 knowledge/，与 v0.4 行为一致）
    llm_wiki_v2: bool = True
    # repo root (BASE_DIR = backend/, llm-wiki-2.0/ 在 repo 根目录与 knowledge/ 平级)
    llm_wiki_v2_path: Path = BASE_DIR.parent / "llm-wiki-2.0"

    # v0.8.6 P0-9 / 审计 F0-12a (R6): 磁盘路径字段统一锚定到仓库根。
    # 此前 env 提供的相对路径 (如 HOTSPOT_DB_PATH=data/hotspot.db) 按启动
    # CWD 解析 — 换目录启动即打开全新空库, 却 ATTACH 真实 warm 库
    # (磁盘上 0 字节 data/hotspot.db 为证, main/warm 读写分裂)。.env 就在
    # 仓库根, 相对路径语义随之锚定: 任意 CWD 启动解析到同一文件。
    @field_validator(
        "log_dir", "db_path", "data_dir",
        "warm_db_path", "cold_db_path", "llm_wiki_v2_path",
        mode="after",
    )
    @classmethod
    def _anchor_to_repo_root(cls, v: Path) -> Path:
        p = Path(v)
        if not p.is_absolute():
            p = _REPO_ROOT / p
        # 注意: 不做 resolve() — 符号链接解析会改变路径表示 (macOS /var →
        # /private/var), 破坏 conftest 按会话根字符串前缀做的 T01 隔离断言;
        # 锚定仓库根已足以保证 CWD 无关。
        return p


# 全局单例
config = Settings()


def resolve_bind_host(host: str) -> str:
    """回环绑定守卫 (P0-B) — ``run.py`` 与 ``backend.main.__main__`` 共用。

    SecNews 定位是单人本地工作站, 而全 API 默认无 token —— 绑非回环等于把
    写接口开放给整个局域网。非回环 host 在未显式设置 ``HOTSPOT_ALLOW_LAN=1``
    时强制改回 ``127.0.0.1``。
    """
    if host in ("127.0.0.1", "localhost", "::1"):
        return host
    if os.getenv("HOTSPOT_ALLOW_LAN") == "1":
        return host
    print(
        f"[warn] 忽略 HOTSPOT_HOST={host!r}: 个人工作站默认仅监听回环; "
        "确需局域网访问请设 HOTSPOT_ALLOW_LAN=1 (并先给 API 加鉴权)。",
        flush=True,
    )
    return "127.0.0.1"


__all__ = ["BASE_DIR", "Settings", "config", "resolve_bind_host"]