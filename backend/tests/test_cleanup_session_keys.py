"""v0.11.0 R1 — scripts/cleanup_session_keys.py 守卫 (dry-run 默认 + 保留窗口).

覆盖:
1. plan() 纯函数: 按 updated_at 保留近 N 天, 缺失/非数值 updated_at 不误删;
2. dry-run (不 --apply) 不写盘;
3. apply 前先备份, 备份保留被剪除条目, 主文件只剩保留集;
4. 无可剪除条目时 apply 不写盘、不产备份。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "cleanup_session_keys.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("cleanup_session_keys", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_index(path: Path, entries: dict) -> None:
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


def _entry(ts: float) -> dict:
    return {
        "key": "intel:x", "role": "intel", "session_id": "sid",
        "session_file": "/tmp/sid.jsonl", "updated_at": ts,
    }


def test_plan_keeps_recent_drops_stale(tmp_path):
    mod = _load_mod()
    now = 1_000_000_000.0
    idx = tmp_path / "session-keys.json"
    _write_index(idx, {
        "fresh": _entry(now - 1 * 86400),      # 近 1 天 → 保留
        "stale": _entry(now - 40 * 86400),     # 40 天 → 剪除
        "edge": _entry(now - 29 * 86400),      # 29 天 → 保留
        "no_ts": {"key": "intel:no_ts", "role": "intel"},  # 缺 updated_at → 保留
    })
    r = mod.plan(idx, days=30, now=now)
    assert r["total"] == 4
    assert r["drop_keys"] == ["stale"]
    assert set(r["keep_keys"]) == {"fresh", "edge", "no_ts"}


def test_dry_run_does_not_write(tmp_path):
    mod = _load_mod()
    now = 1_000_000_000.0
    idx = tmp_path / "session-keys.json"
    _write_index(idx, {"stale": _entry(now - 40 * 86400)})
    before = idx.read_text(encoding="utf-8")
    r = mod.plan(idx, days=30, now=now)  # dry-run 只 plan
    assert r["drop"] == 1
    assert idx.read_text(encoding="utf-8") == before  # 未改
    assert not list(tmp_path.glob("*.bak"))


def test_apply_backs_up_then_prunes(tmp_path):
    mod = _load_mod()
    now = 1_000_000_000.0
    idx = tmp_path / "session-keys.json"
    _write_index(idx, {
        "fresh": _entry(now - 1 * 86400),
        "stale": _entry(now - 40 * 86400),
    })
    r = mod.apply_cleanup(idx, days=30, now=now)
    assert r["written"] is True
    assert r["drop"] == 1
    # 主文件只剩保留集
    after = json.loads(idx.read_text(encoding="utf-8"))
    assert set(after) == {"fresh"}
    # 备份存在且含被剪除条目
    assert r["backup"] is not None
    backup = json.loads(Path(r["backup"]).read_text(encoding="utf-8"))
    assert set(backup) == {"fresh", "stale"}


def test_apply_noop_when_nothing_stale(tmp_path):
    mod = _load_mod()
    now = 1_000_000_000.0
    idx = tmp_path / "session-keys.json"
    _write_index(idx, {"fresh": _entry(now - 1 * 86400)})
    r = mod.apply_cleanup(idx, days=30, now=now)
    assert r["written"] is False
    assert r["backup"] is None
    assert not list(tmp_path.glob("*.bak"))


def test_script_has_dry_run_gate_marker():
    """D-6 守卫: cleanup 类脚本必须带 dry-run 门标记。"""
    text = _SCRIPT.read_text(encoding="utf-8")
    assert "--apply" in text
    assert "dry-run" in text


def test_concurrent_put_during_cleanup_is_not_lost(tmp_path, monkeypatch):
    """并发: 快照读之后后端 put 新键 → 写回不得把新键覆盖掉。

    ``SessionKeyIndex.put`` 是无跨进程锁的读改写 — 清理脚本若按旧快照整表
    覆盖, 期间写入的会话索引就丢了。写回前重读最新表、只删仍 stale 的候选键
    才安全。
    """
    mod = _load_mod()
    now = 1_000_000_000.0
    idx = tmp_path / "session-keys.json"
    _write_index(idx, {
        "fresh": _entry(now - 86400),
        "stale": _entry(now - 40 * 86400),
    })
    orig_load = mod._load
    state = {"calls": 0}

    def load_then_put(path):
        table = orig_load(path)
        state["calls"] += 1
        if state["calls"] == 1:
            # 快照刚读完的同一刻: 后端写入一条新会话索引
            injected = dict(table)
            injected["new_during_cleanup"] = _entry(now)
            _write_index(path, injected)
        return table

    monkeypatch.setattr(mod, "_load", load_then_put)
    r = mod.apply_cleanup(idx, days=30, now=now)
    after = json.loads(idx.read_text(encoding="utf-8"))
    assert r["written"] is True
    assert "stale" not in after
    assert set(after) == {"fresh", "new_during_cleanup"}


def test_concurrent_apply_calls_leave_valid_index(tmp_path):
    """并发: 多个 apply 同时跑 → 文件不损坏, stale 剪除, fresh 全在。"""
    import threading

    mod = _load_mod()
    now = 1_000_000_000.0
    idx = tmp_path / "session-keys.json"
    _write_index(idx, {
        **{f"fresh{i}": _entry(now - 86400) for i in range(20)},
        **{f"stale{i}": _entry(now - 40 * 86400) for i in range(20)},
    })
    errors: list = []

    def worker():
        try:
            mod.apply_cleanup(idx, days=30, now=now)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    after = json.loads(idx.read_text(encoding="utf-8"))
    assert set(after) == {f"fresh{i}" for i in range(20)}
