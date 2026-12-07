#!/usr/bin/env python3
"""GitHub Actions workflow 语义守卫（G-V：让「绿」重新意味着「对」）。

为什么需要本脚本（DEV-0522 教训）：
  `.github/workflows/ci.yml` 曾把 `working-directory:` 写在 `uses:` step 上 ——
  YAML 完全合法（`yaml.safe_load` 通过），但 Actions 语义非法，backend job **0 秒即红**，
  且因为失败发生在解析期，日志里没有任何测试输出，排查成本极高（CI 损坏 97 天的同类形态）。
  `actionlint` 能查这类问题但需要额外系统依赖（本仓 pre-commit 维持离线可用口径），
  故这里用最小允许键集把**已踩过的这一类**机械化下来，并顺带把 G-V 出口里的
  「job 带超时」变成可执行断言（AGENTS.md 规则 12：技术原则写成守卫测试）。

检查项（全部只读，违例 exit 1）：
  C1  YAML 可解析；
  C2  step 键集合法：`uses:` step 不得出现 `run` / `shell` / `working-directory`；
      `run:` step 不得出现 `uses` / `with`；两侧都不得出现未知键（拼写错误同样拦下）；
  C3  每个 job 必须声明 `timeout-minutes`（G-V 可数判定「CI job 全绿且带超时」）。

用法：
    python3 scripts/check_ci_workflows.py            # 扫 .github/workflows/*.yml
    python3 scripts/check_ci_workflows.py a.yml b.yml # 扫指定文件（pre-commit 传入 staged 文件）
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"

# GitHub Actions 官方 step 键集（https://docs.github.com/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idsteps）
_STEP_COMMON_KEYS = frozenset(
    {
        "id",
        "if",
        "name",
        "env",
        "continue-on-error",
        "timeout-minutes",
    }
)
_STEP_USES_KEYS = _STEP_COMMON_KEYS | {"uses", "with"}
_STEP_RUN_KEYS = _STEP_COMMON_KEYS | {"run", "shell", "working-directory"}
_STEP_JOB_LEVEL_KEYS = _STEP_COMMON_KEYS | {
    "uses",
    "with",
    "run",
    "shell",
    "working-directory",
}


def _check_steps(job_id: str, job: dict, findings: list[str]) -> None:
    for index, step in enumerate(job.get("steps") or [], start=1):
        where = f"{job_id} step#{index}"
        if not isinstance(step, dict):
            findings.append(f"{where}: step 不是映射（实际 {type(step).__name__}）")
            continue
        keys = {str(k) for k in step}
        if "uses" in keys and "run" in keys:
            findings.append(f"{where}: 同时出现 uses 与 run（Actions 不允许）")
            continue
        allowed = (
            _STEP_USES_KEYS
            if "uses" in keys
            else _STEP_RUN_KEYS
            if "run" in keys
            else _STEP_JOB_LEVEL_KEYS
        )
        for bad in sorted(keys - allowed):
            kind = "uses" if "uses" in keys else "run" if "run" in keys else "无 run/uses"
            findings.append(
                f"{where}: 键 `{bad}` 在 {kind} step 上非法（Actions 语义错误，"
                f"job 会在解析期 0 秒失败）"
            )


def _check_job(job_id: str, job: dict, findings: list[str]) -> None:
    if not isinstance(job, dict):
        return
    if job.get("uses"):  # reusable workflow：steps 在被复用文件内
        return
    if "timeout-minutes" not in job and job.get("steps"):
        findings.append(f"{job_id}: 缺 `timeout-minutes`（G-V 出口要求 CI job 带超时）")
    _check_steps(job_id, job, findings)


def check_file(path: Path) -> list[str]:
    import yaml

    findings: list[str] = []
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # C1
        return [f"{path.name}: YAML 解析失败 → {type(exc).__name__}: {exc}"]
    if not isinstance(doc, dict):
        return [f"{path.name}: 顶层不是映射"]
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return [f"{path.name}: 缺 `jobs`（或为空）"]
    for job_id, job in jobs.items():
        _check_job(str(job_id), job if isinstance(job, dict) else {}, findings)
    return [f"{path.name} {f}" for f in findings]


def main(argv: list[str]) -> int:
    targets = [Path(a) for a in argv[1:]]
    if not targets:
        targets = sorted(WORKFLOW_DIR.glob("*.y*ml"))
    if not targets:
        print(f"check-ci-workflows: 未找到 workflow 文件（{WORKFLOW_DIR}）", file=sys.stderr)
        return 1
    findings: list[str] = []
    for path in targets:
        findings.extend(check_file(path))
    if findings:
        print("check-ci-workflows FAILED:", file=sys.stderr)
        for line in findings:
            print(f"  - {line}", file=sys.stderr)
        return 1
    print(f"check-ci-workflows-ok ({len(targets)} file(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
