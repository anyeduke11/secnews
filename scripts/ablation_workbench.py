#!/usr/bin/env python3
"""工作台全链路消融实验 harness (v0.8.12)。

设计 (第一性原理):
- 目标量 = AI 各环节对「自动化转化 / 知识准确 / 行动可执行」的真实贡献。
- 手段 = 留一消融 (leave-one-out): 全开基准 + 逐个关闭 extraction / knowledge /
  advice / action, 其余不变, 对比四项核心指标。
- 隔离 = 每个配置独立复制主库到临时目录 (``HOTSPOT_DB_PATH``), wiki 根指向临时
  目录, **绝不污染生产库/生产 wiki**。
- 真实性 = 全部 LLM 判断走 pi 真实通道 (``llm_pi_service``), 不使用桩。

用法:
  python scripts/ablation_workbench.py --limit 30                 # 全矩阵
  python scripts/ablation_workbench.py --limit 6 --configs full,no_advice
  python scripts/ablation_workbench.py --configs full --limit 3 --tag smoke_b1
  # 内部: 子进程 worker 模式由本脚本自动调用, 无需手工触发
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CONFIG_SPECS: dict[str, dict[str, bool]] = {
    "full": {"enable_extraction": True, "enable_knowledge": True, "enable_advice": True, "enable_action": True},
    "no_extraction": {"enable_extraction": False, "enable_knowledge": True, "enable_advice": True, "enable_action": True},
    "no_knowledge": {"enable_extraction": True, "enable_knowledge": False, "enable_advice": True, "enable_action": True},
    "no_advice": {"enable_extraction": True, "enable_knowledge": True, "enable_advice": False, "enable_action": False},
    "no_action": {"enable_extraction": True, "enable_knowledge": True, "enable_advice": True, "enable_action": False},
}

_DOMAIN_HINTS = (
    ("vulnerability", ("漏洞", "CVE-", "CVE ", "0day", "零日", "RCE", "补丁", "SQL注入", "提权", "反序列化")),
    ("threat_intel", ("攻击", "勒索", "APT", "木马", "钓鱼", "威胁", "IOC", "黑客", "恶意", "数据泄露", "入侵", "后门")),
    ("compliance_regulatory", ("合规", "等保", "法规", "监管", "标准", "数据安全法", "个人信息保护", "GDPR")),
)

# 语料来源白名单: 安全垂类信源 (生产 intel_domain 列被错标污染 —— 消费科技新闻
# 被打成 threat_intel/vulnerability, 不可用; 改按信源锁定真实安全情报)。
_SECURITY_SOURCES = (
    "网络安全", "信息安全", "FreeBuf", "漏洞治理", "AI安全",
    "IACR ePrint", "攻击面管理", "安全运营", "BleepingComputer",
)


def _infer_domain(row: dict) -> str:
    """按标题+摘要关键词判定域, **不信任**库内 intel_domain 列 (已实测错标)。"""
    text = f"{row.get('title') or ''} {row.get('summary') or ''}"
    for dom, kws in _DOMAIN_HINTS:
        if any(k in text for k in kws):
            return dom
    return "security_tech"


def _select_corpus(limit: int) -> list[dict]:
    sys.path.insert(0, str(ROOT))
    from backend.repository.db import get_connection

    conn = get_connection()
    marks = ",".join("?" * len(_SECURITY_SOURCES))
    rows = conn.execute(
        f"""
        SELECT id, title, summary, source, url, category, intel_domain
        FROM hotspots
        WHERE is_hidden = 0 AND length(coalesce(summary,'')) >= 80
          AND source IN ({marks})
        ORDER BY coalesce(published_at, fetched_at, ingested_at) DESC
        LIMIT ?
        """,
        (*_SECURITY_SOURCES, limit * 10),
    ).fetchall()
    out: list[dict] = []
    for r in rows:
        d = dict(r)
        out.append({
            "id": d["id"], "title": d.get("title") or "",
            "summary": d.get("summary") or "", "source": d.get("source") or "",
            "url": d.get("url") or "", "intel_domain": _infer_domain(d),
        })
        if len(out) >= limit:
            break
    return out


_GRADER_TMPL = """你是安全情报质量评审员。依据资讯原文对下列产出打两项 0~1 分, 只输出 JSON。
资讯标题: {title}
资讯摘要: {summary}
结构化情报: {payload}
知识草稿: {knowledge}
行动建议: {advice}
评分标准:
- accuracy: 情报/知识是否忠实于资讯、无臆造、字段具体可核 (0=严重臆造,1=完全忠实具体)
- match: 行动建议相对该资讯的安全处置需求是否相关且可执行 (无建议则 0)
只输出 {{"accuracy":0.x,"match":0.y}}"""


def _grade(item: dict, caller) -> dict:
    from backend.services import llm_pi_service

    prompt = _GRADER_TMPL.format(
        title=item.get("title", "")[:120],
        summary=(item.get("summary") or "")[:800],
        payload=json.dumps(item.get("payload") or {}, ensure_ascii=False)[:600],
        knowledge=(item.get("knowledge_text") or "")[:600],
        advice=(item.get("advice_text") or "")[:600],
    )
    try:
        out = llm_pi_service.call_json(prompt)
    except Exception:  # noqa: BLE001
        out = None
    if not isinstance(out, dict):
        return {"accuracy": None, "match": None}
    def _f(k):
        try:
            return max(0.0, min(1.0, float(out.get(k))))
        except (TypeError, ValueError):
            return None
    return {"accuracy": _f("accuracy"), "match": _f("match")}


_EXTRA_PROFILES = (
    {
        # OrgProfile.id 受 ^[A-Z2-7]{26}$ (base32) 约束, 必须合法 26 位
        "id": "ABL2DEVORG222222222222222A", "name": "某互联网科技企业", "industry": "互联网",
        "tech_stack": ["Linux", "Kubernetes", "Docker", "MySQL", "Nginx", "AI Agent", "大模型"],
        "compliance_obligations": ["等保2.0", "数据安全法", "个人信息保护法"],
        "environment": "公有云 + 自建 K8s 集群", "status": "active",
    },
    {
        "id": "ABL2MFGORG222222222222222A", "name": "某智能制造企业", "industry": "制造业",
        "tech_stack": ["Windows 10", "PLC", "SCADA", "工业控制网络", "日志文件系统"],
        "compliance_obligations": ["等保2.0", "ISO 27001"],
        "environment": "工业内网 + 混合云", "status": "active",
    },
)


def _seed_profiles() -> None:
    """隔离库内补充 2 个组织画像, 使建议/行动链有足够覆盖面 (不动生产库)。"""
    from backend.repository.org_profile_repo import OrgProfileRepository

    repo = OrgProfileRepository()
    for p in _EXTRA_PROFILES:
        if repo.get(p["id"]) is None:
            repo.insert(dict(p))


def _worker(args) -> int:
    db_path, corpus_path, out_path = args.worker
    tmp_dir = Path(db_path).parent
    tmp_wiki = tmp_dir / "wiki"
    tmp_wiki.mkdir(parents=True, exist_ok=True)
    # 三库同时重定向: hot/warm/cold 各自独立文件, 只改 HOTSPOT_DB_PATH 会漏写生产库
    os.environ["HOTSPOT_DB_PATH"] = db_path
    os.environ["HOTSPOT_WARM_DB_PATH"] = str(tmp_dir / "warm.db")
    os.environ["HOTSPOT_COLD_DB_PATH"] = str(tmp_dir / "cold.db")
    os.environ["HOTSPOT_WIKI_ROOT"] = str(tmp_wiki)
    os.environ.setdefault("HOTSPOT_DISABLE_SCHEDULER", "1")
    sys.path.insert(0, str(ROOT))

    from backend.repository.db import get_connection as _connect
    from backend.services import llm_pi_service
    from backend.services.workbench_pilot_service import PilotConfig, run_hotspot

    # 隔离断言: 连接必须落在临时副本上, 否则立即中止 (防污染生产库)
    _main = dict(_connect().execute("PRAGMA database_list").fetchall()[0])["file"]
    if Path(_main).resolve() != Path(db_path).resolve():
        print(f"隔离失败: 主连接指向 {_main}, 期望 {db_path}", file=sys.stderr)
        return 3

    # schema 追平仓内迁移: 生产库副本可能落后于代码 (B1 冒烟实测: migration 145
    # 未落 → advice_suppressions 写入 fail-soft 告警)。init_db 只作用于临时副本,
    # 不触生产库 —— 消融必须跑在"当前代码 + 当前 schema"上。
    from backend.repository.db import init_db
    init_db()

    # 清空隔离副本内的情报表: 生产库可能已为部分语料建过情报草案 (后台 job 产物),
    # 使 exists_for_anchor 命中导致 persist 失败。消融要求每条语料从干净情报态起跑。
    # 仅动临时副本, 不触生产库。
    try:
        _connect().execute("DELETE FROM intel_items")
    except Exception as e:  # noqa: BLE001
        print(f"[warn] 清空 intel_items 失败: {e}", file=sys.stderr)

    _seed_profiles()
    corpus = json.loads(Path(corpus_path).read_text(encoding="utf-8"))
    cfg = PilotConfig(**CONFIG_SPECS[args.config])
    results = []
    for i, h in enumerate(corpus, 1):
        t0 = time.time()
        try:
            res = run_hotspot(h, domain=h["intel_domain"], config=cfg).as_dict()
        except Exception as e:  # noqa: BLE001
            res = {"hotspot_id": h["id"], "intel_domain": h["intel_domain"], "stages": {},
                   "payload": None, "knowledge_text": "", "advice_text": "", "case_id": None,
                   "error": str(e)}
        # 引入原文与评分 (评分 1 次真实 LLM 调用)
        item = {**h, **res}
        item["grade"] = _grade(item, None)
        results.append(item)
        print(f"[{args.config}] {i}/{len(corpus)} {h['id']} "
              f"{'OK' if not res.get('error') else 'ERR'} {time.time()-t0:.1f}s", flush=True)

    payload = {
        "config": args.config,
        "config_spec": CONFIG_SPECS[args.config],
        "items": results,
        "llm_calls": llm_pi_service.call_count(),
    }
    Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{args.config}] done → {out_path}", flush=True)
    return 0


def _item_decision(it: dict) -> str:
    """条目级判定 (PRD §10.1 K1 口径, 替代 full_chain_success 的可比判据)。

    - ``case``       : 产出 Case (链路走到底)
    - ``suppressed`` : advice 阶段真实执行但 AI 明确判「无画像相关、主动不推送」
                       (stage detail ``profiles=0``, 即报告 §2 的合理阻断, 非故障;
                       B1 起同一判定会在 advice_suppressions 落库 = FR-P0-03)
    - ``config_or_error`` : 无 active 画像 / 相关性判定异常 (B1 起 detail 带
                       ``no_active_profile`` / ``judge_error`` 标记) —— 既非产出
                       也非「AI 明确判定」, 不计入 K1 分子 (F5-B1 问题2)
    - ``open``       : 有建议但未立项 (留一配置关闭 action 时的正常中间态)
    - ``fail``       : 参与阶段失败 (ai_fail / error / 抽取无产出 / 判相关却零草稿)
    """
    st = it.get("stages") or {}
    if it.get("case_id"):
        return "case"
    adv = st.get("advice") or {}
    detail = str(adv.get("detail", ""))
    if not adv.get("skipped"):
        if "no_active_profile" in detail or "judge_error" in detail:
            return "config_or_error"
        if "profiles=0" in detail:
            return "suppressed"
    if it.get("advice_text"):
        return "open"
    return "fail"


def _aggregate(per_cfg: dict[str, dict]) -> dict:
    agg: dict[str, dict] = {}
    for name, data in per_cfg.items():
        items = data["items"]
        n = len(items) or 1
        stages = [s for s in ("extraction", "knowledge", "advice", "action")]
        attempted = ok = skipped = 0
        full_ok = 0
        for it in items:
            st = it.get("stages") or {}
            all_on_ok = True
            for s in stages:
                if s not in st:
                    continue
                if st[s].get("skipped"):
                    skipped += 1
                    all_on_ok = False
                    continue
                attempted += 1
                if st[s].get("ok"):
                    ok += 1
                else:
                    all_on_ok = False
            if all_on_ok and st:
                full_ok += 1
        decisions = {"case": 0, "suppressed": 0, "open": 0, "fail": 0, "config_or_error": 0}
        for it in items:
            decisions[_item_decision(it)] += 1
        # K2 分母 = 参与判定条目 (advice 阶段真实执行, 非 skipped) — PRD §10.1 (F5-B1 问题3)
        judged_n = sum(1 for it in items
                       if (it.get("stages") or {}).get("advice")
                       and not (it["stages"]["advice"] or {}).get("skipped"))
        acc = [it["grade"]["accuracy"] for it in items if it.get("grade") and it["grade"].get("accuracy") is not None]
        # K3 双口径 (PRD §10.1): 整体含无建议条目的 0 分, 有建议为条件均值
        mat_all = [it["grade"]["match"] for it in items
                   if it.get("grade") and it["grade"].get("match") is not None]
        mat_advice = [it["grade"]["match"] for it in items
                      if it.get("advice_text") and it.get("grade")
                      and it["grade"].get("match") is not None]
        advice_cov = sum(1 for it in items if it.get("advice_text"))
        action_cov = sum(1 for it in items if it.get("case_id"))
        agg[name] = {
            "n_items": len(items),
            # ── K1 决策完成率 = (产出 Case ∪ AI 明确判定无相关) ÷ 参与条目 ──
            "decision_completion_rate": round(
                (decisions["case"] + decisions["suppressed"]) / n, 4),
            "decisions": decisions,
            "automation_rate": round(ok / attempted, 4) if attempted else None,
            "stage_success": f"{ok}/{attempted}",
            "skipped_stages": skipped,
            # deprecated: 留一配置下恒为 0, 不可跨配置比较 (PRD §10.1 / 报告 §3.1)
            "full_chain_success_rate": round(full_ok / n, 4),
            "full_chain_success_rate_deprecated": True,
            "knowledge_accuracy": round(sum(acc) / len(acc), 4) if acc else None,
            "advice_match_overall": round(sum(mat_all) / len(mat_all), 4) if mat_all else None,
            "advice_match_with_advice": round(sum(mat_advice) / len(mat_advice), 4) if mat_advice else None,
            "advice_match_with_advice_n": len(mat_advice),
            # 旧键 = 整体口径 (兼容既有消费者, 新读用 advice_match_overall / _with_advice)
            "advice_match": round(sum(mat_all) / len(mat_all), 4) if mat_all else None,
            # K2 建议覆盖率 / action_cov
            "advice_coverage": round(advice_cov / judged_n, 4) if judged_n else None,
            "advice_coverage_denominator": "judged" if judged_n else "none_judged",
            "action_coverage": round(action_cov / n, 4),
            "human_interventions": 0,
            "manual_baseline_interventions": 3 * len(items),
            "llm_calls": data.get("llm_calls", {}),
        }
    return agg


def _accuracy_by_knowledge(configs: list[str], agg: dict) -> dict:
    """AC-15: accuracy 按「knowledge 有无」分组披露 (不得把 full 与留一配置混读)。"""
    groups: dict[str, list[float]] = {"knowledge_on": [], "knowledge_off": []}
    for c in configs:
        val = agg.get(c, {}).get("knowledge_accuracy")
        if val is None:
            continue
        key = "knowledge_on" if CONFIG_SPECS[c]["enable_knowledge"] else "knowledge_off"
        groups[key].append(val)
    return {
        k: {
            "configs": [c for c in configs
                        if CONFIG_SPECS[c]["enable_knowledge"] == (k == "knowledge_on")],
            "mean": round(sum(v) / len(v), 4) if v else None,
        }
        for k, v in groups.items()
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--configs", type=str, default=",".join(CONFIG_SPECS))
    ap.add_argument("--out", type=str, default="docs/v0.8.12/ablation_results")
    ap.add_argument("--tag", type=str, default="",
                    help="输出文件名后缀 (冒烟用 --tag smoke_b1, 避免覆盖 n=30 基线)")
    ap.add_argument("--worker", nargs=3, metavar=("DB", "CORPUS", "OUT"))
    ap.add_argument("--config", type=str, default="full")
    args = ap.parse_args()

    if args.worker:
        return _worker(args)

    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    for c in configs:
        if c not in CONFIG_SPECS:
            print(f"未知配置 {c}; 可选 {list(CONFIG_SPECS)}", file=sys.stderr)
            return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="ablation_"))

    base_db = Path(os.environ.get("HOTSPOT_DB_PATH") or (ROOT / "backend" / "hotspot.db"))
    if not base_db.exists():
        print(f"找不到主库 {base_db}", file=sys.stderr)
        return 2

    corpus = _select_corpus(args.limit)
    corpus_path = tmp / "corpus.json"
    corpus_path.write_text(json.dumps(corpus, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"语料 {len(corpus)} 条 → {corpus_path}")

    per_cfg: dict[str, dict] = {}
    for cfg in configs:
        db_copy = tmp / f"{cfg}.db"
        shutil.copy2(base_db, db_copy)
        out_path = tmp / f"{cfg}.json"
        cmd = [sys.executable, str(Path(__file__).resolve()),
               "--config", cfg, "--worker", str(db_copy), str(corpus_path), str(out_path)]
        print(f"▶ 运行配置 {cfg} …", flush=True)
        rc = subprocess.run(cmd, cwd=str(ROOT)).returncode
        if rc != 0 or not out_path.exists():
            print(f"配置 {cfg} 失败 rc={rc}", file=sys.stderr)
            return rc or 1
        per_cfg[cfg] = json.loads(out_path.read_text(encoding="utf-8"))

    agg = _aggregate(per_cfg)
    suffix = f"_{args.tag}" if args.tag else ""
    (out_dir / f"ablation_summary{suffix}.json").write_text(
        json.dumps({
            "corpus_size": len(corpus), "configs": configs, "metrics": agg,
            "accuracy_by_knowledge": _accuracy_by_knowledge(configs, agg),
            "metric_notes": {
                "decision_completion_rate": "K1 = (产出 Case ∪ AI 明确判定无相关) ÷ 参与条目 (主表指标)",
                "full_chain_success_rate": "deprecated: 留一配置下恒为 0, 不可跨配置比较",
                "advice_match_overall": "K3 整体口径 (无建议条目计 0)",
                "advice_match_with_advice": "K3 有建议口径 (条件均值, 与整体不可混用)",
                "advice_coverage": "K2 = 有建议 ÷ 参与判定条目 (advice 未 skipped; B1 起改口径)",
                "k1_caveat": "B1 前旧数据 (n=30 基线) detail 无成因标记, suppressed 可能混入"
                             "无画像/判定异常 → 其 K1 为启发式上界; B1 后新跑精确分类",
            },
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    for cfg, data in per_cfg.items():
        (out_dir / f"ablation_{cfg}{suffix}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== 汇总 ===")
    print(json.dumps(agg, ensure_ascii=False, indent=2))
    print(f"结果写入 {out_dir}/ (summary: ablation_summary{suffix}.json)")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())