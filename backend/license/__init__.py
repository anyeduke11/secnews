"""v0.11.0 FR-16 许可包 (D11=a Ed25519 本地校验 + D12=a+b 三态)。

- license_service: 三态判定 (trial/active/expired) + Ed25519 验签 + 机器绑定
  + 防时钟回拨 (settings KV 单源, 无新表无新迁移)
- gate: LicenseGateMiddleware — 过期后锁定付费面 (D12 切分表「行」域)
"""
