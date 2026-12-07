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

import asyncio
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

# A-5 (FULLSITE_AUDIT 2026-12-05, P0-3): 纯英文缩写必须整词命中。
# Python re 中 CJK 也属 \w, 故 \b 在 "APT组织" 这类中英紧贴场景会失效,
# 统一改用 ASCII 字母 lookaround: (?<![A-Za-z])…(?![A-Za-z])。
# 旧写法 re.I + 无边界让 "TTP" 命中 URL 里的 "http" (假威胁情报主因),
# "RCE" 命中 "resource", "SOC" 命中 "social" 等子串。

# ① 源名族规则 (精确表未命中时按源名判定)
SOURCE_FAMILY_RULES: list[tuple[re.Pattern[str], IntelDomain]] = [
    (re.compile(r"漏洞|CVE|CNVD|补丁"), VU),
    (re.compile(r"威胁情报|Threat\s*Intel", re.I), TI),
    (re.compile(r"等级保护|信安标委|监管"), CR),
    # Hack 改整词匹配 (HackRead / TheHackerNews 已由精确表覆盖)
    (re.compile(r"安全|Security|(?<![A-Za-z])Hack(?![A-Za-z])|攻防|渗透|SecWiki", re.I), ST),
]

# ② 标题/摘要词表 (顺序即优先级: 漏洞 → 合规 → 威胁 → 技术)
# R0.5 (DEV-0519, A-5 金标 74%→≥85% 热修):
# - 补英文词形 (语料大量 arXiv/HN 英文标题此前零命中直落 other);
# - CR 补政策动作词 (出口管制/警示函/证监/法例/部门发文) + 合规(?!提示) 防产品功能误伤;
# - TI 补事件词 (网络攻击/攻击波及/间谍软件/hacked/breach), 泄露 收紧为数据泄露/隐私泄露
#   (裸「泄露」把「泄露算法细节/泄露内部玩法」类行业资讯误拉进威胁域);
# - ST 补攻防研究/身份凭据类英文词形。
TITLE_RULES: list[tuple[re.Pattern[str], IntelDomain]] = [
    (re.compile(r"(?<![A-Za-z])(?:CVE-\d{4}-\d+|CNVD-\d+|CNNVD|RCE|PoC)(?![A-Za-z])|"
                r"0-?day|零日|漏洞|补丁|远程代码执行|提权|越权|反序列化|利用链|高危漏洞|安全缺陷|"
                r"critical\s+bugs?|zero-?click|"
                r"(?<![A-Za-z])(?:vulnerabilit(?:y|ies)|exploits?|exploitation)(?![A-Za-z])", re.I), VU),
    (re.compile(r"等保|等级保护|数据安全法|个人信息保护法|网络安全法|国家安全法|关基|"
                r"关键信息基础设施|标准发布|拟制定|制定标准|合规(?!提示)|监管|处罚|罚款|警示函|"
                r"证监|证券交易委员会|备案|出口管制|法律法规|法例|立法|监管调查|欧盟.{0,4}调查|"
                r"\d+\s*部门|GB/T\s*\d+|信安标委|"
                r"(?<![A-Za-z])(?:regulations?|regulators?|regulatory|directives?|AI\s*act|gdpr)(?![A-Za-z])", re.I), CR),
    # A-5: 缩写整词 + 去 re.I (威胁情报域误标主因, 见文件头注释)
    (re.compile(r"(?<![A-Za-z])(?:APT|IOC|TTP)(?![A-Za-z])|攻击活动|威胁组织|黑客组织|攻击者|钓鱼|鱼叉|僵尸网络|"
                r"勒索软件|勒索病毒|威胁情报|失陷|入侵|数据泄露|隐私.{0,4}泄露|数据窃取|供应链攻击|"
                r"网络攻击|黑客攻击|攻击波及|间谍软件|"
                r"(?<![A-Za-z])(?:hacked|breaches?|exfil\w*|data\s+leak\w*)(?![A-Za-z])"), TI),
    (re.compile(r"零信任|沙箱|加密算法|密码学|安全架构|安全运营|水印|安全研究|国家安全|"
                r"(?<![A-Za-z])(?:SOC|SIEM|EDR|XDR|WAF)(?![A-Za-z])|防火墙|供应链安全|代码审计|"
                r"大模型安全|AI\s*安全|提示注入|prompt\s*injection|"
                r"(?<![A-Za-z])(?:intrusion\s+detection|poisoning|penetration\s+test\w*|jailbreak\w*|"
                r"reverse\s+engineering|credentials?|identity|secur(?:e|ity)|malware|"
                r"AI\s*safety|red\s+team)(?![A-Za-z])", re.I), ST),
]

# R0.5 (DEV-0519): 词表优先源 — 这些源的内容信号强于「源默认域」, 先走 ② 词表,
# 未命中再回退 ① 源默认兜底。依据 A-5 金标误判结构:
# - FreeBuf 系默认 ST 压掉站内漏洞披露 (VU) / 攻击事件 (TI) 条目;
# - TheHackerNews / HackRead 默认 ST 压掉显式 CVE/APT 标题;
# - 「漏洞治理」族规则 (→VU) 压掉该源论文/研究类 (ST) 条目。
KEYWORD_FIRST_SOURCES: frozenset[str] = frozenset({
    "FreeBuf", "FreeBuf AI安全", "TheHackerNews", "HackRead", "漏洞治理",
})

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

    ``KEYWORD_FIRST_SOURCES`` 内的源先走 ② 词表、未命中再回退 ① 源默认;
    其余源保持 ① → ② 顺序。Returns ``(domain_value, tier)``;
    两级均未命中返回 ``("other", "none")``。
    """
    if source in KEYWORD_FIRST_SOURCES:
        by_text = _classify_text(title, summary)
        if by_text is not None:
            return by_text.value, "keyword"
        by_source = _classify_source(source)
        if by_source is not None:
            return by_source.value, "source"
        return IntelDomain.OTHER.value, "none"
    by_source = _classify_source(source)
    if by_source is not None:
        return by_source.value, "source"
    by_text = _classify_text(title, summary)
    if by_text is not None:
        return by_text.value, "keyword"
    return IntelDomain.OTHER.value, "none"


def has_domain_keyword(
    domain: IntelDomain | str, title: str | None, summary: str | None,
) -> bool:
    """R0.5: 标题/摘要是否命中该域词表 (验收度量口径)。

    与 ``_classify_text`` 同源词表, 保证「无威胁词占比」度量与分类判定
    口径一致, 不另立标准。
    """
    value = domain.value if isinstance(domain, IntelDomain) else str(domain)
    text = f"{title or ''}\n{summary or ''}"
    if not text.strip():
        return False
    return any(d.value == value and p.search(text) for p, d in TITLE_RULES)


def retag_row(row: dict) -> str | None:
    """单行 re-tag 纯判定: 应改标时返回新域, 否则 ``None``。

    用现行确定性两级规则重判; 双级未命中视为「无证据支撑原标签」→ 降回
    ``other``, 之后由 ③ LLM 兜底 job 再消化 (不丢数据, 只去伪标)。
    """
    current = row.get("intel_domain") or IntelDomain.OTHER.value
    domain, _tier = classify_intel_domain(
        row.get("source"), row.get("title"), row.get("summary"),
    )
    return domain if domain != current else None


async def retag_existing_domains(
    limit: int = 20000,
    *,
    domains: tuple[str, ...] | None = None,
    dry_run: bool = True,
) -> dict:
    """R0.5 (DEV-0519): 存量错标 re-tag (确定性规则, 不含 LLM)。

    ``list_pending_intel_domain`` 只取 ``other`` 行, 无法翻正旧规则错标
    (如 TTP⊂http 假阳性造成的 ~835 条 threat_intel); 本函数全量重判已定域
    行并回写差异。默认 ``dry_run`` 只模拟转移矩阵, 不落库。
    """
    from backend.repository.hotspot_repo import HotspotRepository

    repo = HotspotRepository()
    rows = await asyncio.to_thread(repo.list_intel_domain_rows, domains, limit)
    stats: dict = {
        "examined": len(rows), "changed": 0, "unchanged": 0, "transitions": {},
    }
    for row in rows:
        new_domain = retag_row(row)
        if new_domain is None:
            stats["unchanged"] += 1
            continue
        stats["changed"] += 1
        key = f"{row.get('intel_domain')}->{new_domain}"
        stats["transitions"][key] = stats["transitions"].get(key, 0) + 1
        if not dry_run:
            await asyncio.to_thread(repo.update_intel_domain, row["id"], new_domain)
    return stats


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
    # D-3: async 内同步 sqlite → to_thread
    rows = await asyncio.to_thread(repo.list_pending_intel_domain, limit)
    for row in rows:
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
            await asyncio.to_thread(repo.update_intel_domain, row["id"], domain)
    return stats