"""C-7 (v0.9.0 R2): 引擎 L3 沙箱 — profile 内容 / spawn 装配 / macOS 真机越界写拒绝。

验收 (审计 C-7): 越界写用例全拒; 非 macOS 降级如实标注 (不假装有沙箱)。
"""
from __future__ import annotations

import dataclasses
import os
import subprocess
from pathlib import Path

import pytest

from backend.agent_engine import sandbox as eng_sandbox
from backend.agent_engine.config import EngineConfig, load_config, repo_root
from backend.services.execution_runner.sandbox import (
    build_engine_profile,
    sandbox_supported,
    wrap_engine_argv,
)


def _cfg(tmp_path: Path, **over) -> EngineConfig:
    cfg = dataclasses.replace(
        load_config({"AGENT_ENGINE_TOKEN": "t"}),
        entry=tmp_path / "main.js",
        agent_dir=tmp_path / "agent",
        sessions_dir=tmp_path / "sessions",
    )
    return dataclasses.replace(cfg, **over) if over else cfg


class TestProfileContent:
    def test_profile_write_allowlist_and_loopback_only(self, tmp_path) -> None:
        allowed = tmp_path / "workspace"
        allowed.mkdir()
        profile = build_engine_profile(
            write_paths=[str(allowed)],
            deny_read_paths=[str(tmp_path / ".env")],
        )
        assert "(deny default)" in profile
        # 写: 仅声明路径 (+ 临时目录), 不得出现全盘写放行
        assert f'(allow file-write* (subpath "{os.path.realpath(str(allowed))}"))' in profile
        assert '(allow file-write* (subpath "/"))' not in profile
        # 读: 凭据载体定向禁读
        assert f'(deny file-read* (subpath "{os.path.realpath(str(tmp_path / ".env"))}"))' in profile
        # 网: 仅 loopback, 不出公网
        assert '(allow network-outbound (remote ip "localhost:*"))' in profile
        assert '(allow network-outbound (remote ip "*:*"))' not in profile

    def test_wrap_engine_argv_prefix(self) -> None:
        argv = wrap_engine_argv(["node", "/x/main.js"], "(version 1)")
        assert argv[:4] == ["/usr/bin/sandbox-exec", "-p", "(version 1)", "--"]
        assert argv[-2:] == ["node", "/x/main.js"]


class TestSpawnCommand:
    def test_escape_hatch_disables_sandbox(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv(eng_sandbox.ENGINE_SANDBOX_ENV, "0")
        argv, mode = eng_sandbox.build_spawn_command(_cfg(tmp_path))
        assert mode == "disabled"
        assert argv == ["node", str(tmp_path / "main.js")]

    def test_unavailable_platform_returns_plain_argv(self, tmp_path, monkeypatch) -> None:
        monkeypatch.delenv(eng_sandbox.ENGINE_SANDBOX_ENV, raising=False)
        monkeypatch.setattr(eng_sandbox, "sandbox_supported", lambda: False)
        argv, mode = eng_sandbox.build_spawn_command(_cfg(tmp_path))
        assert mode == "unavailable"
        assert argv == ["node", str(tmp_path / "main.js")]

    def test_sandbox_mode_wraps_and_covers_runtime_dirs(self, tmp_path, monkeypatch) -> None:
        monkeypatch.delenv(eng_sandbox.ENGINE_SANDBOX_ENV, raising=False)
        monkeypatch.setattr(eng_sandbox, "sandbox_supported", lambda: True)
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        # allowed_paths 只接受仓库内相对路径 (出仓项由 _anchor_allowed_path 丢弃);
        # 测试用临时目录做 B1 项时显式绕过锚定, 只为验证「allowlist 进入写面」。
        from backend.agent_engine import config as eng_config

        monkeypatch.setattr(eng_config, "_anchor_allowed_path", lambda item: Path(item))
        cfg = _cfg(tmp_path, allowed_paths_env=str(workspace))
        argv, mode = eng_sandbox.build_spawn_command(cfg)
        assert mode == "sandbox-exec"
        assert argv[:2] == ["/usr/bin/sandbox-exec", "-p"]
        profile = argv[2]
        # 引擎运行目录必须可写 (会话/审计/快照/agentDir), B1 allowlist 同享
        for p in (cfg.sessions_dir, cfg.agent_dir, cfg.audit_log.parent, workspace):
            assert f'(allow file-write* (subpath "{os.path.realpath(str(p))}"))' in profile


@pytest.mark.skipif(not sandbox_supported(), reason="仅 macOS sandbox-exec 可用")
class TestRealDrill:
    """真机 drill: 允许目录可写, 越界写 (仓库根) 被内核拒。"""

    def _run(self, profile: str, script: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["/usr/bin/sandbox-exec", "-p", profile, "--", "/bin/sh", "-c", script],
            capture_output=True, text=True, timeout=20,
        )

    def test_allowed_write_ok_out_of_bound_write_denied(self, tmp_path) -> None:
        allowed = tmp_path / "allowed"
        allowed.mkdir()
        profile = build_engine_profile(write_paths=[str(allowed)])

        ok = self._run(profile, f"echo ok > '{allowed}/a.txt'")
        assert ok.returncode == 0, ok.stderr
        assert (allowed / "a.txt").read_text().strip() == "ok"

        # 越界目标: 仓库根 (不在 write allowlist, 且不在临时目录豁免内)
        target = repo_root() / "__engine_sandbox_deny_probe.txt"
        denied = self._run(profile, f"echo bad > '{target}'")
        assert denied.returncode != 0
        assert not target.exists()
