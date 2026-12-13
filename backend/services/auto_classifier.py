"""Auto classifier — rule-based domain/topic/type/difficulty assignment for knowledge items.

Design
------
- Tag-based: uses a curated tag→domain mapping table
- Title-based: keyword matching for items without domain-relevant tags
- URL-based: source URL domain as secondary signal
- All rules are deterministic, no LLM dependency
"""

from __future__ import annotations

import logging
import re
from urllib.parse import urlparse

log = logging.getLogger("hotspot.auto_classifier")

# ═══════════════════════════════════════════════════════════════
# Domain classification rules
# ═══════════════════════════════════════════════════════════════

# Tag → domain mapping (primary classifier)
# A tag appearing in multiple domains is weighted toward the first match.
TAG_DOMAIN_MAP: dict[str, str] = {
    # AI / LLM
    "AI编程": "ai",
    "大模型进展": "ai",
    "Claude": "ai",
    "DeepSeek": "ai",
    "OpenAI": "ai",
    "模型": "ai",
    "Agent": "ai",
    "大模型安全": "ai",
    "AI安全": "ai",
    "AI应用": "ai",
    "设计生成": "ai",
    "AI驱动": "ai",
    "机器学习": "ai",
    "深度学习": "ai",
    "LLM": "ai",
    "GPT": "ai",
    "自然语言": "ai",
    "多模态": "ai",
    "AI": "ai",
    "AI产品": "ai",
    "AI工具": "ai",
    "Coding": "ai",
    "prompt": "ai",
    # Security
    "安全技术": "security",
    "安全管理": "security",
    "安全运营": "security",
    "安全事件": "security",
    "合规": "security",
    "攻防演练": "security",
    "漏洞管理": "security",
    "数据安全": "security",
    "安全架构": "security",
    "红队攻防": "security",
    "CISO": "security",
    "国标": "security",
    "标准规范": "security",
    "安全": "security",
    "网络安全": "security",
    "渗透测试": "security",
    "威胁情报": "security",
    "零信任": "security",
    "安全基础": "security",
    "隐私": "security",
    "加密": "security",
    "防火墙": "security",
    "等保": "security",
    "安全审计": "security",
    # Finance / Investment
    "金融科技": "finance",
    "银行业": "finance",
    "证券业": "finance",
    "金融监管": "finance",
    "宏观分析": "finance",
    "招投标": "finance",
    "商务": "finance",
    "投资": "finance",
    "财经": "finance",
    "央行": "finance",
    "保险": "finance",
    "支付": "finance",
    # Startup / Indie Dev
    "效率工具": "startup",
    "项目管理": "startup",
    "团队管理": "startup",
    "认知": "startup",
    "学习方法": "startup",
    "Skill技能": "startup",
    "知识管理": "startup",
    "写作": "startup",
    "阅读": "startup",
    "创业": "startup",
    "独立开发": "startup",
    "产品": "startup",
    "运营": "startup",
    "增长": "startup",
    "营销": "startup",
    # Dev / Engineering
    "编程": "dev",
    "技术": "dev",
    "技术原理": "dev",
    "教程实操": "dev",
    "开发者工具": "dev",
    "架构": "dev",
    "开源": "dev",
    "前端": "dev",
    "后端": "dev",
    "数据库": "dev",
    "DevOps": "dev",
    "Git": "dev",
    "测试": "dev",
    "部署": "dev",
}

# Title keyword → domain (secondary, for items without tags)
TITLE_DOMAIN_RULES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"AI|大模型|LLM|GPT|Claude|DeepSeek|OpenAI|机器学习|深度学习|智能体|Agent|多模态"), "ai"),
    (re.compile(r"安全|漏洞|黑客|渗透|攻防|防火墙|加密|隐私|合规|等保|CISO|威胁"), "security"),
    (re.compile(r"金融|银行|证券|保险|投资|央行|财经|监管|支付"), "finance"),
    (re.compile(r"创业|独立开发|产品|运营|增长|营销|效率工具|项目管理"), "startup"),
    (re.compile(r"编程|开发|代码|开源|部署|架构师|Git|DevOps|前端|后端|数据库|API|程序员"), "dev"),
]

# Source URL domain → domain (tertiary)
URL_DOMAIN_MAP: dict[str, str] = {
    "mp.weixin.qq.com": None,  # too generic, skip
    "www.secrss.com": "security",
    "cn-sec.com": "security",
    "www.anquanke.com": "security",
    "m.freebuf.com": "security",
    "www.freebuf.com": "security",
    "xz.aliyun.com": "security",
    "blog.zgsec.cn": "security",
    "security.tencent.com": "security",
    "security.apple.com": "security",
    "www.qianxin.com": "security",
    "www.4hou.com": "security",
    "aihot.virxact.com": "ai",
    "github.com": "dev",
    "claude.com": "ai",
    "openrouter.ai": "ai",
    "gitbook.cn": "dev",
    "post.m.smzdm.com": "startup",
    "www.gov.cn": "finance",
    "www.cbirc.gov.cn": "finance",
    "www.pbc.gov.cn": "finance",
    "c.m.163.com": "finance",
    "www.woshipm.com": "startup",
    "www.sohu.com": "general",
    "blog.csdn.net": "dev",
    "clickhouse.com": "dev",
    "www.dama.org.cn": "security",
    "www.cbimc.cn": "finance",
}

# ═══════════════════════════════════════════════════════════════
# Practice domain classification (DEV-0176 — Workbench Focus PRD P0.1)
#
# 二级实践域: 面向安全从业者的工作方向, 与上面的粗粒度 domain 正交。
# 覆盖范围: 仅安全相关内容会有实践域; 非安全内容 (finance/dev/startup)
# 返回 None —— 相关性门禁靠"命中加权、未命中降权"消费, 不要求全量覆盖。
# 词表为数据驱动常量, P1 运营化时再考虑外置。
#
# DEV-0181 领域口径对齐 (owner 定义): 网络安全 / 渗透攻防 / 漏洞挖掘 /
# 应急响应 / 应用安全 / 密码安全 / 数据安全 / 合规管理 / AI 安全 等多领域。
# 旧 8 域映射: enterprise_security→network_security (建设/运营并入防御侧),
# cloud_data_security 拆分为 data_security + crypto_security,
# appsec 中渗透类关键词移至 pentest, threat_hunting 保留 (owner"等多领域")。
# ═══════════════════════════════════════════════════════════════

PRACTICE_DOMAINS: tuple[str, ...] = (
    "network_security",     # 网络安全 (含防御运营/安全建设/云基础设施)
    "pentest",              # 渗透攻防
    "vuln_research",        # 漏洞挖掘
    "incident_response",    # 应急响应
    "appsec",               # 应用安全
    "crypto_security",      # 密码安全
    "data_security",        # 数据安全
    "compliance",           # 合规管理
    "ai_security",          # AI 安全
    "threat_hunting",       # 威胁狩猎
)

PRACTICE_DOMAIN_LABELS: dict[str, str] = {
    "network_security": "网络安全",
    "pentest": "渗透攻防",
    "vuln_research": "漏洞挖掘",
    "incident_response": "应急响应",
    "appsec": "应用安全",
    "crypto_security": "密码安全",
    "data_security": "数据安全",
    "compliance": "合规管理",
    "ai_security": "AI 安全",
    "threat_hunting": "威胁狩猎",
}

# Tag → practice domain (primary)。键顺序即优先级: 具体 tag 先于泛化 tag。
TAG_PRACTICE_MAP: dict[str, str] = {
    # AI 安全 (先于泛化 AI/安全 tag 命中)
    "大模型安全": "ai_security",
    "AI安全": "ai_security",
    "AI 安全": "ai_security",
    "模型安全": "ai_security",
    "提示注入": "ai_security",
    "Prompt注入": "ai_security",
    # 密码安全
    "密码学": "crypto_security",
    "密码安全": "crypto_security",
    "国密": "crypto_security",
    "加密": "crypto_security",
    "密钥管理": "crypto_security",
    # 威胁狩猎
    "威胁情报": "threat_hunting",
    "威胁狩猎": "threat_hunting",
    "APT": "threat_hunting",
    "溯源": "threat_hunting",
    # 应急响应
    "应急响应": "incident_response",
    "安全事件": "incident_response",
    "勒索软件": "incident_response",
    # 漏洞挖掘
    "漏洞管理": "network_security",  # 漏洞管理流程属防御运营; 具体漏洞挖掘靠标题关键词
    "漏洞": "vuln_research",
    "CVE": "vuln_research",
    "0day": "vuln_research",
    # 渗透攻防
    "渗透测试": "pentest",
    "红队攻防": "pentest",
    "攻防演练": "pentest",
    "护网": "pentest",
    "CTF": "pentest",
    # 应用安全
    "代码审计": "appsec",
    "SDL": "appsec",
    "DevSecOps": "appsec",
    "Web安全": "appsec",
    "供应链安全": "appsec",
    # 数据安全
    "数据安全": "data_security",
    "隐私": "data_security",
    # 合规管理
    "合规": "compliance",
    "等保": "compliance",
    "国标": "compliance",
    "标准规范": "compliance",
    "安全审计": "compliance",
    # 网络安全 (防御运营/安全建设/云基础设施, 泛化 tag 兜底)
    "安全管理": "network_security",
    "安全运营": "network_security",
    "安全架构": "network_security",
    "安全建设": "network_security",
    "零信任": "network_security",
    "云安全": "network_security",
    "CISO": "network_security",
    "防火墙": "network_security",
}

# Title keyword → practice domain (secondary)。数组顺序即优先级, 具体 pattern 在前。
# 英文分支 (2026-09-27): arXiv 论文源接入后英文标题占 paper 类目 100%
# (实测 31/31 中文规则零命中), 补英文攻击/主题词系, 对齐 DEV-0179
# "真实语料表述缺口" 修补先例。
TITLE_PRACTICE_RULES: list[tuple[re.Pattern, str]] = [
    # AI 安全 (DEV-0179: 无偏人评发现缺口 — 真实语料常用攻击动词而非"AI安全"标签
    # 表述 Agent 攻击, 如 "Agent 再爆新攻击/智能体协作入侵/窃取 API 密钥", 补攻击动词系)
    (re.compile(r"大模型安全|AI安全|AI 安全|模型安全|提示注入|[Pp]rompt\s*[Ii]njection|越狱|数据投毒|对抗样本|AI红队|Agent安全|智能体.{0,8}(入侵|攻击)|Agent.{0,8}(攻击|入侵)|窃取\s*(API\s*)?密钥"
                r"|(?i:adversarial|jailbreak|data poisoning|backdoor attack)"
                r"|(?i:LLM.{0,40}(secur|attack|tamper|safety|jailbreak|poison))"
                r"|(?i:AI (security|safety)|agentic (attack|security|threat))"), "ai_security"),
    # 密码安全 (DEV-0181: 从云与数据安全拆出; 标题层用具体词避免裸"加密"遮蔽漏洞类)
    (re.compile(r"密码学|密码安全|国密|SM[2349]|商用密码|密钥管理|加密算法|密码破解|哈希碰撞|量子密钥"
                r"|(?i:cryptograph|post.quantum|side.channel)"), "crypto_security"),
    # 漏洞挖掘
    (re.compile(r"CVE-\d{4}|0day|0-day|漏洞|POC|EXP|提权|反序列化|栈溢出|堆溢出|命令注入|SQL注入|复现"
                r"|(?i:vulnerabilit|exploit|fuzz(ing|er)?|memory safety|use.after.free|zero.day)"), "vuln_research"),
    # 渗透攻防 (DEV-0181: 从 appsec 独立)
    (re.compile(r"渗透测试|红队|蓝队|攻防演练|护网|CTF|靶场|Cobalt\s*Strike|Metasploit|内网渗透|横向移动|钓鱼攻击"
                r"|(?i:penetration test|pen.?test|red team|capture the flag)"), "pentest"),
    # 威胁狩猎
    (re.compile(r"威胁狩猎|威胁情报|ATT&CK|APT|IOC|溯源|恶意样本|黑客组织|沙箱逃逸|TTP"
                r"|(?i:threat (intelligence|hunting)|malware|botnet|indicators of compromise|honeypot)"), "threat_hunting"),
    # 应急响应
    (re.compile(r"应急响应|事件响应|勒索|入侵事件|安全事件处置|取证|隔离处置"
                r"|(?i:incident response|ransomware|forensic)"), "incident_response"),
    # 应用安全
    (re.compile(r"应用安全|代码审计|SDL|DevSecOps|Web安全|移动安全|APP安全|供应链安全|SSRF|XSS|CSRF"
                r"|(?i:web security|application security|supply chain)"), "appsec"),
    # 数据安全 (DEV-0181: 独立; 密钥管理归密码安全)
    (re.compile(r"数据安全|隐私计算|数据泄露|数据出境|数据分类分级|个人信息保护|数据合规治理"
                r"|(?i:data (privacy|security)|differential privacy|privacy.preserving|information flow|secret leakage|data leakage)"), "data_security"),
    # 网络安全 (防御运营/建设/云基础设施 — 泛化兜底)
    (re.compile(r"网络安全|防火墙|DDoS|入侵检测|IDS|IPS|云安全|容器安全|K8s\s*安全|Kubernetes\s*安全|云原生安全|零信任|SOC|安全运营|安全建设|安全体系|安全架构|安全意识|安全规划|成熟度|安全团队|防护体系|安全治理"
                r"|(?i:network security|intrusion detection|attack surface|anomaly detection|cybersecurity|cyber.?defense)"), "network_security"),
    # 合规管理 (DEV-0179: +立法 — AI 立法监管动态是合规从业者的日常输入)
    (re.compile(r"等保|关基|数安法|个保法|网络安全法|合规|监管|网信办|工信部|征求意见|安全测评|安全标准|立法"
                r"|(?i:GDPR|NIS2|AI Act|regulat)"), "compliance"),
]


def classify_practice_domain(
    tags: list[str],
    title: str = "",
) -> str | None:
    """Classify the security practitioner practice domain (DEV-0176).

    Priority: tags → title keywords. Returns None for non-security content
    or when no rule matches — the relevance gate consumes None as
    "no boost, no filter" (降权不删).
    """
    # 1. Tag-based
    for tag in tags:
        domain = TAG_PRACTICE_MAP.get(tag)
        if domain:
            return domain

    # 2. Title-based
    for pattern, domain in TITLE_PRACTICE_RULES:
        if pattern.search(title):
            return domain

    return None


# ═══════════════════════════════════════════════════════════════
# Type classification rules
# ═══════════════════════════════════════════════════════════════

TYPE_TAG_MAP: dict[str, str] = {
    "教程实操": "tutorial",
    "技术原理": "paper",
    "行业研究": "report",
    "行业资讯": "news",
    "资讯": "news",
    "宏观分析": "analysis",
    "认知": "opinion",
    "学习方法": "tutorial",
    "国标": "standard",
    "标准规范": "standard",
    "工具": "tool",
    "效率工具": "tool",
    "开源": "tool",
    "产品": "tool",
}

TYPE_TITLE_RULES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"教程|指南|入门|实践|实操|怎么|如何|技巧"), "tutorial"),
    (re.compile(r"论文|研究|报告|分析|白皮书|技术原理"), "paper"),
    (re.compile(r"新闻|发布|公告|更新|正式|上线|\d+月\d+日"), "news"),
    (re.compile(r"工具|开源|推荐|神器"), "tool"),
    (re.compile(r"观点|思考|认知|方法论"), "opinion"),
    (re.compile(r"标准|规范|国标|政策|办法|通知|意见|新规|办法|征求意见"), "standard"),
]

# ═══════════════════════════════════════════════════════════════
# Difficulty classification rules
# ═══════════════════════════════════════════════════════════════

DIFFICULTY_TAG_MAP: dict[str, str] = {
    "教程实操": "beginner",
    "技术原理": "advanced",
    "行业研究": "intermediate",
    "宏观分析": "intermediate",
    "认知": "beginner",
    "学习方法": "beginner",
    "效率工具": "beginner",
}

DIFFICULTY_TITLE_RULES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"入门|基础|教程|指南|新手|初学者"), "beginner"),
    (re.compile(r"进阶|深入|原理|源码|内核|优化"), "advanced"),
    (re.compile(r"实践|实战|中级|工程"), "intermediate"),
]


# ═══════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════

def classify_domain(
    tags: list[str],
    title: str = "",
    source_url: str = "",
) -> str | None:
    """Classify domain from tags, title, and source URL.

    Priority: tags → title → source_url.
    Returns None if no rule matches.
    """
    # 1. Tag-based
    for tag in tags:
        domain = TAG_DOMAIN_MAP.get(tag)
        if domain:
            return domain

    # 2. Title-based
    for pattern, domain in TITLE_DOMAIN_RULES:
        if pattern.search(title):
            return domain

    # 3. URL-based
    if source_url:
        try:
            netloc = urlparse(source_url).netloc
            domain = URL_DOMAIN_MAP.get(netloc)
            if domain:
                return domain
        except Exception:  # noqa: S110  # 域名映射查询失败跳过该步, 走后续分类逻辑
            pass

    return None


def classify_type(
    tags: list[str],
    title: str = "",
) -> str | None:
    """Classify type (news/analysis/paper/tutorial/tool/opinion/standard) from tags and title."""
    # 1. Tag-based
    for tag in tags:
        t = TYPE_TAG_MAP.get(tag)
        if t:
            return t

    # 2. Title-based
    for pattern, t in TYPE_TITLE_RULES:
        if pattern.search(title):
            return t

    return None


def classify_difficulty(
    tags: list[str],
    title: str = "",
) -> str | None:
    """Classify difficulty (beginner/intermediate/advanced) from tags and title."""
    # 1. Tag-based
    for tag in tags:
        d = DIFFICULTY_TAG_MAP.get(tag)
        if d:
            return d

    # 2. Title-based
    for pattern, d in DIFFICULTY_TITLE_RULES:
        if pattern.search(title):
            return d

    return None


def classify_item(
    tags: list[str],
    title: str = "",
    source_url: str = "",
) -> dict:
    """Full classification of a single item: domain, type, difficulty, practice_domain.

    Returns:
        {"domain": str|None, "type": str|None, "difficulty": str|None,
         "practice_domain": str|None}   # practice_domain since DEV-0176
    """
    return {
        "domain": classify_domain(tags, title, source_url),
        "type": classify_type(tags, title),
        "difficulty": classify_difficulty(tags, title),
        "practice_domain": classify_practice_domain(tags, title),
    }


def batch_classify(items: list[dict]) -> list[dict]:
    """Batch classify a list of items from the knowledge repo.

    Each item dict must have at least: id, title, tags, source_url.
    Returns the same list with domain/type/difficulty populated.
    """
    results = []
    for item in items:
        tags = item.get("tags", [])
        if isinstance(tags, str):
            import json
            try:
                tags = json.loads(tags)
            except (json.JSONDecodeError, TypeError):
                tags = []
        tags = [t for t in tags if t]  # remove empty strings

        classification = classify_item(
            tags=tags,
            title=item.get("title", ""),
            source_url=item.get("source_url", ""),
        )
        item["domain"] = classification["domain"]
        item["type"] = classification["type"]
        item["difficulty"] = classification["difficulty"]
        item["practice_domain"] = classification["practice_domain"]
        # Derive topic from domain (simple fallback)
        if classification["domain"] and not item.get("topic"):
            item["topic"] = classification["domain"]
        results.append(item)

    return results


def batch_classify_with_terminology(
    items: list[dict],
    term_svc=None,
) -> list[dict]:
    """Optional security term normalization wrapper around batch_classify.

    If ``term_svc`` is provided, tags are normalized to canonical forms
    before classification. Falls back to vanilla batch_classify() when
    ``term_svc`` is None — preserving the pure-function contract.
    """
    if term_svc is None:
        return batch_classify(items)

    for item in items:
        tags = item.get("tags", [])
        if isinstance(tags, str):
            import json
            try:
                tags = json.loads(tags)
            except (json.JSONDecodeError, TypeError):
                tags = []
        tags = [t for t in tags if t]
        item["tags"] = term_svc.normalize_tags(tags)
    return batch_classify(items)


__all__ = [
    "PRACTICE_DOMAINS",
    "PRACTICE_DOMAIN_LABELS",
    "batch_classify",
    "batch_classify_with_terminology",
    "classify_difficulty",
    "classify_domain",
    "classify_item",
    "classify_item_with_ai",
    "classify_items_with_ai",
    "classify_practice_domain",
    "classify_type",
]


# ═══════════════════════════════════════════════════════════════
# AI 分类增援 (2026-09-18 方案 B, gate ai_classify — 默认关)
# 纯规则 classify_item 契约不动 (本文件以上部分保持 deterministic)。
# ═══════════════════════════════════════════════════════════════

_DOMAIN_VOCAB: frozenset[str] = frozenset(set(TAG_DOMAIN_MAP.values()))


def _ai_classify_enabled() -> bool:
    from backend.extensions import is_extension_enabled
    return is_extension_enabled("ai_classify")


def _build_ai_classify_prompt(title: str, tags: list[str], source_url: str) -> str:
    domains = ", ".join(sorted(_DOMAIN_VOCAB))
    return (
        "为以下资讯条目分类。domain 必须从候选列表中选一个, 无法判断填 null。\n"
        f"候选 domain: {domains}\n"
        f"标题: {title}\n"
        f"标签: {', '.join(tags) if tags else '(无)'}\n"
        f"来源: {source_url or '(无)'}\n"
        '只输出 JSON: {"domain": "...", "type": "...", "difficulty": "..."}'
    )


def _parse_classify_json(raw: str) -> dict | None:
    import json as _json
    import re as _re
    try:
        m = _re.search(r"\{.*\}", raw or "", _re.DOTALL)
        if not m:
            return None
        data = _json.loads(m.group(0))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def classify_item_with_ai(
    tags: list[str],
    title: str = "",
    source_url: str = "",
) -> dict:
    """classify_item 的 gate 化包装: 纯规则优先, domain miss 时 LLM 增援。

    - gate ai_classify 关 → 等价 classify_item (零 LLM 调用);
    - 仅规则结果 domain=None 时触发一次 LLM; domain 结果必须落在
      ``_DOMAIN_VOCAB`` 内才采纳, type/difficulty 仅补 None 槽位;
    - LLM 失败 / 解析失败 → 兜底纯规则结果 (增援永不伤害原行为)。
    """
    result = classify_item(tags, title, source_url)
    if not _ai_classify_enabled():
        return result
    if result.get("domain"):
        return result  # 规则命中 → 零 LLM
    try:
        import asyncio

        from backend.services.ai_hub.gateway import llm_service

        raw = asyncio.run(llm_service.generate(
            _build_ai_classify_prompt(title, list(tags), source_url),
            task="ai_classify",
        ))
        parsed = _parse_classify_json(raw or "")
        if parsed:
            llm_domain = parsed.get("domain")
            if not result.get("domain") and llm_domain in _DOMAIN_VOCAB:
                result["domain"] = llm_domain
            for key in ("type", "difficulty"):
                if not result.get(key) and parsed.get(key):
                    result[key] = str(parsed[key])
    except Exception:  # noqa: S110  # LLM 结果兜底解析失败返回纯规则结果
        pass  # 兜底: 任何失败返回纯规则结果
    return result


# ═══════════════════════════════════════════════════════════════
# 主流量批分类 (v0.8.6 P1-2c, gate ai_classify — 默认开)
# PRD 风险表 "LLM 成本失控 (语义管线主流量化后调用量↑)" 的双闸 =
# feature gate + 批级预算封顶; usage_log 由 gateway 全量记账。
# ═══════════════════════════════════════════════════════════════

AI_CLASSIFY_BUDGET_PER_BATCH = 20


def classify_items_with_ai(
    items: list[dict],
    *,
    max_llm_calls: int = AI_CLASSIFY_BUDGET_PER_BATCH,
) -> tuple[list[dict], int]:
    """batch_classify 的主流量 gate 化版本 (P1-2c): 规则优先 + 预算内 LLM 增援。

    与 batch_classify 同合并契约 (原 dict 就地补 domain/type/difficulty/
    practice_domain/topic), 另返回 llm_used 供调用方留痕观测。预算语义:
    - gate ai_classify 关 → 等价 batch_classify, 零 LLM;
    - 规则命中 domain → 零 LLM 不占预算 (绝大多数条目);
    - 规则 miss 且预算未尽 → classify_item_with_ai 增援 (LLM 失败兜底纯规则);
    - 预算用尽 → 剩余 miss 条目诚实保留 domain=None 不编造
      (PRD P0-6 精神; 采集批 5min 窗口有限, 积压由 llm_used 留痕可观测)。
    """
    results: list[dict] = []
    llm_used = 0
    gate_on = _ai_classify_enabled()
    # DEV-0308 R14: lazy import 哨兵探针 (本模块是纯函数测试大户, 不新增顶层依赖)
    from backend.logging_config import logger as _vis_log
    from backend.utils.shutdown import shutdown_yield_requested

    for idx, item in enumerate(items):
        # 停机协作让出 — 哨兵置位后不再烧 LLM 调用 (批循环跑在 worker 线程,
        # 主线程 executor join 等它; 让出缩短停机 + 省算力)。
        # 被让出条目 domain 留 NULL, 诚实日志 (影响面 = 当批尾部 LLM 增援条目)。
        if shutdown_yield_requested():
            _vis_log.warning(
                f"classify_items_with_ai: shutdown yield at {idx}/{len(items)} "
                f"(llm_used={llm_used}) — 余下条目本轮不分类"
            )
            break
        tags = item.get("tags", [])
        if isinstance(tags, str):
            import json
            try:
                tags = json.loads(tags)
            except (json.JSONDecodeError, TypeError):
                tags = []
        tags = [t for t in tags if t]  # remove empty strings

        title = item.get("title", "")
        url = item.get("source_url", "")
        classification = classify_item(tags=tags, title=title, source_url=url)
        if (
            gate_on
            and classification.get("domain") is None
            and llm_used < max_llm_calls
        ):
            llm_used += 1
            # gate 已确认开; 内部重跑一次纯规则 (廉价) 换单一增援路径
            classification = classify_item_with_ai(
                tags=tags, title=title, source_url=url,
            )

        item["domain"] = classification["domain"]
        item["type"] = classification["type"]
        item["difficulty"] = classification["difficulty"]
        item["practice_domain"] = classification["practice_domain"]
        if classification["domain"] and not item.get("topic"):
            item["topic"] = classification["domain"]
        results.append(item)

    return results, llm_used