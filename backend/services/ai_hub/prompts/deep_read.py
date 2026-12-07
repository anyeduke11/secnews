"""ai_hub/prompts/deep_read.py — 分类型深度解读 (DeepRead) 视角与 prompt。

包含 profile 库、框架库、分节定义与 ``_build_deep_read_prompt``。纯函数/无状态。
"""
from __future__ import annotations

import json
from typing import Any

# ── DeepRead 分类型视角 (v0.7) ─────────────────────────────────
# 替代历史上写死在 deep_read_service.py 的"资深安全研究员 + 必须列 CVE/actor"
# —— 那套证据要求只对漏洞类成立, 对招标/创投/金融监管类文章会诱导模型编造。
# tone 只允许 mint / amber / red: 哨兵终端语义三色锁, red 专属漏洞告警语境。

DEEP_READ_PROFILE_VERSION = "v3"

_HEAD_SECTION = {"key": "key_takeaways", "title": "要点速读", "tone": "mint"}
_TAIL_SECTIONS = (
    {"key": "next_actions", "title": "我的动作", "tone": "mint"},
    {"key": "evidence_gaps", "title": "存疑与未证实", "tone": "amber"},
)

# 通用证据约束: 每条判断都要能对应原文, 否则进 evidence_gaps 而不是硬编。
_EVIDENCE_RULE = "每条判断须能对应原文片段; 无法对应的写进 evidence_gaps, 不要编造。"

# ── 分析框架库 (v2): 按文章类型自动选用的解读框架 ─────────────
# 框架 = 一组有组织视角的分节 + lens 提示语; profile 声明适用的框架,
# 与领域专属节组合 (语义重叠的通用节被框架节吸收, 领域独特节保留)。
_FRAMEWORKS: dict[str, dict[str, Any]] = {
    "what_why_how": {
        "lens": "What/Why/How 认知框架 — what 只写事实与定义 (是什么), why 只写影响与动因 (为什么现在重要), how 只写行动与应对 (该怎么做)",
        "sections": (
            {"key": "what", "title": "这是什么", "tone": "mint"},
            {"key": "why_matters", "title": "为什么重要", "tone": "amber"},
            {"key": "how_react", "title": "如何应对", "tone": "mint"},
        ),
    },
    "swot_lite": {
        "lens": "轻量 SWOT 框架 — strengths_opp 只写机会与优势面, weak_threat 只写短板与威胁面, 两条都要落到「对我的决策意味着什么」",
        "sections": (
            {"key": "strengths_opp", "title": "机会与优势", "tone": "mint"},
            {"key": "weak_threat", "title": "短板与威胁", "tone": "amber"},
        ),
    },
    "five_w": {
        "lens": "5W 要素框架 — who_when 回答谁发布/何时生效/约束谁, scope_bound 回答适用范围与边界条件, 禁止把范围外主体写进来",
        "sections": (
            {"key": "who_when", "title": "主体与时点", "tone": "mint"},
            {"key": "scope_bound", "title": "范围与约束", "tone": "amber"},
        ),
    },
}

DEEP_READ_PROFILES: dict[str, dict[str, Any]] = {
    # CVE 漏洞条目 (DEV-0300): NVD 回源事实 + 奇安信 TI 漏洞通告同构分节
    "cve": {
        "persona": (
            "你是一名漏洞情报分析师, 按 CERT 风险通告的规范把 NVD 结构化事实"
            "整理成中文漏洞总结 — 只陈述事实里有的内容, 影响版本/CVSS/状态"
            "逐项核对, 不外推事实之外的影响面或时间线"
        ),
        "frameworks": ("what_why_how",),
        "extra_sections": (
            {"key": "cve_info", "title": "漏洞信息", "tone": "amber"},
            {"key": "threat_assessment", "title": "威胁评估", "tone": "red"},
            {"key": "remediation", "title": "处置建议", "tone": "mint"},
        ),
        "budget": 8000,
        "evidence": (
            "CVSS 分数/向量、厂商与受影响产品、公开与更新时间必须与事实原文"
            "逐字一致; 处置建议只写事实中可推导的动作 (升级方向/参考链接),"
            "无补丁信息时明说「NVD 未收录补丁信息」。英文描述须译为中文但"
            "不得增删事实。利用条件写进 why_matters, 缓解动作写进 how_react。"
        ),
    },
    "security": {
        "persona": "你是一名安全应急响应工程师（蓝队值班），需要在几分钟内判断这条情报要不要现在就动手",
        "frameworks": ("what_why_how",),
        "extra_sections": (
            {"key": "impact_ioc", "title": "影响面与指标", "tone": "red"},
        ),
        "budget": 10000,
        "evidence": "尽量给出可核对的编号/受影响版本/组件名与具体缓解动作（补丁版本、配置项、检测规则）。利用条件写进 why_matters, 处置动作写进 how_react。",
    },
    "ai_security": {
        "persona": "你是一名 AI 安全研究员，关注模型与 Agent 系统的攻击面和可落地的加固手段",
        "frameworks": ("what_why_how",),
        "extra_sections": (
            {"key": "attack_surface", "title": "攻击面与绕过", "tone": "red"},
            {"key": "detection", "title": "监测信号", "tone": "amber"},
        ),
        "budget": 10000,
        "evidence": "区分「论文/厂商自述」与「独立复现」；缓解与加固手段写进 how_react, 可监测信号单列。",
    },
    "ai": {
        "persona": "你是一名 AI 平台负责人，判断这项能力对自己的产品是可用、可替代还是无关",
        "frameworks": ("what_why_how",),
        "extra_sections": (
            {"key": "capability_boundary", "title": "能力边界", "tone": "mint"},
        ),
        "budget": 8000,
        "evidence": "基准分数须注明评测方与条件；区分宣传口径与可验证结果。成本与替代方案写进 how_react。",
    },
    "finance": {
        "persona": "你是一名金融机构合规负责人 / CISO，只关心这条监管信息约束了谁、何时生效、违反的后果",
        "frameworks": ("five_w",),
        "extra_sections": (
            {"key": "penalty", "title": "罚则与追责", "tone": "amber"},
        ),
        "budget": 8000,
        "evidence": "禁止推测监管意图；只写原文出现的发文机关、条款、日期与罚则。监管要点并入 who_when, 义务与时限并入 scope_bound。",
    },
    "github": {
        "persona": "你是一名开源选型工程师，判断这个项目能不能进自己的技术栈、替换成本多大",
        "frameworks": ("swot_lite",),
        "extra_sections": (
            {"key": "license_risk", "title": "许可与合规", "tone": "amber"},
        ),
        "budget": 6000,
        "evidence": "区分 README 自述与实际能力；许可证结论须给出具体协议名与条款影响。定位与接入成本分别并入优势/短板两节。",
    },
    "startup": {
        "persona": "你是一名独立开发者 / 一人公司经营者，从别人的融资与失败里找可复制的做法与要避的坑",
        "frameworks": ("swot_lite",),
        "extra_sections": (
            {"key": "biz_signal", "title": "商业信号", "tone": "mint"},
        ),
        "budget": 6000,
        "evidence": "融资金额/轮次/投资方只写原文出现的；不要外推估值与赛道趋势。可复制做法写进 strengths_opp, 踩坑写进 weak_threat。",
    },
    "tech": {
        "persona": "你是一名 IT 架构师，梳理事实并判断这条技术动态对自己既有系统的实际影响",
        "frameworks": ("what_why_how",),
        "extra_sections": (
            {"key": "system_impact", "title": "对既有系统影响", "tone": "amber"},
        ),
        "budget": 6000,
        "evidence": "把「已发布 / 已宣布 / 传闻」分开陈述，不混为既成事实。后续看点写进 how_react。",
    },
}

# 未识别分类的兜底视角（不抛错，保证深度阅读总能出结果）
_GENERAL_PROFILE: dict[str, Any] = {
    "persona": "你是一名安全资讯研判员，为这条内容做结构化摘要与要点提炼",
    "frameworks": ("what_why_how",),
    "extra_sections": (),
    "budget": 8000,
    "evidence": _EVIDENCE_RULE,
}


def deep_read_profile_for(category: str | None) -> dict[str, Any]:
    """按文章分类取视角; 未知分类回落通用视角而不是抛错。"""
    return DEEP_READ_PROFILES.get(str(category or ""), _GENERAL_PROFILE)


def deep_read_framework_lens(category: str | None) -> str:
    """该分类所选框架的 lens 提示语 (多框架以「；」连接), 注入 prompt 约束各节写法。"""
    profile = deep_read_profile_for(category)
    lenses = [_FRAMEWORKS[f]["lens"] for f in profile.get("frameworks", ()) if f in _FRAMEWORKS]
    return "；".join(lenses)


def deep_read_sections(category: str | None, framework: str | None = None) -> list[dict[str, str]]:
    """该分类的有序分节定义: 要点速读 + 框架节 + 领域专属节 + 我的动作 + 存疑与未证实。

    v3: ``framework`` 可显式指定 (LLM 自选框架的返回值); None/非法值回落
    profile 默认声明的框架集合 —— 调用方解析 LLM 响应时先取 framework 键
    再用本函数取节定义, 两处必须同源。
    """
    profile = deep_read_profile_for(category)
    frameworks = profile.get("frameworks", ())
    if framework is not None and framework in _FRAMEWORKS:
        frameworks = (framework,)
    fw_sections: list[dict[str, str]] = []
    for f in frameworks:
        fw = _FRAMEWORKS.get(f)
        if fw:
            fw_sections.extend(fw["sections"])
    return [_HEAD_SECTION, *fw_sections, *profile["extra_sections"], *_TAIL_SECTIONS]


def _framework_menu(default_fw: tuple[str, ...]) -> str:
    """v3 框架菜单: 全部可选框架的键与节定义, 供 LLM 按内容自选。"""
    lines = []
    for name, fw in _FRAMEWORKS.items():
        secs = "、".join(f"{s['key']}({s['title']})" for s in fw["sections"])
        mark = " ← 默认推荐" if name in default_fw else ""
        lines.append(f"- {name}: {secs}{mark} — {fw['lens'].split(' — ')[0]}")
    return "\n".join(lines)


def _build_deep_read_prompt(
    category: str | None,
    entity_meta: dict[str, str],
    content: str,
    framework: str | None = None,
) -> str:
    """构建分类型深度解读 prompt (v3 框架自选 / 用户指定)。

    - ``framework`` 空/None/非法 → LLM 从框架菜单按内容自选 1 个 (默认推荐
      profile 声明的), 首键 ``framework`` 声明所选; 解析端用
      ``deep_read_sections(category, framework)`` 同源取节定义。
    - ``framework`` 合法 → 用户显式指定: prompt 菜单只保留该框架, 强制选用。
    - ``headline``: 一句话解读标题 (≤40 字, 概括这条资讯的核心判断)。
    - 字数按语义: 要点速读 100~250 字完整总结, 其余节 60~150 字按语义需要。
    """
    profile = deep_read_profile_for(category)
    default_fw = tuple(f for f in profile.get("frameworks", ()) if f in _FRAMEWORKS)
    pinned = framework if framework in _FRAMEWORKS else None
    schema = json.dumps(
        {s["key"]: "<本节内容, markdown>" for s in deep_read_sections(category)},
        ensure_ascii=False,
        indent=2,
    )
    budget = int(profile["budget"])
    meta_lines = "".join(
        f"[{k}] {v}\n" for k, v in entity_meta.items() if v and k != "entity_type"
    )
    if pinned:
        fw_rule = (
            f"2. 首键 \"framework\": 已由用户指定为 \"{pinned}\", 原样返回该值。\n"
            f"3. 次键 \"headline\": 一句话解读标题, ≤40 字, 给出核心判断而非复述标题。\n"
            "4. 只返回该框架对应的节键 (加该分类专属节与头尾节), 每节 markdown"
            " (可用列表/粗体), 不得返回其他框架的节键。\n"
        )
        menu = f"用户已指定框架: {pinned} — {_FRAMEWORKS[pinned]['lens'].split(' — ')[0]}"
    else:
        fw_rule = (
            "2. 首键 \"framework\": 从下方框架菜单中选 1 个最契合本文内容的框架键"
            f" (默认推荐: {'、'.join(default_fw) or 'what_why_how'}; 内容明显更适合其他框架时可改选)。\n"
            "3. 次键 \"headline\": 一句话解读标题, ≤40 字, 给出核心判断而非复述标题。\n"
            "4. 然后只返回所选框架对应的节键 (加该分类专属节与头尾节), 每节 markdown"
            " (可用列表/粗体), 不得返回未选框架的节键。\n"
        )
        menu = f"框架菜单:\n{_framework_menu(default_fw)}"
    return (
        f"{profile['persona']}。请分析下面这条资讯, 生成结构化深度解读。\n\n"
        "严格要求:\n"
        "1. 必须返回合法 JSON, 不要套外层 ```json 围栏。\n"
        f"{fw_rule}"
        "5. 字数按语义需要, 禁止注水与复述原文: key_takeaways 100~250 字完整总结;"
        " 其余节 60~150 字, 信息密度优先。\n"
        f"6. 证据约束: {profile['evidence']} {_EVIDENCE_RULE}\n"
        "7. next_actions 必须站在安全从业者视角给可落地动作 (检测/加固/评估/跟踪,"
        " 注明优先级), 不写泛泛的\"持续关注\"。\n\n"
        f"{menu}\n\n"
        f"默认分节示例 (所选框架不同时节键相应替换):\n{schema}\n\n"
        f"来源元信息:\n{meta_lines or '(无)'}\n\n"
        f"待分析内容 (最多 {budget} 字符):\n{content[:budget]}"
    )
