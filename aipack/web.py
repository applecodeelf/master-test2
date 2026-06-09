from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os

from .__main__ import build_report, detect_mode


HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AIPack</title>
  <style>
    :root {
      --bg: #f5f7f8;
      --panel: #ffffff;
      --ink: #14201c;
      --muted: #63716c;
      --line: #dfe7e3;
      --accent: #0f766e;
      --accent-dark: #0a5e58;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--bg); color: var(--ink); }
    header { padding: 22px; border-bottom: 1px solid var(--line); background: #eef5f3; }
    h1 { margin: 0; font-size: 1.55rem; }
    header p { margin: 6px 0 0; color: var(--muted); }
    main { display: grid; grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.05fr); gap: 16px; padding: 16px; }
    section { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; }
    label { display: block; margin: 12px 0 8px; color: var(--muted); font-weight: 700; font-size: 0.9rem; }
    textarea, select, input[type=file] {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      color: var(--ink);
      font: inherit;
    }
    textarea { min-height: 360px; padding: 12px; line-height: 1.55; resize: vertical; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    select, input[type=file] { min-height: 42px; padding: 8px 10px; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .actions { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }
    button {
      min-height: 42px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      padding: 0 16px;
      font-weight: 750;
      cursor: pointer;
    }
    button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    button.primary:hover { background: var(--accent-dark); }
    pre {
      margin: 0;
      min-height: 520px;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 0.9rem;
      line-height: 1.55;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }
    .hint { color: var(--muted); font-size: 0.9rem; line-height: 1.55; }
    .status { margin-top: 10px; color: var(--muted); min-height: 22px; }
    @media (max-width: 880px) {
      main { grid-template-columns: 1fr; }
      .row { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <h1>AIPack</h1>
    <p>把文本、日志、文章或文件整理成 AI 能直接分析的上下文包。</p>
  </header>
  <main>
    <section>
      <div class="row">
        <div>
          <label for="mode">模式</label>
          <select id="mode">
            <option value="auto">auto 自动判断</option>
            <option value="text">text 普通文本</option>
            <option value="writing">writing 作文/文章</option>
            <option value="debug">debug 报错日志</option>
            <option value="code">code 代码片段</option>
            <option value="content">content 内容文案</option>
          </select>
        </div>
        <div>
          <label for="files">选择文本文件</label>
          <input id="files" type="file" multiple>
        </div>
      </div>
      <label for="input">内容</label>
      <textarea id="input" placeholder="粘贴作文、记事本、报错日志、代码片段、公众号文章等内容。"></textarea>
      <p class="hint">文件会在浏览器本地读取后追加到输入框，不会上传到外部服务；本工具只连接你手机本地的 AIPack 服务。</p>
      <div class="actions">
        <button class="primary" id="generate">生成上下文</button>
        <button id="clear">清空</button>
      </div>
      <div class="status" id="status"></div>
    </section>
    <section>
      <div class="actions" style="margin-top:0;margin-bottom:12px">
        <button id="copy">复制结果</button>
        <button id="download">下载 AI_CONTEXT.md</button>
      </div>
      <pre id="output">生成结果会显示在这里。</pre>
    </section>
  </main>
  <script>
    const input = document.querySelector("#input");
    const output = document.querySelector("#output");
    const statusBox = document.querySelector("#status");
    const mode = document.querySelector("#mode");
    const files = document.querySelector("#files");

    files.addEventListener("change", async () => {
      const blocks = [];
      for (const file of files.files) {
        const text = await file.text();
        blocks.push(`\\n\\n--- file: ${file.name} ---\\n${text}`);
      }
      input.value += blocks.join("");
      statusBox.textContent = `已读取 ${files.files.length} 个文件`;
    });

    document.querySelector("#generate").addEventListener("click", async () => {
      statusBox.textContent = "生成中...";
      const res = await fetch("/api/pack", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ mode: mode.value, content: input.value })
      });
      const data = await res.json();
      if (!res.ok) {
        statusBox.textContent = data.error || "生成失败";
        return;
      }
      output.textContent = data.report;
      statusBox.textContent = `已生成，长度 ${data.report.length} 字符`;
    });

    document.querySelector("#clear").addEventListener("click", () => {
      input.value = "";
      files.value = "";
      statusBox.textContent = "";
    });

    document.querySelector("#copy").addEventListener("click", async () => {
      await navigator.clipboard.writeText(output.textContent);
      statusBox.textContent = "结果已复制";
    });

    document.querySelector("#download").addEventListener("click", () => {
      const blob = new Blob([output.textContent], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "AI_CONTEXT.md";
      a.click();
      URL.revokeObjectURL(url);
    });
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        if self.path == "/" or self.path == "/index.html":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            return self.send_text(HTML, "text/html; charset=utf-8")
        return self.send_text("not found", "text/plain; charset=utf-8", 404)

    def do_POST(self):
        if self.path != "/api/pack":
            return self.send_json({"error": "not found"}, 404)

        length = int(self.headers.get("Content-Length", "0"))
        if length > 2 * 1024 * 1024:
            return self.send_json({"error": "request too large"}, 413)

        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return self.send_json({"error": "invalid json"}, 400)

        content = str(payload.get("content", "")).strip()
        requested_mode = str(payload.get("mode", "auto"))
        if not content:
            return self.send_json({"error": "content is empty"}, 400)

        mode = detect_mode(requested_mode, [], [content])
        report = build_report(
            mode=mode,
            inputs=["web-input"],
            files=[],
            inline_texts=[content],
            skipped=[],
            redact=True,
        )
        return self.send_json({"mode": mode, "report": report})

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


def main():
    host = os.environ.get("AIPACK_HOST", "127.0.0.1")
    port = int(os.environ.get("AIPACK_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"AIPack web running at http://{host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
