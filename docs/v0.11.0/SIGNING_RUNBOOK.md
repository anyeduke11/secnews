# v0.11.0 FR-17 签名/公证流程演练文档（D10=b：本版不实施，v1.0.0 直接执行）

> **状态**：演练文档，非本轮交付执行项。owner 裁决 D10=b（PRD §10.2:346，2026-12-12）——
> v0.11.0 交付**未签名 DMG**（安装说明见 `INSTALL_UNNOTARIZED.md`），签名/公证留 v1.0.0。
>
> **事实核实声明（诚实口径）**：本文命令序列写于 2026-12-13，当时本会话对外检索通道
> 不可用（developer.apple.com 域校验失败 / 搜索后端凭据 401），命令形态基于 Apple
> notarization 文档的既有认知整理，标记为 **未证实**。v1.0.0 执行前必须逐条对照
> https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution
> 官方现行文档复核，以官方为准。

## 0 前置条件（成本与时间线）

| 项 | 说明 | 代价 |
|---|---|---|
| Apple Developer Program | 个人/公司账号，签发 Developer ID Certificate 必需 | $99/年 |
| Developer ID Application 证书 | 装进钥匙串；Team ID 记录备用 | 申请审核 1-3 天 |
| App 专用密码（notarytool） | account.apple.com → 安全 → App 专用密码；存钥匙串 `AC_PASSWORD` 项，**不落文件** | — |
| 公证配额 | 按提交计，个人产品量级无忧 | 未证实具体限额，官方复核 |

## 1 现状基线（v0.11.0，本仓实证）

- 构建链：`scripts/build_v5_dmg.sh` 四步 — frontend build → `build_v5_backend.sh`
  （PyInstaller onedir 冻结）→ `npx electron-builder --mac --dir` →
  `hdiutil create -format UDZO`（脚本 :52-57）
- 全链**零 codesign / 零 notarytool / 零 entitlements 文件**（grep 实证）——
  即当前产物天然是「未签名 DMG」基线（上轮 `Hotspot-0.9.0.dmg` 267MB）
- 版本号双源：`backend/version.py`（唯一真源，AGENTS 版本一致性校验）；
  `desktop/package.json` version 需同步后再构建（v1.0.0 收口步骤）

## 2 接入方案（build_v5_dmg.sh 改造 diff 形态）

签名必须**先内后外**（Apple 明文红线：`--deep` 是 Apple 官方弃用语义，PyInstaller
内嵌 Python 解释器/`.so` 若不逐个先签，外层校验失败——本段执行时官方复核）：

```
# ── 新增文件 desktop/entitlements.plist ─────────────────────────
# 最小集（hotspot 无 JIT、无嵌入式脚本需求；逐项注释为什么开）：
# com.apple.security.cs.allow-unsigned-executable-memory   ← PyInstaller CPython 需要
# com.apple.security.cs.disable-library-validation         ← 内嵌第三方 .so 签名链不完整时
# （不开放 network client/server 之外的项；数据不出域承诺的一致性说明）

# ── build_v5_dmg.sh 在 electron-builder 之后、hdiutil 之前插入 ──:

IDENTITY="Developer ID Application: <NAME> (<TEAMID>)"

# (1) 冻结后端内嵌二进制自底向上签（PyInstaller dist 内全部 Mach-O）
find "dist-backend/_internal" -type f \( -name "*.so" -o -perm +111 \) -print0 \
  | xargs -0 -n1 codesign --force --options runtime --sign "$IDENTITY"

# (2) Electron 壳内 framework/helper 先签（electron-builder 产物树）
find "release/mac/Hotspot.app" -depth \( -name "*.framework" -o -name "*.node" \) \
  -exec codesign --force --options runtime --sign "$IDENTITY" {} \;

# (3) 外层 app bundle（带 entitlements）
codesign --force --options runtime --entitlements desktop/entitlements.plist \
  --sign "$IDENTITY" "release/mac/Hotspot.app"
codesign --verify --deep --strict --verbose=2 "release/mac/Hotspot.app"   # 校验(仅验签用 --deep 可)

# (4) 打 DMG（沿用现有 hdiutil 步骤）后公证 DMG 本体
hdiutil create -srcfolder ... Hotspot-<ver>.dmg        # 既有逻辑

xcrun notarytool submit "Hotspot-<ver>.dmg" \
  --apple-id "$APPLE_ID" --team-id "$TEAM_ID" \
  --password "@keychain:AC_PASSWORD" --wait

# (5) 失败排障（提交日志必须读，Apple 会指出未签的具体二进制）
xcrun notarytool log <submission-id> --apple-id ... --keychain-profile hotspot-notary

# (6) staple 双件套 + 终验
xcrun stapler staple "Hotspot-<ver>.dmg"
xcrun stapler staple "release/mac/Hotspot.app"
spctl --assess --type execute -vvv "release/mac/Hotspot.app"
xcrun stapler validate "Hotspot-<ver>.dmg"
```

建议用 `--keychain-profile hotspot-notary`（`notarytool store-credentials` 一次性
建立），避免命令行传凭据——与本仓 §8 密钥卫生纪律一致（凭据只经钥匙串/env，
不落脚本与日志）。

## 3 常见失败模式（执行时先查这几条）

1. **PyInstaller 内嵌 `.so` 未先签** → notarytool log 逐文件点名；按 (1) 循环补签后**重打** DMG 再提交（staple 对旧 ticket 无效）。
2. **Gatekeeper 对「拖入即运行」的 app 缓存判定** → 换机验证前 `xattr -dr com.apple.quarantine` 仅用于本地排障，交付物不得依赖它。
3. **entitlements 过宽被 Apple 打回** → 最小集原则，每项写注释理由。
4. **公证通过但 staple 失败** → DMG 被重新压缩改变结构；staple 必须是发布前最后一步。

## 4 v1.0.0 执行清单（引用即此文档）

- [ ] Apple Developer 账号就绪（$99/年，owner）
- [ ] `notarytool store-credentials` 建钥匙串 profile（不经手明文）
- [ ] entitlements.plist 落仓 + 本文 §2 改造合入 `build_v5_dmg.sh`（`HOTSPOT_SIGN=1` env 门控，默认仍产未签名版）
- [ ] 公证全链跑通 + `spctl`/`stapler validate` 双验
- [ ] 干净机双击安装验收（无「无法验证开发者」弹窗）
- [ ] 回写 PRD：D10 状态 b→已执行
