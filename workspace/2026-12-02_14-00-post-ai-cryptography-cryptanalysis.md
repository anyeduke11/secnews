# Post-AI Cryptography: Is Cryptographic Security Ready for AI-Driven Cryptanalysis?

来源: IACR ePrint | https://eprint.iacr.org/2026/3141
采集时间: 2026-12-02T06:00Z

摘要 (截断):
Advances in artificial intelligence affect both the cost of cryptanalytic attacks and the process of discovering them. In 2026, research with frontier language models led to the withdrawal of a lattice signature candidate from the NIST process, improved an attack on seven-round AES-128, and produced quasi-polynomial quantum algorithms for small-rank module lattices over power-of-two cyclotomic rings. None of them threatens a deployed standard, yet together they show that security parameters are

---

## 提炼

```json
{
  "summary": "前沿LLM驱动的密码分析在2026年已导致NIST晶格签名候选撤回、改进7轮AES-128攻击、并对二次幂循环域小秩模晶格给出准多项式量子算法；未威胁已部署标准，但表明固定安全参数不足以应对AI持续降维的攻击面。",
  "tech_topics": ["LLM-aided cryptanalysis", "post-quantum cryptography", "NIST PQC", "lattice signatures", "AES-128", "security parameters", "quantum algorithms"],
  "technique_area": "detection",
  "maturity": "research",
  "key_points": [
    "AI前沿LLM可显著降低密码分析发现成本，使候选算法在标准化过程中被淘汰（2026年一例晶格签名候选因此从NIST进程撤回）。",
    "同一方法学已用于改进7轮AES-128攻击，并产出小秩模晶格（二次幂循环环）上的准多项式量子算法——均不威胁当前部署标准。",
    "核心结论：安全参数需从固定值转向可随攻击能力动态校准的连续评估，建议部署方跟踪PQC标准化进程中的撤回事件与AI辅助分析进展。"
  ],
  "confidence": 0.78
}
```

## 行动建议

- **行动类型**: 研究跟踪
- **具体动作**: 将 eprint 2026/3141 及其引用链纳入 PQC 标准化跟踪清单；标注 NIST 撤回事件涉及的晶格签名候选与本文三个 2026 结果（LLM 攻击发现、7 轮 AES-128 改进、小秩模晶格准多项式量子算法）为安全参数复审触发条件；部署侧暂不调整既有密码选型，但需评估长期密钥/证书更新周期是否已预留参数再校准窗口。
- **相关角色**: 密码选型负责人
- **优先级**: P2
- **时限**: 14 天内完成跟踪清单登记与触发条件评估
