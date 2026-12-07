"""Phase 13 验证脚本:检查 /api/hotspots 是否还有 fallback URL。"""
import json
import os
import pathlib
import urllib.request

# v0.9.0 B-4 (DEV-0518): 后端 token 默认启用 — 回环读接口同样需凭据。
# env HOTSPOT_API_TOKEN 优先 (显式 "" = 关闭态, 不带头直通); 未设置读 backend/data/api_token。
_tok = os.environ.get("HOTSPOT_API_TOKEN")
if _tok is None:
    _f = pathlib.Path(__file__).resolve().parents[1] / "data" / "api_token"
    _tok = _f.read_text(encoding="utf-8").strip() if _f.is_file() else ""
_hdrs = {"X-Hotspot-Token": _tok} if _tok else {}

r = urllib.request.urlopen(
    urllib.request.Request(
        "http://127.0.0.1:8000/api/hotspots?limit=20&category=bid", headers=_hdrs
    )
)
d = json.loads(r.read())
items = d.get("items", [])
print(f"bid 分类返回 {len(items)} 条")
bad = [
    it for it in items
    if "example.com" in str(it.get("url", ""))
    or "google.com/search" in str(it.get("url", ""))
    or "bing.com/search" in str(it.get("url", ""))
]
print(f"含 example.com / google.com / bing.com 的: {len(bad)}")
for it in items[:5]:
    print("---")
    print("  title:", it.get("title", "")[:50])
    print("  url:", it.get("url", "")[:80])
    print("  is_fallback:", it.get("is_fallback", "?"))
    print("  source:", it.get("source", "?"))
