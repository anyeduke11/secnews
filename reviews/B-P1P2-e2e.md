# B-P1P2-e2e 复核（commit 5086049）

## 结论：不成立
D1 未覆盖全部同类漏列点（仍存在活路径丢 `intel_domain`）；D3 判定条件有可复现误杀，注释契约与实证矛盾；新增测试缺关键反向用例。三处改动本身方向正确，但 commit 声称的"所有读取路径"与"不误杀"不成立。

## 逐项证据

### 1. D1 漏列点未穷尽
- `backend/repository/hotspot_repo.py:513-524`（`search` SQL）无 `intel_domain`，`:534` 经 `_row_to_item`；`:126-130` 缺列回退 `other`。复算 `search("OpenSSH")` → `['other']`。
- `backend/repository/hotspot_repo.py:1120-1124`、`:1136-1139`（`list_by_tags` 两模式 SQL）无 `intel_domain`，`:1148` 经 `_row_to_item`。复算 or/and 均 `['other']`。该路径是活路径：`backend/api/hotspots.py:61-65` tags → `hotspot_service.py:605 list_by_tags`。
- 新增测试 `test_hotspot_repo.py:110-123` 仅断言 `get_by_id` + `query`，未覆盖 `search`/`list_by_tags`（也未覆盖 `query_in_range`）。
- 附带：P2 job 实际走 `intel_repo.py:88-98`（已含 `intel_domain`），D1 注释"P2 提取因此拿不到域"与实际链路不符（不影响 D1 是 bug 修复）。

### 2. D3 误杀/漏判
- 误杀复算：`Fastjson 反序列化致 RCE`(18字)、`JSON Schema 校验绕过致越权`(19字) → `_looks_like_template_echo=True`（`json`/`schema` 子串匹配，`intel_service.py:269-287`）。
- 漏判：回显整段模板（`config/intel_skills/vulnerability.md` 879字）→ `len≥48` → False；占位符落在 `impact_summary` 等未检查字段 → False。
- `intel_service.py:278-279` 注释"真实短摘要不含这些词, 故不误杀"与上述实证矛盾。

### 3. 测试有效性
- `test_extract_template_echo_returns_none`（`test_intel_service.py:117-125`）有效：复算令 guard 恒 False 后该 payload 仍产 draft，测试会失败。
- `test_extract_short_real_summary_still_succeeds`（`:128-139`）仅覆盖无 hint 短摘要，缺"含 hint 的真实短摘要"反向用例（即第 2 节误杀样本）。
- D2（`maintenance.py:107` 45→90）无任何断言 job 传参的用例。

## 命令输出摘要
- `pytest test_hotspot_repo.py test_intel_service.py -q` → 30 passed。
- 复算脚本：`get_by_id: vulnerability / search: ['other'] / list_by_tags(or): ['other'] / list_by_tags(and): ['other']`。

## 第二轮复核

结论：成立，三项均闭合，无新功能缺陷。

1. D1：`hotspot_repo.py` 五路径(search/list_by_tags and|or/get_by_id/query/query_in_range) SELECT 均含 intel_domain；测试 `:110-149` 覆盖余四条，缺列回退 other 故能失败。
2. D3：Fastjson/JSON Schema → False，模板 JSON 回显 → True；注释 `:281` 与实不符。
3. D2：monkeypatch 命中函数级 import；33 passed；45 副本 → `assert 45 == 90` 失败。
另：5086049 致 query/query_in_range 重复列 intel_domain，无害。
