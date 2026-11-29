"""v0.8.10 P1 四域定标 — 三级归域规则。

归域轴 ``intel_domain`` 与 ``Category`` / 兴趣实践域正交, 只新增列, 不改写
既有分类。三级规则 (命中即停):

① 源属性: ``SOURCE_DOMAIN_DEFAULTS`` 精确表 + ``SOURCE_FAMILY_RULES`` 源名族
   (信源注册时的默认域, 采集时即时生效, 无 LLM 依赖)
② 词表: ``TITLE_RULES`` 标题/摘要正则 (确定性, 采集时即时生效)
③ LLM 兜底: ``classify_with_llm`` 走 ai_hub 单出口 (``llm_service.generate``),
   仅由回填 job / 脚本批量调用, **不在采集 loop 内同步阻塞**; fail-open 返回
   ``None`` 表示不定域, 行保持 ``other``。

tier 取值: ``source`` / ``keyword`` / ``llm`` / ``none``。
"""
from __future__ import annotations

import json
import re

from backend.domain.enums import IntelDomain

CR = IntelDomain.COMPLIANCE_REGULATORY
ST = IntelDomain.SECURITY_TECH
VU = IntelDomain.VULNERABILITY
TI = IntelDomain.THREAT_INTEL

# ① 源属性精确表 (高信号源; 未列出的走族规则)
SOURCE_DOMAIN_DEFAULTS: dict[str, IntelDomain] = {
    "CNNVD 国家漏洞库": VU,
    "等级保护网": CR,
    "TC260 信安标委": CR,
    "国家金融监督管理总局": CR,
    "奇安信威胁情报": TI,
    "微步在线": TI,
    "360威胁情报中心": TI,
    "KrebsOnSecurity": TI,
    "安全客": ST,
    "嘶吼": ST,
    "看雪学院": ST,
    "FreeBuf": ST,
    "FreeBuf AI安全": ST,
    "腾讯安全": ST,
    "绿盟科技": ST,
    "启明星辰": ST,
    "深信服科技": ST,
    "青藤云安全": ST,
    "知道创宇": ST,
    "长亭科技": ST,
    # arXiv 安全领域桶名 (source["name"] = 领域键, 见 arxiv_paper_collector.py)
    "态势感知": ST,
    "攻击面管理": ST,
    "资产治理": ST,
    "应急响应": ST,
    # 密码学论文库 (非通用聚合器)
    "IACR ePrint": ST,
    "火绒安全": ST,
    "阿里云安全": ST,
    "奇安信集团": ST,
    "SecurityWeek AI Security": ST,
    "BleepingComputer AI": ST,
    "TheHackerNews": ST,
    "HackRead": ST,
    "SecWiki": ST,
    "Schneier on Security": ST,
    "HN AI Security": ST,
}

# ① 源名族规则 (精确表未命中时按源名判定)
SOURCE_FAMILY_RULES: list[tuple[re.Pattern[str], IntelDomain]] = [
    (re.compile(r"漏洞|CVE|CNVD|补丁"), VU),
    (re.compile(r"威胁情报|Threat\s*Intel", re.I), TI),
    (re.compile(r"等级保护|信安标委|监管"), CR),
    (re.compile(r"安全|Security|Hack|攻防|渗透|SecWiki", re.I), ST),
]

# ② 标题/摘要词表 (顺序即优先级: 漏洞 → 合规 → 威胁 → 技术)
TITLE_RULES: list[tuple[re.Pattern[str], IntelDomain]] = [
    (re.compile(r"CVE-\d{4}-\d+|CNVD-\d+|CNNVD|0-?day|零日|漏洞|补丁|RCE|"
                r"远程代码执行|提权|越权|反序列化", re.I), VU),
    (re.compile(r"等保|等级保护|数据安全法|个人信息保护法|网络安全法|关基|"
                r"关键信息基础设施|标准发布|合规|监管|处罚|罚款|备案|"
                r"GB/T\s*\d+|信安标委"), CR),
    (re.compile(r"APT|攻击活动|威胁组织|黑客组织|攻击者|钓鱼|鱼叉|僵尸网络|"
                r"勒索软件|勒索病毒|IOC|TTP|威胁情报|失陷|入侵|数据泄露|"
                r"数据窃取|供应链攻击", re.I), TI),
    (re.compile(r"零信任|沙箱|加密算法|密码学|安全架构|安全运营|"
                r"SOC|SIEM|EDR|XDR|防火墙|WAF|供应链安全|代码审计|"
                r"大模型安全|AI\s*安全|提示注入|prompt\s*injection", re.I), ST),
]

_LLM_LABELS = {m.value: m for m in IntelDomain}

_LLM_PROMPT = """你是安全资讯归域器。把下面这条资讯归入且仅归入一个域：
- compliance_regulatory 合规监管（法规/标准/等保/监管处罚）
- security_tech 安全技术（产品/架构/攻防方法/AI 安全）
- vulnerability 安全漏洞（CVE/漏洞披露/补丁/利用）
- threat_intel 威胁情报（APT/攻击活动/威胁组织/泄露事件）
- other 以上都不属于
只输出 JSON，不要其他文字：{{"domain": "<上述枚举值>"}}

标题：{title}
摘要：{summary}"""


def _classify_source(source: str | None) -> IntelDomain | None:
    if not source:
        return None
    exact = SOURCE_DOMAIN_DEFAULTS.get(source)
    if exact is not None:
        return exact
    for pattern, domain in SOURCE_FAMILY_RULES:
        if pattern.search(source):
            return domain
    return None


def _classify_text(title: str | None, summary: str | None) -> IntelDomain | None:
    text = f"{title or ''}\n{summary or ''}"
    if not text.strip():
        return None
    for pattern, domain in TITLE_RULES:
        if pattern.search(text):
            return domain
    return None


def classify_intel_domain(
    source: str | None, title: str | None, summary: str | None = None,
) -> tuple[str, str]:
    """三级规则中的前两级 (确定性, 采集路径使用)。

    Returns ``(domain_value, tier)``; 两级均未命中返回 ``("other", "none")``。
    """
    by_source = _classify_source(source)
    if by_source is not None:
        return by_source.value, "source"
    by_text = _classify_text(title, summary)
    if by_text is not None:
        return by_text.value, "keyword"
    return IntelDomain.OTHER.value, "none"


def parse_llm_label(raw: str) -> str | None:
    """解析 LLM 输出为 IntelDomain 值; 非法/越界返回 ``None`` (fail-open)。"""
    try:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            return None
        label = str(json.loads(raw[start:end + 1]).get("domain", "")).strip().lower()
        return label if label in _LLM_LABELS else None
    except Exception:
        return None


async def classify_with_llm(title: str, summary: str | None = None) -> str | None:
    """③ LLM 兜底 (ai_hub 单出口, fail-open → ``None``)。

    仅批量回填路径调用; provider 全挂 / 解析失败 / 空返回均返回 ``None``,
    行保持 ``other``, 绝不因 LLM 故障丢弃或改写资讯。
    """
    from backend.services.ai_hub.gateway import llm_service

    prompt = _LLM_PROMPT.format(
        title=(title or "")[:200], summary=(summary or "")[:300],
    )
    try:
        raw = await llm_service.generate(
            prompt, task="intel_domain", max_tokens=64, temperature=0,
        )
    except Exception:
        return None
    return parse_llm_label(raw or "")


async def backfill_other_domains(
    limit: int = 50, *, allow_llm: bool = True, dry_run: bool = False,
) -> dict[str, int]:
    """对仍为 ``other`` 的存量行做三级回填 (脚本与调度 job 共用)。

    每行先走 ①② (确定性, 无 LLM 成本), 未命中且 ``allow_llm`` 才走 ③。
    ``dry_run`` 只统计不落库。返回 ``{examined, source, keyword, llm, unresolved}``。
    """
    from backend.repository.hotspot_repo import HotspotRepository

    repo = HotspotRepository()

    stats = {"examined": 0, "source": 0, "keyword": 0, "llm": 0, "unresolved": 0}
    for row in repo.list_pending_intel_domain(limit):
        stats["examined"] += 1
        domain, tier = classify_intel_domain(
            row.get("source"), row.get("title"), row.get("summary"),
        )
        if tier == "none" and allow_llm:
            domain = await classify_with_llm(
                row.get("title") or "", row.get("summary"),
            ) or IntelDomain.OTHER.value
            tier = "llm" if domain != IntelDomain.OTHER.value else "none"
        if tier == "none":
            stats["unresolved"] += 1
            continue
        stats[tier] += 1
        if not dry_run:
            repo.update_intel_domain(row["id"], domain)
    return stats