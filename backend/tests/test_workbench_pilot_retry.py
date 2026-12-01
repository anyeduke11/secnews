"""v0.8.12 B4.2 / FR-P1-03 (AC-13) — 抽取鲁棒解析 + ≤2 次重试 + 失败样本留档。

断言意图 (Rule 9):
- 鲁棒解析: 围栏/前后缀杂质样本不该被浪费成 ai_fail (首调成功, 证明解析侧兜底生效);
- 重试真实发生: 第 N 次才成功 → 结果非 None 且调用计数 = N (若重试是死代码, 计数=1);
- 耗尽后 fail-soft 不变: 全失败 → None (pilot 仍打 knowledge:ai_fail) 且调用封顶 3
  — pi 进程内串行 ~17.6s/次, 上限即成本红线;
- 留档: 最终失败落 jsonl 一行 (stage/ref/raw 截断/error), AC-13 复盘归因依赖它;
- B1 语义不回退: advice 侧 caller 异常仍立即 None 不重试, 字面兜底路径不受影响
  (relevance 异常用例在 test_advice_suppression.py, 同批 -k 运行验证)。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.repository.advice_repo import AdviceRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services import advice_service as adv
from backend.services import intel_service, org_profile_service
from backend.services import knowledge_intake_service as intake

_AI_OK = json.dumps(
    {
        "title": "OpenSSH regreSSHion 检测要点",
        "body": "## 背景\nOpenSSH 预认证 RCE。\n\n## 检测\n比对版本并关注异常进程。",
        "prerequisites": ["具备 SSH 服务资产清单"],
        "counter_examples": ["仅内网且已打补丁的环境不适用"],
        "evidence_refs": [{"material_id": "model-fake", "hash": "model-fake"}],
        "review_at": "2027-03-01T00:00:00+00:00",
    },
    ensure_ascii=False,
)
_JUNK = "抱歉，我无法按 JSON 输出这段知识。"  # 无花括号 → 两轮解析都救不回来


class FakeCaller:
    """按脚本返回输出; 元素为异常则抛出。计数用于证明重试确实发生/封顶。"""

    def __init__(self, outputs: list) -> None:
        self.outputs = list(outputs)
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        out = self.outputs[min(self.calls, len(self.outputs) - 1)]
        self.calls += 1
        if isinstance(out, BaseException):
            raise out
        return out


@pytest.fixture()
def intel_repo(temp_db):
    return IntelRepository()


def _insert_intel(repo: IntelRepository, *, iid: str = "i1") -> None:
    repo.insert(
        {
            "id": iid,
            "intel_domain": "vulnerability",
            "item_type": "vulnerability",
            "anchor_hotspot_id": f"h_{iid}",
            "payload": {"summary": "OpenSSH regreSSHion", "cve_ids": ["CVE-2024-6387"]},
            "confidence": 0.9,
            "status": "confirmed",
        }
    )


def _archive_lines(archive_dir: Path) -> list[dict]:
    lines: list[dict] = []
    for path in sorted(archive_dir.glob("ai-failures-*.jsonl")):
        for text in path.read_text(encoding="utf-8").splitlines():
            if text.strip():
                lines.append(json.loads(text))
    return lines


# ---------------------------------------------------------- (a) 鲁棒解析
def test_fenced_and_noisy_output_parses_on_first_attempt(intel_repo) -> None:
    cases = [
        ("i1", f"结论如下:\n```json\n{_AI_OK}\n```\n\n以上为知识条目。"),  # 围栏+前后缀
        ("i2", f"这是结果: {_AI_OK} 备注: 默认复核周期 {{}} 单位天"),        # 裸 JSON+花括号杂质
    ]
    for iid, text in cases:  # 每条独立 intel: 避免幂等短路导致误判未调用
        _insert_intel(intel_repo, iid=iid)
        caller = FakeCaller([text])
        result = intake.generate_from_intel(
            iid, ai_caller=caller, intel_repo=intel_repo
        )
        assert result is not None, text[:40]  # 杂质样本不该算 ai_fail
        assert caller.calls == 1              # 首调即成功 = 解析侧生效, 非靠重试


# ---------------------------------------------------------- (b) 重试真实发生
def test_second_attempt_success_no_fail(intel_repo, monkeypatch, tmp_path) -> None:
    _insert_intel(intel_repo)
    monkeypatch.setenv("HOTSPOT_AI_FAILURE_ARCHIVE_DIR", str(tmp_path))
    caller = FakeCaller([_JUNK, _AI_OK])
    result = intake.generate_from_intel("i1", ai_caller=caller, intel_repo=intel_repo)
    assert result is not None
    assert caller.calls == 2  # WHY: 重试确实发生 (死代码重试会停在 1)
    assert _archive_lines(tmp_path) == []  # 恢复成功不留失败档


def test_caller_exception_then_success_retries(intel_repo, tmp_path, monkeypatch) -> None:
    _insert_intel(intel_repo)
    monkeypatch.setenv("HOTSPOT_AI_FAILURE_ARCHIVE_DIR", str(tmp_path))
    caller = FakeCaller([RuntimeError("pi timeout"), _AI_OK])
    result = intake.generate_from_intel("i1", ai_caller=caller, intel_repo=intel_repo)
    assert result is not None
    assert caller.calls == 2  # 调用异常与解析失败同口径重试


# ------------------------------------------------- (c)(d) 耗尽 → ai_fail + 封顶 + 留档
def test_all_attempts_fail_records_archive_and_caps_calls(
    intel_repo, tmp_path, monkeypatch
) -> None:
    _insert_intel(intel_repo)
    monkeypatch.setenv("HOTSPOT_AI_FAILURE_ARCHIVE_DIR", str(tmp_path))
    caller = FakeCaller([_JUNK, "也不像 JSON", _JUNK])
    result = intake.generate_from_intel("i1", ai_caller=caller, intel_repo=intel_repo)
    assert result is None  # pilot 据此打 knowledge:ai_fail (fail-soft 不回退)
    assert caller.calls == 3  # 封顶 3 = 1 + 2 重试, 第 3 次失败后不再调
    assert V1KnowledgeRepository().list_intake_drafts() == []  # 不落半截知识
    rows = _archive_lines(tmp_path)
    assert len(rows) == 1
    row = rows[0]
    assert row["stage"] == "knowledge"
    assert row["ref"] == "i1"
    assert row["raw"]  # 最后一次原始输出可复盘
    assert len(row["raw"]) <= 2048
    assert row["error"] and row["ts"] and row["input_sha256"]


# ---------------------------------------------------------- advice 留档 + 语义不回退
@pytest.fixture()
def repos(temp_db):
    return {
        "advice": AdviceRepository(),
        "profile": OrgProfileRepository(),
        "intel": IntelRepository(),
    }


def _seed_matching_profile_and_intel(repos) -> dict:
    """画像与情报字面强相关 (match ≥ 阈值) → 保证进入 AI 抽取环节."""
    org_profile_service.create_profile(
        name="某银行", tech_stack=["nginx 1.25"], repo=repos["profile"]
    )
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id="h-b4",
        payload={"summary": "nginx 1.25 存在高危缺陷, 金融行业广泛部署", "severity": "high"},
    )
    intel_service.confirm(item["id"])
    return item


def test_advice_unparseable_final_failure_archived(repos, tmp_path, monkeypatch) -> None:
    intel = _seed_matching_profile_and_intel(repos)
    monkeypatch.setenv("HOTSPOT_AI_FAILURE_ARCHIVE_DIR", str(tmp_path))
    caller = FakeCaller([_JUNK])
    result = adv.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=caller,
    )
    assert result is None
    assert caller.calls == 2  # advice 维持 B6 一次重试口径 (未被 B4.2 顺手改掉)
    rows = _archive_lines(tmp_path)
    assert len(rows) == 1
    assert rows[0]["stage"] == "advice"
    assert rows[0]["ref"].startswith(intel["id"])
    assert rows[0]["error"] == "json_unparseable"


def test_advice_caller_exception_returns_none_without_retry(repos, tmp_path, monkeypatch) -> None:
    intel = _seed_matching_profile_and_intel(repos)
    monkeypatch.setenv("HOTSPOT_AI_FAILURE_ARCHIVE_DIR", str(tmp_path))
    caller = FakeCaller([RuntimeError("boom")])
    result = adv.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=caller,
    )
    assert result is None  # B6 异常口径不变: 立即 None, 不重试
    assert caller.calls == 1
    rows = _archive_lines(tmp_path)
    assert len(rows) == 1 and rows[0]["stage"] == "advice"  # 异常也要有复盘样本
