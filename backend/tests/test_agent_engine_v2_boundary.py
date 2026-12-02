"""v0.9.0 V2 引擎边界测试 — PI_SCOPE §1 B1~B4 (目录 allowlist / 命令黑名单 / 工具白名单 / 审计快照)

意图 (为什么这些断言必须存在):
- 边界只在「后端物化 + 引擎消费」两侧一致时才成立: 名单若两处各抄一份, 迟早漂移;
  故断言 payload **直接来自** command_guard.exec_deny_policy_payload (同源)。
- fail-closed 是默认态: 未设 ``AGENT_ENGINE_ALLOWED_PATHS`` / 策略文件缺失, 引擎必须
  一个目录都写不了、一条 bash 都跑不了 —— 任何「默认放开」都会把 owner 的
  「全部放开前期裁决限制」变成「无限制」。
- B3 只允许通过 ``AGENT_ENGINE_TOOLS`` env 放开, 删 env 即回滚: 断言 supervisor 的
  ``setdefault("none")`` 与 config.ts 的解析语义不被后续改动悄悄放宽。
- 既有 ``validate_command_argv`` (白名单) 语义必须保持不变: 它是 dsh 退役后迁来的
  argv 守卫, 被 execution_runner / agent_bridge / triggers 三方消费, V2 只新增 API。

命名留痕 (Rule 7): 本文件的 B1~B4 指 ``docs/v0.9.0/V0.9.0_PI_SCOPE.md`` §1 的**边界契约**,
与 DEV-0425 里表示**批次**的「B1 活化四件」同名不同义, 见该文件 docstring 与 DEV-0463。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.agent_engine import agentdir
from backend.agent_engine.config import EngineConfig, load_config
from backend.services import command_guard as cg


def _cfg(tmp_path: Path, **overrides: str) -> EngineConfig:
    env = {
        "AGENT_ENGINE_TOKEN": "test-token",
        "AGENT_ENGINE_AGENT_DIR": str(tmp_path / "agent"),
        "AGENT_ENGINE_SESSIONS_DIR": str(tmp_path / "sessions"),
        **overrides,
    }
    return load_config(env)


# ---------------------------------------------------------------------------
# B1: AGENT_ENGINE_ALLOWED_PATHS
# ---------------------------------------------------------------------------


def test_allowed_paths_empty_by_default_is_fail_closed(tmp_path: Path) -> None:
    """未设 env = 不放开任何目录 (owner「删 env 即回滚」的可验证形式)。"""
    cfg = _cfg(tmp_path)
    assert cfg.allowed_paths == ()
    payload = agentdir.tool_policy_payload(cfg)
    assert payload["allowedPaths"] == []


def test_allowed_paths_relative_anchors_to_repo_root(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    cfg = _cfg(tmp_path, AGENT_ENGINE_ALLOWED_PATHS="workspace/, llm-wiki-2.0 ")
    assert cfg.allowed_paths == (root / "workspace", root / "llm-wiki-2.0")


def test_allowed_paths_drops_escapes_and_repo_root_itself() -> None:
    """`..` 越出仓库根、仓库根自身 (= 放开全仓) 都不算有效 allowlist 项。"""
    root = Path(__file__).resolve().parents[2]
    cfg = _cfg(
        Path("/tmp"),
        AGENT_ENGINE_ALLOWED_PATHS="../outside,workspace/..,/etc,workspace/x/..",
    )
    # workspace/.. = 仓库根 → 丢; /etc 与 ../outside 在根外 → 丢; workspace/x/.. = workspace → 留
    assert cfg.allowed_paths == (root / "workspace",)


def test_policy_rejects_paths_inside_protected_trees(tmp_path: Path) -> None:
    """env 误把 backend/ 放进 allowlist: 物化时剔除并留痕, 不静默当成已放开。"""
    cfg = _cfg(tmp_path, AGENT_ENGINE_ALLOWED_PATHS="workspace/,backend,backend/services")
    payload = agentdir.tool_policy_payload(cfg)
    assert payload["allowedPaths"] == [str(cfg.session_cwd / "workspace")]
    assert sorted(Path(p).name for p in payload["rejectedAllowedPaths"]) == ["backend", "services"]


def test_ensure_agent_dir_writes_tool_policy(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, AGENT_ENGINE_ALLOWED_PATHS="workspace/")
    agentdir.ensure_agent_dir(cfg)
    path = cfg.tool_policy_path
    assert path.is_file()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["snapshotsDir"] == str(cfg.snapshots_dir)
    assert payload["snapshotMaxBytes"] == agentdir.SNAPSHOT_MAX_BYTES
    # 幂等: 内容不变不重写
    before = path.stat().st_mtime_ns
    agentdir.ensure_agent_dir(cfg)
    assert path.stat().st_mtime_ns == before


def test_command_deny_payload_is_single_source(tmp_path: Path) -> None:
    """引擎侧名单 = command_guard 导出, 杜绝两处各抄一份 (漂移即边界失效)。"""
    cfg = _cfg(tmp_path)
    assert agentdir.tool_policy_payload(cfg)["commandDeny"] == cg.exec_deny_policy_payload()


# ---------------------------------------------------------------------------
# B2: command_guard 黑名单 (新增 API, 不动白名单)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("command", "denied"),
    [
        ("python3 scripts/check.py", False),
        ("ls -la workspace", False),
        ("rm -rf workspace/tmp", True),
        ("cat a && rm b", True),
        ("curl -s https://example.com", True),
        ("git push --force", True),
        ("git status", False),
        ("pip install requests", True),
        ("sqlite3 backend/hotspot.db", True),
        ("python3 -c 'import os'", True),
        ("echo $(whoami)", True),
        ("eval $CMD", True),
        ("kill -9 1234", True),
        ('echo "a;b"', False),
    ],
)
def test_deny_reason_command(command: str, denied: bool) -> None:
    reason = cg.deny_reason_command(command)
    assert bool(reason) is denied, f"{command!r} → {reason!r}"


def test_validate_command_argv_whitelist_semantics_unchanged() -> None:
    """V2 只新增 deny API: 白名单入口的行为不能被顺手改动 (三方消费方依赖它)。"""
    assert cg.validate_command_argv(["python3", "-c", "print(1)"]) == ["python3", "-c", "print(1)"]
    with pytest.raises(cg.CommandNotAllowedError):
        cg.validate_command_argv(["rm", "-rf", "x"])
    # 空 argv 直通 (原语义)
    assert cg.validate_command_argv([]) == []


def test_exec_deny_policy_matches_module_constants() -> None:
    payload = cg.exec_deny_policy_payload()
    assert payload["deniedBasenames"] == sorted(cg.DENIED_BASENAMES)
    assert payload["gitDeniedFlags"] == sorted(cg.DENIED_GIT_FLAGS)
    assert payload["packageDeniedSubcommands"]["pip"] == sorted(cg.DENIED_PACKAGE_SUBCOMMANDS["pip"])
    assert payload["dynamicSyntaxMarkers"] and payload["shellSeparators"]


# ---------------------------------------------------------------------------
# B3: 工具白名单仍由 env 显式决定, 删 env 即回滚
# ---------------------------------------------------------------------------


def test_supervisor_env_defaults_tools_to_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.agent_engine import supervisor

    monkeypatch.delenv("AGENT_ENGINE_TOOLS", raising=False)
    cfg = _cfg(tmp_path)
    env = supervisor._env(cfg)
    assert env["AGENT_ENGINE_TOOLS"] == "none"
    assert env["AGENT_ENGINE_TOOL_POLICY"] == str(cfg.tool_policy_path)


def test_supervisor_env_respects_explicit_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.agent_engine import supervisor

    monkeypatch.setenv("AGENT_ENGINE_TOOLS", "read,bash,write")
    env = supervisor._env(_cfg(tmp_path))
    assert env["AGENT_ENGINE_TOOLS"] == "read,bash,write"


# ---------------------------------------------------------------------------
# §0 隐患①: 会话 cwd 不再回落引擎源码树
# ---------------------------------------------------------------------------


def test_session_cwd_is_repo_root_not_engine_dir(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    root = Path(__file__).resolve().parents[2]
    assert cfg.session_cwd == root
    assert cfg.session_cwd != cfg.cwd  # spawn cwd 仍是 agent-engine/ (node 解析依赖)
    assert agentdir.tool_policy_payload(cfg)["repoRoot"] == str(root)


def test_client_sends_session_cwd(tmp_path: Path) -> None:
    from backend.agent_engine.client import client_from_config

    cfg = _cfg(tmp_path)
    with client_from_config(cfg) as client:
        assert client._session_cwd == str(cfg.session_cwd)


def test_client_create_session_body_omits_cwd_without_config() -> None:
    """无 session_cwd 的老构造方式: 不发 cwd 字段, 由引擎按策略 repoRoot 兜底。"""
    from backend.agent_engine.client import AgentEngineClient

    captured: dict[str, object] = {}

    class _Stub(AgentEngineClient):
        def _request(self, method, path, body=None):
            captured["body"] = body
            return {"id": "s"}

    _Stub(base_url="http://127.0.0.1:1", token="t").create_session("intel")
    assert "cwd" not in captured["body"]
