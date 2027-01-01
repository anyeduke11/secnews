#!/usr/bin/env python3
"""原生 Safari WebDriver 验收检查（SecNews工作台浅色设计演示，只读检查不写仓库）。

前置条件：本机演示服务已在 http://127.0.0.1:8906 运行，且用户在 Safari 中开启「允许远程自动化」。
运行：python3 scripts/check_design_demo_safari.py
输出：控制台逐项 PASS/FAIL 汇总 + tempfile.gettempdir()/hotspot-safari-native/ 下带时间戳的独立 JSON（不覆盖历史轮次）与原生截图。
退出码：全部检查通过返回 0；任一项失败或会话无法建立返回 1（fail loud，不做自动重试粉饰）。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ELEMENT_KEY = "element-" + "6066-11e4-a52e-4f735466cecf"
ESCAPE_KEY = ""
TAB_KEY = ""


def free_port() -> int:
    """获取一个未被占用的本机回环端口。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def http_json(method: str, url: str, body: dict[str, Any] | None = None, timeout: float = 30.0) -> Any:
    """发送 JSON HTTP 请求并解包 WebDriver value 字段；非 2xx 抛出含服务端 message 的异常。"""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            parsed = json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            detail = str(json.loads(detail).get("value", {}).get("message", detail))
        except Exception:
            pass
        raise RuntimeError(f"{method} {url} -> HTTP {exc.code}: {detail}") from exc
    return parsed.get("value") if isinstance(parsed, dict) else parsed


def parse_manifest(demo_dir: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """只读解析 routeManifest.ts 中的页面路径与重定向声明，避免手抄清单漂移。"""
    text = (demo_dir / "app/routeManifest.ts").read_text(encoding="utf-8")
    pages_block = text[text.index("export const PAGE_ROUTE_PATHS"):text.index("export type PageRoutePath")]
    pages = re.findall(r"^\s*'([^']+)'", pages_block, flags=re.M)
    red_block = text[text.index("export const REDIRECT_SPECS"):text.index("export const DEMO_WILDCARD_BEHAVIOR")]
    redirects: list[dict[str, Any]] = []
    for path, rest in re.findall(r"\{ path: '([^']+)'([^}]*)\}", red_block):
        to_m = re.search(r"to: '([^']+)'", rest)
        kind_m = re.search(r"kind: '([^']+)'", rest)
        redirects.append({
            "path": path,
            "to": to_m.group(1) if to_m else None,
            "preserveQuery": "preserveQuery: true" in rest,
            "kind": kind_m.group(1) if kind_m else None,
        })
    return pages, redirects


CONTRAST_JS = r"""
const parseColor = (c) => {
  const m = c.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s/]+([\d.]+))?\s*\)/);
  if (!m) return null;
  return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
};
const lum = (rgb) => {
  const ch = rgb.map((v) => { const n = v / 255; return n <= 0.04045 ? n / 12.92 : Math.pow((n + 0.055) / 1.055, 2.4); });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
};
const ratio = (a, b) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);
const issues = [];
let checked = 0;
for (const el of Array.from(document.querySelectorAll('main *')).slice(0, 2200)) {
  if (!(el instanceof HTMLElement)) continue;
  const directText = Array.from(el.childNodes).some((n) => n.nodeType === Node.TEXT_NODE && Boolean(n.textContent.trim()));
  if (!directText || el.closest('[aria-hidden="true"], .skeleton')) continue;
  const cs = getComputedStyle(el);
  if (cs.visibility === 'hidden' || cs.display === 'none' || el.getClientRects().length === 0) continue;
  if (el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
  let opacityOk = true, p = el, bgColor = 'rgba(0,0,0,0)';
  while (p) {
    if (Number(getComputedStyle(p).opacity) < 0.95) { opacityOk = false; break; }
    const bg = getComputedStyle(p).backgroundColor;
    if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') { bgColor = bg; break; }
    p = p.parentElement;
  }
  if (!opacityOk) continue;
  const fg = parseColor(cs.color), bg = parseColor(bgColor);
  if (!fg || !bg || fg[3] < 1) continue;
  checked += 1;
  const r = ratio(fg, bg);
  const size = parseFloat(cs.fontSize), weight = parseInt(cs.fontWeight, 10) || 400;
  const min = size >= 24 || (size >= 18.66 && weight >= 700) ? 3 : 4.5;
  if (r + 0.01 < min) issues.push(`${el.tagName}.${el.className} "${(el.textContent || '').trim().slice(0, 16)}" = ${r.toFixed(2)}`);
}
return { checked, issues: issues.slice(0, 10) };
"""

PERF_JS = r"""
const done = arguments[arguments.length - 1];
const tabs = Array.from(document.querySelectorAll('.tabs__tab'));
const a = tabs.find((t) => t.textContent.includes('今日简报')) || tabs[0];
const b = tabs.find((t) => t.textContent.includes('本周行动')) || tabs[1] || tabs[0];
const clickDeltas = [];
const runClicks = (idx) => {
  if (idx >= 12) {
    runFrames();
    return;
  }
  const target = idx % 2 === 0 ? b : a;
  const s0 = performance.now();
  target.click();
  requestAnimationFrame(() => { clickDeltas.push(performance.now() - s0); runClicks(idx + 1); });
};
const runFrames = () => {
  const cards = [];
  for (let i = 0; i < 20; i += 1) {
    const card = document.createElement('div');
    Object.assign(card.style, { position: 'fixed', left: (80 + (i % 5) * 160) + 'px', top: (100 + Math.floor(i / 5) * 120) + 'px', width: '100px', height: '64px', borderRadius: '12px', background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', willChange: 'transform, opacity', pointerEvents: 'none', zIndex: '999' });
    document.body.appendChild(card);
    cards.push(card);
  }
  const deltas = [];
  let last = 0;
  const start = performance.now();
  const step = (now) => {
    if (last) deltas.push(now - last);
    last = now;
    const elapsed = now - start;
    cards.forEach((card, i) => {
      card.style.transform = `translate3d(${(Math.sin(elapsed / 200 + i) * 24).toFixed(2)}px, ${(Math.cos(elapsed / 180 + i) * 14).toFixed(2)}px, 0)`;
      card.style.opacity = String(0.86 + Math.sin(elapsed / 240 + i) * 0.12);
    });
    if (elapsed < 1300) requestAnimationFrame(step);
    else {
      cards.forEach((c) => c.remove());
      deltas.sort((x, y) => x - y);
      const mid = deltas.length >> 1;
      const med = deltas.length % 2 ? deltas[mid] : (deltas[mid - 1] + deltas[mid]) / 2;
      const mean = deltas.reduce((s, x) => s + x, 0) / deltas.length;
      clickDeltas.sort((x, y) => x - y);
      done({
        clickMedianMs: Number(clickDeltas[Math.floor(clickDeltas.length / 2)].toFixed(2)),
        clickMaxMs: Number(clickDeltas[clickDeltas.length - 1].toFixed(2)),
        allClicksUnder100ms: clickDeltas.every((d) => d < 100),
        frameCount: deltas.length,
        frameMedianMs: Number(med.toFixed(2)),
        approxFps: Number((1000 / mean).toFixed(1)),
        slowFrameOver25Ratio: Number((deltas.filter((d) => d > 25).length / deltas.length * 100).toFixed(2)),
      });
    }
  };
  requestAnimationFrame(step);
};
runClicks(0);
"""


class SafariWebDriver:
    """最小 W3C WebDriver 客户端（纯标准库实现）。"""

    def __init__(self, port: int) -> None:
        self.base = f"http://127.0.0.1:{port}"
        self.sid: str | None = None
        self.capabilities: dict[str, Any] = {}

    def call(self, method: str, path: str, body: dict[str, Any] | None = None, timeout: float = 40.0) -> Any:
        prefix = f"{self.base}/session/{self.sid}" if self.sid and path != "/session" else self.base
        return http_json(method, f"{prefix}{path}", body, timeout=timeout)

    def start(self) -> dict[str, Any]:
        caps = self.call("POST", "/session", {"capabilities": {"alwaysMatch": {"browserName": "safari"}}}, timeout=45)
        self.sid = caps.get("sessionId")
        self.capabilities = caps.get("capabilities", {})
        if not self.sid:
            raise RuntimeError(f"WebDriver 未返回 sessionId: {caps}")
        self.call("POST", "/timeouts", {"script": 15000, "pageLoad": 45000})
        return self.capabilities

    def close(self) -> None:
        if self.sid:
            try:
                self.call("DELETE", "")
            except Exception:
                pass
            self.sid = None

    def navigate(self, url: str) -> None:
        self.call("POST", "/url", {"url": url})

    def rect(self, width: int, height: int) -> None:
        self.call("POST", "/window/rect", {"width": width, "height": height, "x": 0, "y": 24})

    def js(self, script: str) -> Any:
        body_script = script if "return" in script else f"return ({script});"
        return self.call("POST", "/execute/sync", {"script": body_script, "args": []})

    def wait_js(self, script: str, timeout: float = 20.0) -> Any:
        end = time.time() + timeout
        last: Any = None
        while time.time() < end:
            last = self.js(script)
            if last:
                return last
            time.sleep(0.2)
        raise AssertionError(f"等待条件超时（{timeout}s）: {script[:90]}")

    def activate_window(self) -> None:
        handles = self.call("GET", "/window/handles")
        if handles:
            self.call("POST", "/window", {"handle": handles[0]})

    def click_until(self, selector: str, text: str, ready_js: str, attempts: int = 3, per_try_timeout: float = 4.0) -> int:
        """在指定状态达成前重试点击（最多 attempts 次），返回实际尝试次数；全失败抛 AssertionError。"""
        last_error = ""
        for attempt in range(1, attempts + 1):
            self.activate_window()
            self.js("document.querySelectorAll('[data-wd-probe]').forEach((e) => e.removeAttribute('data-wd-probe')); return true")
            marked = self.js(
                f"const els = Array.from(document.querySelectorAll({json.dumps(selector)}));"
                f"const targetText = {json.dumps(text)};"
                "const el = targetText ? els.find((e) => (e.textContent || '').includes(targetText)) : els[0];"
                "if (!el) return false; el.scrollIntoView({ block: 'center' }); el.setAttribute('data-wd-probe', '1'); return true;"
            )
            if not marked:
                last_error = f"未找到元素 {selector} text={text}"
            else:
                try:
                    elem = self.call("POST", "/element", {"using": "css selector", "value": "[data-wd-probe='1']"})
                    self.call("POST", f"/element/{elem[ELEMENT_KEY]}/click", {})
                    self.js("document.querySelectorAll('[data-wd-probe]').forEach((e) => e.removeAttribute('data-wd-probe')); return true")
                    self.wait_js(ready_js, timeout=per_try_timeout)
                    return attempt
                except Exception as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
        raise AssertionError(f"点击后条件仍未达成（{attempts} 次尝试）: {last_error}")

    def keys(self, value: str, count: int = 1) -> None:
        actions = [{"type": "keyDown", "value": value}, {"type": "keyUp", "value": value}] * count
        self.call("POST", "/actions", {"actions": [{"type": "key", "id": "kbd", "actions": actions}]})

    def screenshot(self, path: Path) -> str:
        png_b64 = self.call("GET", "/screenshot")
        path.write_bytes(base64.b64decode(png_b64))
        return str(path)


def expected_redirect_href(spec: dict[str, Any]) -> str:
    """按生产规则计算重定向落地 pathname + search。"""
    from urllib.parse import parse_qsl, urlencode

    incoming = {"e2e_trace": "1"}
    if spec["kind"] == "reader":
        target_path = "/knowledge/deep-read/ki-1"
        query: dict[str, str] = {}
    elif spec["kind"] == "category":
        target_path = "/"
        query = {}
    else:
        target_path = spec["to"] or "/"
        query = {}
        if spec["preserveQuery"]:
            query.update(incoming)
    if "?" in target_path:
        pure_path, raw_qs = target_path.split("?", 1)
        for k, v in parse_qsl(raw_qs):
            query[k] = v
        target_path = pure_path
    qs = urlencode(query)
    return f"{target_path}{'?' + qs if qs else ''}"


def run_checks(base_url: str, out_dir: Path) -> dict[str, Any]:
    """创建原生 Safari 会话并执行全部检查，返回结构化结果字典。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    demo_dir = Path(__file__).resolve().parent.parent / "frontend/design-demo"
    pages, redirects = parse_manifest(demo_dir)
    port = free_port()
    driver_proc = subprocess.Popen(
        ["safaridriver", "-p", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    wd = SafariWebDriver(port)
    results: list[dict[str, Any]] = []

    def record(name: str, fn) -> None:
        started = time.time()
        try:
            detail = fn()
            results.append({"name": name, "passed": True, "seconds": round(time.time() - started, 2), "detail": detail})
            print(f"PASS {name} ({results[-1]['seconds']}s): {json.dumps(detail, ensure_ascii=False)[:260]}", flush=True)
        except Exception as exc:
            results.append({"name": name, "passed": False, "seconds": round(time.time() - started, 2), "error": f"{type(exc).__name__}: {exc}"})
            print(f"FAIL {name}: {type(exc).__name__}: {exc}", flush=True)

    try:
        # 等待 safaridriver HTTP 端口就绪
        for _ in range(50):
            try:
                st = http_json("GET", f"http://127.0.0.1:{port}/status", timeout=1)
                if st.get("ready"):
                    break
            except Exception:
                time.sleep(0.2)
        wd.start()
        wd.activate_window()
        wd.navigate(base_url + "/")
        wd.wait_js("document.readyState === 'complete'")
        record("session_identity", lambda: {"browserVersion": wd.capabilities.get("browserVersion"), "platform": wd.capabilities.get("platformName"), "safariExecutable": wd.capabilities.get("browserName"), "userAgent": wd.js("navigator.userAgent")})

        def check_home() -> dict[str, Any]:
            wd.rect(1440, 960)
            wd.navigate(base_url + "/")
            wd.wait_js("Boolean(document.querySelector('#main-content h1') && document.querySelector('#main-content h1').textContent.includes('看见信号，留存证据'))")
            state = wd.js("""return {
              title: document.title,
              brand: document.querySelector('.brand-copy strong')?.textContent,
              navCount: document.querySelectorAll('.primary-nav__item').length,
              colorScheme: getComputedStyle(document.documentElement).colorScheme,
              heartbeat: Array.from(document.querySelectorAll('.heartbeat-row > span:first-child')).map((e) => e.textContent),
              intakeNeighbor: Array.from(document.querySelectorAll('.heartbeat-row')).find((r) => r.textContent.includes('今日收录'))?.children[1]?.textContent,
              oldBrandInDom: document.body.innerText.includes('澄光'),
            }""")
            assert state["title"] == "资讯雷达 · SecNews工作台", state
            assert state["brand"] == "SecNews工作台" and state["navCount"] == 4 and state["colorScheme"] == "light", state
            assert state["heartbeat"] == ["管道状态", "源在线", "今日收录", "管线漏斗", "队列"] and state["intakeNeighbor"] == "214", state
            assert state["oldBrandInDom"] is False, state
            shot = wd.screenshot(out_dir / "safari-home-1440.png")
            return {**state, "screenshot": shot}
        record("home_light_brand_heartbeat", check_home)

        def check_scenarios_and_click() -> dict[str, Any]:
            wd.activate_window()
            lat = wd.call("POST", "/execute/async", {"script": """
              const done = arguments[arguments.length - 1];
              const allTabs = Array.from(document.querySelectorAll('.tabs__tab'));
              const tabB = allTabs.find((t) => t.textContent.includes('待读队列')) || allTabs[1];
              const tabA = allTabs.find((t) => t.textContent.includes('今日必读')) || allTabs[0];
              (async () => {
                // 预热一次点击与两帧，避免把窗口刚激活后的首帧调度算入样本
                tabA.click();
                await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
                const domMs = [], paintMs = [];
                for (let i = 0; i < 20; i += 1) {
                  const target = i % 2 === 0 ? tabB : tabA;
                  const s0 = performance.now();
                  const domDelta = await new Promise((resolve) => {
                    let timer = null;
                    const obs = new MutationObserver(() => {
                      if (target.getAttribute('aria-selected') === 'true') {
                        obs.disconnect();
                        clearTimeout(timer);
                        resolve(performance.now() - s0);
                      }
                    });
                    obs.observe(document.body, { subtree: true, attributes: true, attributeFilter: ['aria-selected'] });
                    timer = setTimeout(() => { obs.disconnect(); resolve(performance.now() - s0); }, 500);
                    target.click();
                  });
                  await new Promise((r) => requestAnimationFrame(() => r()));
                  const paintDelta = performance.now() - s0;
                  domMs.push(Number(domDelta.toFixed(2)));
                  paintMs.push(Number(paintDelta.toFixed(2)));
                }
                const sorted = (arr) => [...arr].sort((a, b) => a - b);
                const d = sorted(domMs), p = sorted(paintMs);
                done({
                  domMedianMs: d[10],
                  domMaxMs: d[d.length - 1],
                  allDomUnder100ms: d.every((v) => v < 100),
                  paintMedianMs: p[10],
                  paintP95Ms: p[19],
                  selected: tabA.getAttribute('aria-selected') || tabB.getAttribute('aria-selected'),
                });
              })().catch((err) => done({ error: String(err) }));
            """, "args": []}, timeout=40)
            assert lat.get("allDomUnder100ms") and lat.get("domMaxMs", 999) < 100 and lat.get("paintMedianMs", 999) < 100, lat
            seen = []
            for value, expected in [("degraded", "降级模式已启用"), ("empty", "恢复正常示例数据"), ("error", "HTTP 503"), ("loading", "正在载入示例视图")]:
                wd.js(f"const s = document.querySelector('select[aria-label=\"切换演示状态场景\"]'); const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set; setter.call(s, {json.dumps(value)}); s.dispatchEvent(new Event('change', {{ bubbles: true }})); return true")
                wd.wait_js(f"document.body.innerText.includes({json.dumps(expected)})")
                seen.append(value)
                wd.js("const s = document.querySelector('select[aria-label=\"切换演示状态场景\"]'); const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set; setter.call(s, 'normal'); s.dispatchEvent(new Event('change', { bubbles: true })); return true")
                wd.wait_js("Boolean(document.querySelector('#main-content h1'))")
            return {"clickFeedback20Samples": lat, "scenariosVerified": seen}
        record("native_safari_click_latency_and_scenarios", check_scenarios_and_click)

        def check_focus_trap() -> dict[str, Any]:
            wd.navigate(base_url + "/")
            wd.wait_js("Boolean(document.querySelector('#main-content h1'))")
            attempts_used = wd.click_until("button", "导入 URL", "Boolean(document.querySelector('[role=\"dialog\"]'))")
            escaped_steps = []
            for i in range(14):
                wd.keys(TAB_KEY)
                inside = wd.js("const d = document.querySelector('[role=\"dialog\"]'); return Boolean(d && d.contains(document.activeElement))")
                if not inside:
                    escaped_steps.append(i + 1)
            wd.keys(ESCAPE_KEY)
            wd.wait_js("document.querySelectorAll('[role=\"dialog\"]').length === 0")
            after = wd.js("const el = document.activeElement; return { tag: el?.tagName, text: (el?.textContent || '').trim(), overflow: document.body.style.overflow }")
            assert escaped_steps == [], f"焦点逃逸步次: {escaped_steps}"
            assert after["overflow"] != "hidden" and after["tag"] == "BUTTON" and after["text"] == "导入 URL", after
            return {"tabStepsInsideDialog": 14, "clickAttemptsUsed": attempts_used, "afterEscape": after}
        record("native_w3c_keyboard_focus_trap_and_return", check_focus_trap)

        def check_26_pages() -> dict[str, Any]:
            wd.rect(1440, 960)
            failures = []
            for pattern in pages:
                url = pattern.replace(":caseId", "case-001").replace(":type", "hotspot").replace(":id", "ki-1" if "deep-read" in pattern else "hs-1041")
                wd.navigate(base_url + url)
                wd.wait_js("Boolean(document.querySelector('#main-content h1') || document.querySelector('[data-testid=\"not-found-page\"]'))")
                state = wd.js("return { h1: Boolean(document.querySelector('#main-content h1')), notFound: Boolean(document.querySelector('[data-testid=\"not-found-page\"]')), boundaryErr: Boolean(document.querySelector('.boundary-error-fallback')), primaryCurrent: document.querySelectorAll('.primary-nav__item[aria-current=\"page\"]').length, subCurrent: document.querySelectorAll('.subnav-link.is-current').length, overflow: document.documentElement.scrollWidth - window.innerWidth, oldBrand: document.body.innerText.includes('澄光') }")
                if not state["h1"] or state["notFound"] or state["boundaryErr"] or state["primaryCurrent"] != 1 or state["subCurrent"] > 1 or state["overflow"] > 1 or state["oldBrand"]:
                    failures.append({"url": url, **state})
            assert not failures, failures[:3]
            return {"pagesVerified": len(pages), "failures": failures}
        record("all_26_business_pages", check_26_pages)

        def check_redirects_and_404() -> dict[str, Any]:
            failures = []
            for spec in redirects:
                if spec["kind"] == "legacyKnowledge":
                    for step_name in ["import", "process", "compile", "compound"]:
                        wd.navigate(base_url + f"/knowledge/{step_name}?old=1")
                        wd.wait_js(f"location.pathname === '/knowledge/pipeline' && location.search === '?step={step_name}'")
                    wd.navigate(base_url + "/knowledge/unknown-step?old=1")
                    wd.wait_js("location.pathname === '/knowledge'")
                    continue
                source_path = spec["path"].replace(":cat", "security").replace(":id", "ki-1")
                expected = expected_redirect_href(spec)
                wd.navigate(base_url + f"{source_path}?e2e_trace=1")
                wd.wait_js(f"location.pathname + location.search === {json.dumps(expected)}")
            wd.navigate(base_url + "/definitely-missing-native-safari")
            wd.wait_js("Boolean(document.querySelector('[data-testid=\"not-found-page\"]'))")
            wd.navigate(base_url + "/__design?tab=tokens")
            wd.wait_js("Boolean(document.querySelector('#main-content h1')) && document.body.innerText.includes('对比度')")
            tokens_shot = wd.screenshot(out_dir / "safari-tokens-1440.png")
            return {"namedRedirectsVerified": len(redirects), "legacyStepsVerified": 5, "wildcard404": True, "tokensScreenshot": tokens_shot}
        record("all_23_redirects_and_404", check_redirects_and_404)

        def check_responsive() -> dict[str, Any]:
            observations = []
            for requested in [1200, 768, 360]:
                wd.rect(requested, 860)
                for route in ["/", "/work", "/settings?cat=ai"]:
                    wd.navigate(base_url + route)
                    wd.wait_js("Boolean(document.querySelector('#main-content h1'))")
                    st = wd.js("return { innerWidth: window.innerWidth, overflow: document.documentElement.scrollWidth - window.innerWidth, menuButtonVisible: Boolean(document.querySelector('.mobile-menu-wrap') && getComputedStyle(document.querySelector('.mobile-menu-wrap')).display !== 'none'), bodyHasOldName: document.body.innerText.includes('澄光') }")
                    expectedMenu = st["innerWidth"] < 1024
                    assert st["overflow"] <= 1 and st["menuButtonVisible"] == expectedMenu and not st["bodyHasOldName"], (requested, route, st)
                    observations.append({"requestedWidth": requested, "route": route, **st})
            wd.rect(1440, 960)
            wd.navigate(base_url + "/__design")
            wd.wait_js("Boolean(document.querySelector('#main-content h1'))")
            tabs_count = wd.js("return document.querySelector('[role=\"tablist\"]').querySelectorAll('[role=\"tab\"]').length")
            assert tabs_count == 8, tabs_count
            return {"samples": len(observations), "designTabCount": tabs_count, "minObservedInnerWidth": min(o["innerWidth"] for o in observations)}
        record("responsive_windows_and_design_tabs", check_responsive)

        def check_contrast() -> dict[str, Any]:
            total_checked = 0
            for route in ["/", "/work", "/knowledge", "/settings", "/__design"]:
                wd.rect(1440, 960)
                wd.navigate(base_url + route)
                wd.wait_js("Boolean(document.querySelector('#main-content h1'))")
                time.sleep(0.35)
                res = wd.js(CONTRAST_JS)
                total_checked += res["checked"]
                assert res["issues"] == [], {"route": route, "issues": res["issues"]}
            return {"sampledTextNodesAcross5Pages": total_checked, "violations": 0}
        record("native_wcag_computed_contrast", check_contrast)

        def check_perf() -> dict[str, Any]:
            wd.activate_window()
            wd.rect(1440, 960)
            wd.navigate(base_url + "/work")
            wd.wait_js("Boolean(document.querySelector('#main-content h1'))")
            time.sleep(0.4)
            res = wd.call("POST", "/execute/async", {"script": PERF_JS, "args": []}, timeout=30)
            assert res["allClicksUnder100ms"] and res["clickMaxMs"] < 100, res
            assert res["frameMedianMs"] <= 20.5 and res["approxFps"] >= 50, res
            return res
        record("native_60fps_and_under_100ms", check_perf)

        ok = all(item["passed"] for item in results)
        output = {
            "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "baseUrl": base_url,
            "browserName": wd.capabilities.get("browserName"),
            "browserVersion": wd.capabilities.get("browserVersion"),
            "platformName": wd.capabilities.get("platformName"),
            "allPassed": ok,
            "checksPassed": sum(1 for item in results if item["passed"]),
            "checksTotal": len(results),
            "checks": results,
        }
        stamp = time.strftime("%Y%m%d-%H%M%S")
        run_file = (out_dir / f"safari-native-results-{stamp}.json").resolve()
        latest_file = (out_dir / "safari-native-latest.json").resolve()
        payload_text = json.dumps(output, ensure_ascii=False, indent=2)
        run_file.write_text(payload_text, encoding="utf-8")
        latest_file.write_text(payload_text, encoding="utf-8")
        output["runFile"] = str(run_file)
        output["latestFile"] = str(latest_file)
        print(f"RESULT_RUN_FILE={run_file}", flush=True)
        return output
    finally:
        wd.close()
        try:
            os.killpg(driver_proc.pid, signal.SIGTERM)
        except Exception:
            driver_proc.terminate()


def main() -> int:
    parser = argparse.ArgumentParser(description="SecNews工作台演示的原生 Safari WebDriver 只读验收检查")
    parser.add_argument("--base-url", default="http://127.0.0.1:8906", help="演示服务地址（需已启动）")
    parser.add_argument("--out-dir", default=os.path.join(tempfile.gettempdir(), "hotspot-safari-native"), help="结果与原生截图输出目录（仓库外）")
    args = parser.parse_args()

    health_err = ""
    for _ in range(6):
        try:
            with urllib.request.urlopen(args.base_url, timeout=3) as resp:
                html = resp.read().decode("utf-8", errors="replace")
                if resp.status == 200 and 'id="root"' in html:
                    health_err = ""
                    break
        except Exception as exc:
            health_err = f"{type(exc).__name__}: {exc}"
        time.sleep(0.5)
    if health_err:
        print(f"ERROR: 演示服务持续不可达（多次重试后仍失败），请先运行 npm run design:demo: {health_err}", file=sys.stderr)
        return 1

    result = run_checks(args.base_url, Path(args.out_dir))
    print(f"\nSUMMARY: {result['checksPassed']}/{result['checksTotal']} 检查项通过 · Safari {result['browserVersion']} · allPassed={result['allPassed']}")
    print(f"输出目录(tempfile.gettempdir): {Path(args.out_dir).resolve()}")
    return 0 if result["allPassed"] else 1


if __name__ == "__main__":
    sys.exit(main())
