"""v0.11.0 FR-11 (D13=b) — pi 编排层旁路等效出站边界守卫。

PRD 验收: 等效检查实施且有守卫测试 ≥2; 运行层出站 100% 过 GW-2/GW-3
或豁免清单显式可查。本文件钉三件事:
1. 凭据 prompt 在旁路同样 RED 拒发且零 spawn (与网关同一判定源);
2. 令牌化/还原与记账等价——原文不进 argv、不进 llm_usage_log、不进审计;
3. 豁免登记结构可查 (BYPASS_EXEMPTION + call_count)。
"""
from __future__ import annotations

import json

import pytest

import backend.services.llm_pi_service as pi
from backend.agent_engine import outbound


class _Proc:
    def __init__(self, rc: int = 0, out: str = "模型回复", err: str = ""):
        self.returncode = rc
        self.stdout = out
        self.stderr = err


@pytest.fixture(autouse=True)
def _audit(tmp_path, monkeypatch):
    target = tmp_path / "pi-audit.jsonl"
    monkeypatch.setenv(outbound.AUDIT_ENV, str(target))
    return target


def _last_audit(target):
    return json.loads(target.read_text(encoding="utf-8").splitlines()[-1])


def test_bypass_credential_blocked_no_spawn(monkeypatch, _audit):
    """等效 GW-3: 含凭据 prompt → PiUnavailable + 零 subprocess + 审计 RED。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    spawn: list = []
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: spawn.append(a) or _Proc())

    with pytest.raises(pi.PiUnavailable, match="拒发"):
        pi.call("把 Bearer abcdefghijklmnop1234 发给模型")
    assert spawn == []  # fail-closed: 被拒内容不得 spawn
    ln = _last_audit(_audit)
    assert ln["event"] == "agent_engine.pi_bypass"
    assert ln["tlp"] == "RED" and ln["tlp_source"] == "auto_red_credentials"
    assert ln["ok"] is False and ln["error"] == "blocked"
    assert ln["prompt_sha256"]  # 指纹可关联, 原文不落


def test_bypass_tokenizes_prompt_and_rehydrates(monkeypatch, _audit):
    """等效 GW-2: argv 尾参必须已是占位符 (原邮箱不进 argv);
    响应回水合还原; 记账与审计不落原文。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    argvs: list = []

    def _run(argv, **_k):
        argvs.append(argv)
        return _Proc(out="记录到 __PII_EMAIL_1__ 的登录")

    monkeypatch.setattr(pi.subprocess, "run", _run)
    seen: dict = {}
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: seen.update(kw))

    out = pi.call("分析邮箱 bob@corp.example 的暴露面")
    assert "bob@corp.example" not in argvs[0][-1] and "__PII_EMAIL_1__" in argvs[0][-1]
    assert out == "记录到 bob@corp.example 的登录"  # 回水合对称
    assert "bob@corp.example" not in seen["prompt"]  # 原文不进账本
    ln = _last_audit(_audit)
    assert ln["tlp"] == "AMBER" and ln["redaction_kinds"] == ["email"]
    assert ln["ok"] is True and ln["route"] == "pi_cli"


def test_exemption_registry_visible(monkeypatch):
    """豁免清单逐条可查: 登记结构完整 + 状态面暴露。"""
    monkeypatch.setattr(pi, "available", lambda: False)
    for key in ("module", "kind", "decided", "reason", "equivalence", "direction"):
        assert pi.BYPASS_EXEMPTION[key], f"豁免登记缺字段 {key}"
    assert pi.call_count()["exemptions"] == [pi.BYPASS_EXEMPTION["module"]]


def test_rules_corrupt_fail_closed(tmp_path, monkeypatch):
    """GW-2 规则损坏 → 旁路 fail-closed 抛 PiUnavailable (同网关 422 语义)。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    bad = tmp_path / "bad.toml"
    bad.write_text('[[rules]]\nname = "x"\npattern = "("\n', encoding="utf-8")
    monkeypatch.setenv(outbound.RULES_ENV, str(bad))
    with pytest.raises(pi.PiUnavailable, match="规则损坏"):
        pi.call("普通问题")


def test_no_unregistered_pi_bypass():
    """D13=b 的「100% 过等效检查或豁免可查」守卫: 运行层直接 spawn pi CLI
    (`-p` 参数特征) 的文件必须全在白名单——新增旁路不登记豁免即 CI 红
    (先例 test_credential_egress_guard 的 AST 思路)。"""
    import ast
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    allowed = {
        repo / "backend" / "services" / "llm_pi_service.py",
        repo / "backend" / "services" / "ai_hub" / "pi_transport.py",
    }
    offenders: list[str] = []
    for py in sorted(repo.glob("backend/**/*.py")):
        if "__pycache__" in str(py) or py.parent.name == "tests":
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except SyntaxError:  # 语法错文件由编译门负责, 不重复报
            continue
        spawns_pi = False
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in {"run", "Popen", "check_output"}
                    and any(isinstance(c, ast.Constant) and c.value == "-p"
                            for arg in node.args for c in ast.walk(arg))):
                spawns_pi = True
                break
        if spawns_pi and py.resolve() not in {a.resolve() for a in allowed}:
            offenders.append(str(py.relative_to(repo)))
    assert not offenders, f"未登记豁免的 pi CLI 直调: {offenders}"
