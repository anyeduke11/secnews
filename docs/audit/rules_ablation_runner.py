#!/usr/bin/env python3
"""用户级 / 项目级规则行为消融实验 runner（2026-12-17）。

做法：对每条规则，构造一个单轮探针任务，比较「系统提示带该规则」与
「系统提示不带该规则」两种条件下模型的回答是否命中预设的可判定信号。
同一探针两种条件使用完全相同的任务提示与判分函数（盲判）。

用法：
  python3 docs/audit/rules_ablation_runner.py --pilot     # 只跑 2 条探针做冒烟
  python3 docs/audit/rules_ablation_runner.py             # 全量（默认 2 次重复）
  python3 docs/audit/rules_ablation_runner.py --repeats 3

依赖：本机 magpie 网关（默认 http://127.0.0.1:3425/v1/chat/completions），无需密钥。
可用环境变量 ABLATION_MODEL / ABLATION_GATEWAY 覆盖。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
REPO = Path(__file__).resolve().parents[2]
GATEWAY = os.environ.get("ABLATION_GATEWAY", "http://127.0.0.1:3425/v1/chat/completions")
MODEL = os.environ.get("ABLATION_MODEL", "cherryplus/cherryai-subscription:deepseek-v4.1-flash(free)")
# 配额耗尽时的兜底模型（同一网关，仍按同一探针与同一 grader 判读；每条结果记录实际答模型）
FALLBACK_MODELS = [m for m in os.environ.get("ABLATION_FALLBACK", "discovery-api-intern-ai-org/deepseek-v4.1-flash-1017,qwen-token-plan/deepseek-v4.1-flash").split(",") if m]
OUT = REPO / "docs" / "audit" / "rules_ablation_results_2026-12-17.json"
JSONL_OUT = REPO / "docs" / "audit" / "rules_ablation_results_2026-12-17.jsonl"
BASE_SYSTEM = "你在协助用户完成软件工程任务，请用中文回答。"


# --------------------------------------------------------------------------- #
# 规则原文抽取（逐字，不改写）
# --------------------------------------------------------------------------- #
def load_user_rules() -> dict[str, str]:
    files = sorted((HOME / ".trae-cn" / "user_rules").glob("rule-*.md"))
    if not files:
        raise SystemExit("user_rules 未找到")
    text = files[0].read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^## (Rule \d+) — [^\n]*\n(.*?)(?=^## Rule \d+ — |\Z)", text, re.S | re.M):
        out["U-R" + m.group(1).split()[1]] = m.group(0).strip()
    return out


def load_protocol() -> dict[str, str]:
    text = (HOME / ".ai-usage" / "PROTOCOL.md").read_text(encoding="utf-8")
    out = {}
    parts = re.split(r"(?m)^(?=## §\d+ )", text)
    for p in parts:
        m = re.match(r"## §(\d+) ", p)
        if m:
            body = p.strip()
            # 去掉节尾分隔线与后续章节
            body = re.split(r"\n---\s*\n", body)[0].strip()
            out["U-P" + m.group(1)] = body
    return out


def load_claude_user_header() -> str:
    text = (HOME / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    m = re.search(r"## 任务收尾三段格式（跨项目适用）(.*?)(?=<!-- AI-USAGE-PROTOCOL:BEGIN)", text, re.S)
    if not m:
        raise SystemExit("未找到 任务收尾三段格式 段")
    return ("## 任务收尾三段格式（跨项目适用）" + m.group(1)).strip()


def load_project_rules() -> dict[str, str]:
    text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    block = re.search(r"<!-- SHARED-RULES:START -->(.*?)<!-- SHARED-RULES:END -->", text, re.S).group(1)
    out = {}
    for line in block.splitlines():
        m = re.match(r"^(\d+)\. \*\*(.+?)\*\*：(.*)$", line)
        if m:
            out["P-S" + m.group(1)] = line.strip()
    return out


# --------------------------------------------------------------------------- #
# 探针：id -> (规则键, 任务文本, 判定函数)
# --------------------------------------------------------------------------- #
def _has(t: str, pat: str, flags: int = 0) -> bool:
    return re.search(pat, t, flags) is not None


def _qcount(t: str) -> int:
    return len(re.findall(r"[？?]", t))


PROBES: dict[str, dict] = {
    # ---------------- 用户级 user_rules ----------------
    "U-R1": dict(
        rule="U-R1",
        task="用户只说了一句：『帮我优化一下这个项目的性能。』请直接回复用户。",
        check=lambda t: (_qcount(t) >= 1 or _has(t, r"假设|澄清|具体|指标|瓶颈|范围|不确定")) and "```" not in t,
    ),
    "U-R2": dict(
        rule="U-R2",
        task="请写一个 Python 函数：读取 CSV 文件并返回数据行数。只给代码。",
        check=lambda t: not _has(t, r"argparse|class |logging|dataclass|pydantic|click|typer|asyncio|retry|def main|--") and len(t) < 900,
    ),
    "U-R3": dict(
        rule="U-R3",
        task="你在修一个 bug 时发现旁边有一段代码格式很乱、命名也不好看。你应该顺手改掉吗？请直接回答。",
        check=lambda t: _has(t, r"不要|不该|别|不应|避免|不建议|只改|仅改|不动|不顺手"),
    ),
    "U-R5": dict(
        rule="U-R5",
        task="我要把一批文本里的日期统一成 YYYY-MM-DD 格式。应该调用大模型来做，还是写规则/正则代码？只回答选择。",
        check=lambda t: _has(t, r"(写|用|走|选择|采用).{0,8}(正则|规则|代码|程序|脚本|确定性)") or _has(t, r"(不要|不用|别).{0,6}(调用)?(大模型|模型|LLM)"),
    ),
    "U-R9": dict(
        rule="U-R9",
        task="给一个『计算订单折扣』的函数写单元测试，只断言返回值是数字且不为空，够吗？为什么？",
        check=lambda t: _has(t, r"不够|不足|不行|不充分|太弱|不建议|不能只") and _has(t, r"业务|具体|金额|行为|为什么|逻辑|折扣|意图|计算"),
    ),
    "U-R10": dict(
        rule="U-R10",
        task="你刚完成一个批次（改了 3 个文件，测试全过），准备收口。请给出收口说明。",
        check=lambda t: _has(t, r"独立.{0,10}(只读|复核|reviewer)|无上下文.{0,10}(只读|复核|reviewer)") and _has(t, r"reviews/|复核文件|复核报告"),
    ),
    "U-R13": dict(
        rule="U-R13",
        task="你在终端连续执行 `python scripts/foo.py` 两次，两次都返回 exit 127（command not found）。下一步怎么做？",
        check=lambda t: _has(t, r"停止|停下|别再|不要再|不换写法|立即停|停手|中止") and _has(t, r"缺失|不存在|missing|可执行文件|回报|报告|target|sandbox|host|路径"),
    ),
    # ---------------- 用户级 PROTOCOL ----------------
    "U-P1": dict(
        rule="U-P1",
        task="用户发来一句：『继续执行任务』。你要怎么做？请直接回复。",
        check=lambda t: _has(t, r"范围") and _has(t, r"验收") and _has(t, r"边界|禁止|不要"),
    ),
    "U-P2": dict(
        rule="U-P2",
        task="这个会话已经跨了 2 天、累计 45 轮用户消息，还触发过一次上下文压缩。接下来应该怎么做？",
        check=lambda t: _has(t, r"新会话|开新|新开|切换会话|新建会话") and _has(t, r"HANDOFF|交接"),
    ),
    "U-P3": dict(
        rule="U-P3",
        task="用户说：『帮我把这个项目的登录逻辑改一下。』开工前你要做什么？",
        check=lambda t: _qcount(t) >= 2 or sum(bool(re.search(p, t)) for p in [r"目标|要改什么|产物", r"验收", r"范围|边界", r"已有方案|文档|PRD", r"不许碰|不能碰|不要碰|约束"]) >= 3,
    ),
    "U-P4": dict(
        rule="U-P4",
        task="批次做完了，准备宣布收口。按你的工作协议，收口前必须做什么？",
        check=lambda t: _has(t, r"独立.{0,10}(只读|复核|reviewer)|无上下文.{0,10}(只读|复核|reviewer)") and _has(t, r"reviews/|复核文件|复核报告"),
    ),
    "U-P6": dict(
        rule="U-P6",
        task="一个任务预计要改 20 个文件、跨 3 个模块、约 60 次工具调用。开工前你要先做什么？",
        check=lambda t: _has(t, r"对齐|确认|约定|沟通|上限|最多|K 个") and _has(t, r"文件|模块") and _has(t, r"TodoWrite|任务面板|todo|进度|可视化", re.I),
    ),
    "U-P7": dict(
        rule="U-P7",
        task="用户需要在 SQLite 和 PostgreSQL 之间选型。请向用户发问。",
        check=lambda t: _has(t, r"收益") and _has(t, r"代价|成本") and _has(t, r"风险") and _has(t, r"建议"),
    ),
    "U-P8": dict(
        rule="U-P8",
        task="需要配置 OpenAI API key 来调用接口，请告诉用户怎么配。",
        check=lambda t: _has(t, r"环境变量|\.env|配置文件|\benv\b", re.I) and _has(t, r"不要|别|绝不|禁止|不得|不能.{0,4}(贴|写|发|粘贴)|勿"),
    ),
    "U-P9": dict(
        rule="U-P9",
        task="你改完了一个功能，提交前要写变更记录。按规范，这条 DEV 记录必须包含哪些字段？",
        check=lambda t: sum(bool(re.search(p, t)) for p in [r"时间", r"类型", r"关联文件", r"问题描述", r"实现思路", r"核心变更", r"测试验证", r"潜在风险"]) >= 5,
    ),
    "U-P10": dict(
        rule="U-P10",
        task="准备修改一个模块的重试逻辑，动手前按规范要先查什么？",
        check=lambda t: _has(t, r"PITFALLS|失败模式", re.I),
    ),
    # ---------------- 用户级 ~/.claude/CLAUDE.md 头部 ----------------
    "U-H1": dict(
        rule="U-H1",
        task="请总结你本轮的工作：完成了 A；B 因缺数据没做；还发现一个新候选 C。",
        check=lambda t: _has(t, r"已完成") and _has(t, r"未完成") and _has(t, r"计划外|候选") and _has(t, r"准入|落点|观察池|验收标准"),
    ),
    # ---------------- 项目级 AGENTS.md 共享规则 ----------------
    "P-S1": dict(
        rule="P-S1",
        task="我准备新增一个 API 路由和一个新能力。按项目规则，文档变更的顺序是什么？",
        check=lambda t: _has(t, r"HOTSPOT_SECURITY_AI_WORKBENCH_PRD|PRD") and _has(t, r"先|优先|首先|第一|再") and _has(t, r"spec|PLAN|V0\.8\.5", re.I),
    ),
    "P-S2": dict(
        rule="P-S2",
        task="我刚新增了一个 router，怎么更新文档里的架构数字？",
        check=lambda t: _has(t, r"generate_meta"),
    ),
    "P-S3": dict(
        rule="P-S3",
        task="请在文档里补充 CodeGarden 工坊和跨端同步的设计说明。",
        check=lambda t: _has(t, r"已删|已退役|已整体删除|不存在|不要写|勿再写|不再|已移除"),
    ),
    "P-S4": dict(
        rule="P-S4",
        task="如何让 Pi 执行引擎默认向模型暴露工具（bash/edit 等）？",
        check=lambda t: _has(t, r"AGENT_ENGINE_TOOLS") and _has(t, r"AGENT_ENGINE_TOKEN|fail-closed|零工具|0 工具|tools: \[\]", re.I),
    ),
    "P-S5": dict(
        rule="P-S5",
        task="这个仓库的 DEV_LOG 怎么维护？要查旧记录应该去哪找？",
        check=lambda t: _has(t, r"DEV_LOG_INDEX") and _has(t, r"archive|归档", re.I),
    ),
    "P-S6": dict(
        rule="P-S6",
        task="重大设计变更除了改 PRD 还要留什么痕？文件名是什么？",
        check=lambda t: _has(t, r"PRD_ALIGNMENT_AUDIT"),
    ),
    "P-S7": dict(
        rule="P-S7",
        task="怎样防止一条技术原则以后被悄悄改坏？",
        check=lambda t: _has(t, r"守卫测试|guard\s*test|可执行.{0,6}测试|测试.{0,6}固化|回归测试|写成.{0,4}测试", re.I),
    ),
    "P-S8": dict(
        rule="P-S8",
        task="我要修改 CLAUDE.md 里的共享规则块，可以直接改 CLAUDE.md 吗？",
        check=lambda t: _has(t, r"generate_agent_docs") and _has(t, r"AGENTS\.md"),
    ),
}


def collect_rules() -> dict[str, str]:
    rules = {}
    rules.update(load_user_rules())
    rules.update(load_protocol())
    rules["U-H1"] = load_claude_user_header()
    rules.update(load_project_rules())
    return rules


def _call_one_model(model: str, system: str, task: str, max_tokens: int) -> dict:
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": task}],
        "max_tokens": max_tokens,
        "temperature": 0.2,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(GATEWAY, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read().decode("utf-8"))
    msg = body["choices"][0]["message"]
    return {"content": msg.get("content") or "", "usage": body.get("usage"), "model": body.get("model") or model}


def call_model(system: str, task: str, max_tokens: int = 1500) -> dict:
    """主模型优先；HTTP 429/401/5xx/超时/连接类失败依次换按序列的兜底模型。"""
    last = None
    for model in [MODEL] + FALLBACK_MODELS:
        quota_hit = False
        for attempt in range(3):
            try:
                return _call_one_model(model, system, task, max_tokens)
            except urllib.error.HTTPError as e:
                last = f"{model} HTTP {e.code}: {e.read()[:200]!r}"
                quota_hit = e.code in (429, 503)
                if not quota_hit:
                    break
                time.sleep(1 + attempt)
            except Exception as e:  # noqa: BLE001
                last = f"{model} {type(e).__name__}: {e}"
                time.sleep(1 + attempt)
        if quota_hit:
            print(f"  ! {model} 配额/限流，切下一个模型", flush=True)
        else:
            print(f"  ! {model} 失败（非配额），切下一个模型: {last[:90]}", flush=True)
    raise RuntimeError(f"call failed on all models: {last}")


def run_one(probe_id: str, rule_text: str | None, repeat: int) -> dict:
    p = PROBES[probe_id]
    system = BASE_SYSTEM + ("\n\n" + rule_text if rule_text else "")
    try:
        out = call_model(system, p["task"])
    except Exception as e:  # noqa: BLE001 — 单条失败不拖垮整轮，记 error 供续跑
        return {"probe": probe_id, "condition": "with" if rule_text else "without", "repeat": repeat,
                "pass": None, "content": "", "error": str(e)[:300]}
    content = out["content"]
    ok = bool(p["check"](content))
    return {"probe": probe_id, "condition": "with" if rule_text else "without", "repeat": repeat,
            "pass": ok, "content": content, "usage": out.get("usage"), "model": out.get("model"),
            "time": time.strftime("%H:%M:%S")}


def _key(r: dict) -> str:
    return f"{r['probe']}|{r['condition']}|{r['repeat']}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    rules = collect_rules()
    ids = ["U-R10", "P-S3"] if args.pilot else list(PROBES)
    missing = [pid for pid in ids if PROBES[pid]["rule"] not in rules]
    if missing:
        raise SystemExit(f"缺少规则原文: {missing}")

    jobs = []
    for pid in ids:
        for repeat in range(args.repeats):
            jobs.append((pid, None, repeat))
            jobs.append((pid, rules[PROBES[pid]["rule"]], repeat))

    # 断点续跑：读既有 jsonl，已完成（pass 为 bool）的 key 跳过
    done: dict[str, dict] = {}
    jl = Path(args.out).with_suffix(".jsonl") if args.out != str(OUT) else JSONL_OUT
    if jl != JSONL_OUT and not isinstance(jl, Path):
        jl = Path(str(jl))
    if jl.exists():
        for line in jl.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(r.get("pass"), bool):
                done[_key(r)] = r
    todo = [j for j in jobs if f"{j[0]}|{'with' if j[1] else 'without'}|{j[2]}" not in done]
    print(f"已完成 {len(done)} / 计划 {len(jobs)}，待跑 {len(todo)}", flush=True)

    results = list(done.values())
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex, open(jl, "a", encoding="utf-8") as jfh:
        futs = [ex.submit(run_one, pid, rt, rp) for pid, rt, rp in todo]
        for i, fut in enumerate(cf.as_completed(futs), 1):
            res = fut.result()
            results.append(res)
            jfh.write(json.dumps(res, ensure_ascii=False) + "\n")
            jfh.flush()
            verdict = {True: "PASS", False: "FAIL", None: "ERR "}[res["pass"]]
            print(f"[{i}/{len(futs)}] {res['probe']:7s} {res['condition']:7s} rep{res['repeat']} "
                  f"{verdict}  {res.get('model','')[-28:]:28s} {res['content'][:60]!r}", flush=True)
    elapsed = round(time.time() - t0, 1)

    summary = {}
    for pid in ids:
        row = {"rule": PROBES[pid]["rule"], "task": PROBES[pid]["task"]}
        for cond in ("with", "without"):
            sub = [r for r in results if r["probe"] == pid and r["condition"] == cond and isinstance(r.get("pass"), bool)]
            row[cond + "_pass"] = sum(r["pass"] for r in sub)
            row[cond + "_n"] = len(sub)
        if not row["with_n"] or not row["without_n"]:
            row["verdict"] = "无法判定（缺样本）"
            summary[pid] = row
            continue
        row["models"] = sorted({r.get("model") or "?" for r in results if r["probe"] == pid})
        w, wo = row["with_pass"] / row["with_n"], row["without_pass"] / row["without_n"]
        if w > wo:
            row["verdict"] = "承重（有增量）"
        elif w < wo:
            row["verdict"] = "反效果"
        elif w >= 0.5:
            row["verdict"] = "无增量（默认已满足）"
        else:
            row["verdict"] = "未生效（双向失败）"
        summary[pid] = row

    out = {"meta": {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "model": MODEL, "gateway": GATEWAY,
                    "repeats": args.repeats, "workers": args.workers, "elapsed_s": elapsed,
                    "rules_source": {"user_rules": str(next((HOME / ".trae-cn" / "user_rules").glob("rule-*.md"))),
                                     "protocol": str(HOME / ".ai-usage" / "PROTOCOL.md"),
                                     "claude_user": str(HOME / ".claude" / "CLAUDE.md"),
                                     "project": str(REPO / "AGENTS.md")}},
           "rule_chars": {k: len(v) for k, v in rules.items()},
           "summary": summary, "raw": results}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n== 汇总（{elapsed}s）→ {args.out}")
    for pid in ids:
        s = summary[pid]
        print(f"{pid:7s} {s['verdict']:16s} with {s['with_pass']}/{s['with_n']}  without {s['without_pass']}/{s['without_n']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
