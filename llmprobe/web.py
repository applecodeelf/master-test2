from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import os
import time


HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>LLMProbe</title>
  <style>
    :root {
      --bg: #f4f7f8;
      --panel: #ffffff;
      --ink: #17201d;
      --muted: #65736e;
      --line: #dfe7e3;
      --accent: #0f766e;
      --accent-dark: #0b5f59;
      --bad: #b91c1c;
      --good: #047857;
      --warn: #b45309;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; background: var(--bg); color: var(--ink); }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 20px;
      background: #eef5f3;
      border-bottom: 1px solid var(--line);
    }
    h1, h2, h3, p { margin: 0; }
    header p { margin-top: 5px; color: var(--muted); }
    main { padding: 16px; display: grid; gap: 16px; }
    .panel, .card {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
    }
    .form-grid {
      display: grid;
      grid-template-columns: 1fr 1.4fr 1.2fr 1fr;
      gap: 10px;
      align-items: end;
    }
    label { display: block; color: var(--muted); font-size: 0.88rem; font-weight: 750; margin-bottom: 7px; }
    input, textarea {
      width: 100%;
      min-height: 42px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 9px 11px;
      background: #fff;
      color: var(--ink);
      font: inherit;
    }
    textarea {
      min-height: 118px;
      resize: vertical;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.9rem;
    }
    button {
      min-height: 40px;
      border-radius: 8px;
      border: 1px solid var(--line);
      background: #fff;
      padding: 0 13px;
      color: var(--ink);
      font: inherit;
      font-weight: 750;
      cursor: pointer;
    }
    button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    button.primary:hover { background: var(--accent-dark); }
    button.danger { color: var(--bad); }
    .cards {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
      gap: 14px;
    }
    .card h3 {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-size: 1.05rem;
    }
    .badge {
      border-radius: 999px;
      padding: 4px 8px;
      font-size: 0.78rem;
      background: #edf2f0;
      color: var(--muted);
      white-space: nowrap;
    }
    .badge.ok { background: #ecfdf5; color: var(--good); }
    .badge.fail { background: #fef2f2; color: var(--bad); }
    .meta { margin-top: 10px; color: var(--muted); font-size: 0.92rem; word-break: break-all; }
    .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
    .result {
      margin-top: 12px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #f9fbfa;
      padding: 12px;
      min-height: 90px;
      max-height: 260px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.86rem;
      line-height: 1.5;
    }
    .summary {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 10px;
    }
    .metric {
      background: #f9fbfa;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
    }
    .metric strong { display: block; font-size: 1.25rem; }
    .metric span { color: var(--muted); font-size: 0.86rem; }
    @media (max-width: 920px) {
      header { align-items: stretch; flex-direction: column; }
      .form-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>LLMProbe</h1>
      <p>OpenAI-compatible API 监控、模型列表查询、延迟测试和一键复制。</p>
    </div>
    <button id="exportAll">复制全部配置</button>
  </header>

  <main>
    <section class="panel">
      <h2>添加 API</h2>
      <div class="form-grid">
        <div>
          <label for="name">名称</label>
          <input id="name" placeholder="ai.0n.pub">
        </div>
        <div>
          <label for="baseUrl">Base URL</label>
          <input id="baseUrl" placeholder="https://example.com/v1">
        </div>
        <div>
          <label for="apiKey">API Key</label>
          <input id="apiKey" placeholder="sk-..." type="password">
        </div>
        <div>
          <label for="model">默认模型</label>
          <input id="model" placeholder="gpt-5.5">
        </div>
      </div>
      <div class="actions">
        <button class="primary" id="addEndpoint">添加/更新</button>
        <button id="clearForm">清空表单</button>
      </div>
    </section>

    <section class="summary" id="summary"></section>
    <section class="cards" id="cards"></section>
  </main>

  <script>
    const storeKey = "llmprobe:endpoints";
    const cards = document.querySelector("#cards");
    const summary = document.querySelector("#summary");
    const fields = {
      name: document.querySelector("#name"),
      baseUrl: document.querySelector("#baseUrl"),
      apiKey: document.querySelector("#apiKey"),
      model: document.querySelector("#model")
    };

    let endpoints = load();

    function load() {
      try { return JSON.parse(localStorage.getItem(storeKey) || "[]"); }
      catch { return []; }
    }

    function save() {
      localStorage.setItem(storeKey, JSON.stringify(endpoints));
    }

    function normalizeBaseUrl(value) {
      return value.trim().replace(/\\/$/, "");
    }

    function maskKey(key) {
      if (!key) return "未填写";
      if (key.length <= 10) return "***";
      return `${key.slice(0, 4)}...${key.slice(-4)}`;
    }

    function render() {
      summary.innerHTML = [
        metric("API 数量", endpoints.length),
        metric("可用接口", endpoints.filter(item => item.lastOk).length),
        metric("最近最快", fastestText()),
      ].join("");

      cards.innerHTML = endpoints.map((item, index) => `
        <article class="card">
          <h3>
            ${escapeHtml(item.name || item.baseUrl)}
            <span class="badge ${item.lastOk === true ? "ok" : item.lastOk === false ? "fail" : ""}">
              ${item.lastOk === true ? "ok" : item.lastOk === false ? "fail" : "untested"}
            </span>
          </h3>
          <div class="meta">Base: ${escapeHtml(item.baseUrl)}</div>
          <div class="meta">Key: ${escapeHtml(maskKey(item.apiKey))}</div>
          <div class="meta">Model: <input data-model="${index}" value="${escapeAttr(item.model || "")}" placeholder="gpt-5.5"></div>
          <div class="meta">Latency: ${item.lastLatencyMs ? item.lastLatencyMs + " ms" : "-"}</div>
          <div class="actions">
            <button onclick="queryModels(${index})">查询 models</button>
            <button onclick="pingModel(${index})">Ping</button>
            <button onclick="copyConfig(${index})">复制配置</button>
            <button onclick="copyModels(${index})">复制 models</button>
            <button onclick="editEndpoint(${index})">编辑</button>
            <button class="danger" onclick="removeEndpoint(${index})">删除</button>
          </div>
          <div class="result" id="result-${index}">${escapeHtml(item.lastResult || "暂无结果")}</div>
        </article>
      `).join("");

      document.querySelectorAll("[data-model]").forEach(input => {
        input.addEventListener("change", () => {
          endpoints[Number(input.dataset.model)].model = input.value.trim();
          save();
        });
      });
    }

    function metric(label, value) {
      return `<div class="metric"><strong>${escapeHtml(String(value))}</strong><span>${label}</span></div>`;
    }

    function fastestText() {
      const tested = endpoints.filter(item => item.lastLatencyMs);
      if (!tested.length) return "-";
      tested.sort((a, b) => a.lastLatencyMs - b.lastLatencyMs);
      return `${tested[0].name || tested[0].baseUrl} · ${tested[0].lastLatencyMs}ms`;
    }

    document.querySelector("#addEndpoint").addEventListener("click", () => {
      const endpoint = {
        name: fields.name.value.trim(),
        baseUrl: normalizeBaseUrl(fields.baseUrl.value),
        apiKey: fields.apiKey.value.trim(),
        model: fields.model.value.trim(),
        lastOk: null,
        lastResult: "",
        models: []
      };
      if (!endpoint.baseUrl) return alert("Base URL 不能为空");
      const existing = endpoints.findIndex(item => item.baseUrl === endpoint.baseUrl);
      if (existing >= 0) endpoints[existing] = { ...endpoints[existing], ...endpoint };
      else endpoints.push(endpoint);
      save();
      clearForm();
      render();
    });

    document.querySelector("#clearForm").addEventListener("click", clearForm);
    document.querySelector("#exportAll").addEventListener("click", async () => {
      const safe = endpoints.map(({ apiKey, ...rest }) => ({ ...rest, apiKey: maskKey(apiKey) }));
      await navigator.clipboard.writeText(JSON.stringify(safe, null, 2));
    });

    function clearForm() {
      Object.values(fields).forEach(field => field.value = "");
    }

    async function queryModels(index) {
      const item = endpoints[index];
      setResult(index, "查询中...");
      const data = await post("/api/models", item);
      item.lastOk = data.ok;
      item.lastLatencyMs = data.latencyMs || null;
      item.models = data.models || [];
      item.lastResult = data.ok
        ? `models: ${data.models.length}\\nlatency: ${data.latencyMs}ms\\n\\n${data.models.join("\\n")}`
        : `failed\\nstatus: ${data.status || "-"}\\nerror: ${data.error || data.body || "unknown"}`;
      save();
      render();
    }

    async function pingModel(index) {
      const item = endpoints[index];
      if (!item.model) return alert("请先填写模型名");
      setResult(index, "Ping 中...");
      const data = await post("/api/ping", item);
      item.lastOk = data.ok;
      item.lastLatencyMs = data.latencyMs || null;
      item.lastResult = data.ok
        ? `ok\\nmodel: ${data.model || item.model}\\nlatency: ${data.latencyMs}ms\\nreply: ${data.reply || ""}`
        : `failed\\nstatus: ${data.status || "-"}\\nerror: ${data.error || data.body || "unknown"}`;
      save();
      render();
    }

    async function post(path, item) {
      const res = await fetch(path, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          baseUrl: item.baseUrl,
          apiKey: item.apiKey,
          model: item.model
        })
      });
      return res.json();
    }

    function setResult(index, value) {
      const box = document.querySelector(`#result-${index}`);
      if (box) box.textContent = value;
    }

    async function copyConfig(index) {
      const item = endpoints[index];
      const text = [
        `baseURL: ${item.baseUrl}`,
        `model: ${item.model || ""}`,
        `models: ${(item.models || []).length}`
      ].join("\\n");
      await navigator.clipboard.writeText(text);
    }

    async function copyModels(index) {
      await navigator.clipboard.writeText((endpoints[index].models || []).join("\\n"));
    }

    function editEndpoint(index) {
      const item = endpoints[index];
      fields.name.value = item.name || "";
      fields.baseUrl.value = item.baseUrl || "";
      fields.apiKey.value = item.apiKey || "";
      fields.model.value = item.model || "";
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function removeEndpoint(index) {
      endpoints.splice(index, 1);
      save();
      render();
    }

    function escapeHtml(value) {
      return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#039;");
    }

    function escapeAttr(value) {
      return escapeHtml(value).replaceAll("`", "&#096;");
    }

    render();
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        if self.path in {"/", "/index.html"}:
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self):
        if self.path in {"/", "/index.html"}:
            return self.send_text(HTML, "text/html; charset=utf-8")
        return self.send_text("not found", "text/plain; charset=utf-8", 404)

    def do_POST(self):
        if self.path == "/api/models":
            return self.handle_models()
        if self.path == "/api/ping":
            return self.handle_ping()
        return self.send_json({"ok": False, "error": "not found"}, 404)

    def handle_models(self):
        payload = self.read_json()
        base_url, api_key = require_base(payload)
        if not base_url:
            return self.send_json({"ok": False, "error": "baseUrl is required"}, 400)

        started = time.monotonic()
        result = request_json(
            "GET",
            f"{base_url}/models",
            api_key=api_key,
        )
        result["latencyMs"] = round((time.monotonic() - started) * 1000)
        if result["ok"]:
            result["models"] = extract_models(result.get("json"))
        return self.send_json(result, 200 if result["ok"] else 502)

    def handle_ping(self):
        payload = self.read_json()
        base_url, api_key = require_base(payload)
        model = str(payload.get("model", "")).strip()
        if not base_url:
            return self.send_json({"ok": False, "error": "baseUrl is required"}, 400)
        if not model:
            return self.send_json({"ok": False, "error": "model is required"}, 400)

        body = {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with exactly: ok"}],
            "temperature": 0,
            "max_tokens": 5,
        }
        started = time.monotonic()
        result = request_json(
            "POST",
            f"{base_url}/chat/completions",
            api_key=api_key,
            body=body,
        )
        result["latencyMs"] = round((time.monotonic() - started) * 1000)
        if result["ok"]:
            result["reply"] = extract_reply(result.get("json"))
            result["model"] = result.get("json", {}).get("model", model)
        return self.send_json(result, 200 if result["ok"] else 502)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1024 * 1024:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def send_text(self, text, content_type, status=200):
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


def require_base(payload):
    base_url = str(payload.get("baseUrl", "")).strip().rstrip("/")
    api_key = str(payload.get("apiKey", "")).strip()
    return base_url, api_key


def request_json(method, url, api_key="", body=None):
    headers = {
        "accept": "application/json",
        "user-agent": "Mozilla/5.0 (Linux; Android 14; Termux) AppleWebKit/537.36 LLMProbe/0.1",
    }
    data = None
    if api_key:
        headers["authorization"] = f"Bearer {api_key}"
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["content-type"] = "application/json"

    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=25) as response:
            text = response.read().decode("utf-8", "replace")
            return parse_response(True, response.status, text)
    except HTTPError as error:
        text = error.read().decode("utf-8", "replace")
        return parse_response(False, error.code, text)
    except URLError as error:
        return {"ok": False, "error": str(error.reason)}
    except TimeoutError:
        return {"ok": False, "error": "timeout"}
    except Exception as error:
        return {"ok": False, "error": str(error)}


def parse_response(ok, status, text):
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None
    result = {"ok": ok, "status": status}
    if parsed is not None:
        result["json"] = parsed
        if not ok:
            result["error"] = extract_error(parsed)
    else:
        result["body"] = text[:2000]
    return result


def extract_models(payload):
    if not isinstance(payload, dict):
        return []
    data = payload.get("data")
    if not isinstance(data, list):
        return []
    models = []
    for item in data:
        if isinstance(item, dict) and item.get("id"):
            models.append(str(item["id"]))
    return sorted(set(models))


def extract_reply(payload):
    try:
        return payload["choices"][0]["message"]["content"]
    except Exception:
        return ""


def extract_error(payload):
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return error.get("message") or json.dumps(error, ensure_ascii=False)
        if payload.get("message"):
            return payload["message"]
    return json.dumps(payload, ensure_ascii=False)[:2000]


def main():
    host = os.environ.get("LLMPROBE_HOST", "127.0.0.1")
    port = int(os.environ.get("LLMPROBE_PORT", "8788"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"LLMProbe running at http://{host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
