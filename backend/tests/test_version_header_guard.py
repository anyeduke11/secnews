"""版本门禁守卫 — 根 AGENTS.md 头部必须携带可解析的版本锚点.

背景 (v0.11.0 P0-3): ``check_agents_version()`` 在正则匹配不到时返回 ``[]``,
于是把 ``> **当前状态 (2026-12-01, v0.8.12)**`` 改成 ``> **当前状态**：...``
后, 门禁静默变成空转, ``generate_meta --check`` 仍打印 OK。
本守卫让「锚点缺失」本身成为失败。
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"


@pytest.fixture(scope="module")
def gm():
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    return importlib.import_module("generate_meta")


def _write(doc: Path, text: str) -> Path:
    doc.write_text(text, encoding="utf-8")
    return doc


def test_missing_version_header_is_an_error(gm, tmp_path, monkeypatch):
    doc = _write(tmp_path / "AGENTS.md", "# T\n\n> **当前状态**：规则见下。\n")
    monkeypatch.setattr(gm, "AGENTS_DOC_SOURCES", (doc,))
    errors = gm.check_agents_version()
    assert errors, "头部缺版本号必须报错，不能静默通过"
    assert "当前状态" in errors[0]


def test_matching_version_is_clean(gm, tmp_path, monkeypatch):
    version = gm.get_app_version()
    doc = _write(
        tmp_path / "AGENTS.md",
        f"# T\n\n> **当前状态 (2026-12-18, v{version})**：规则见下。\n",
    )
    monkeypatch.setattr(gm, "AGENTS_DOC_SOURCES", (doc,))
    assert gm.check_agents_version() == []


def test_mismatched_version_is_reported(gm, tmp_path, monkeypatch):
    doc = _write(
        tmp_path / "AGENTS.md",
        "# T\n\n> **当前状态 (2026-12-18, v0.0.0)**：规则见下。\n",
    )
    monkeypatch.setattr(gm, "AGENTS_DOC_SOURCES", (doc,))
    errors = gm.check_agents_version()
    assert len(errors) == 1 and "v0.0.0" in errors[0]


def test_real_root_agents_md_has_version_anchor(gm):
    doc = gm.AGENTS_DOC_SOURCES[0]
    assert gm._AGENTS_VERSION.search(doc.read_text(encoding="utf-8")), (
        "仓库根 AGENTS.md 头部必须保留 `当前状态 (YYYY-MM-DD, vX.Y.Z)` 形态"
    )
