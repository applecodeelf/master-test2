# AIPack

Turn any text, note, log, article, or code folder into an AI-ready context pack.

中文定位：

```text
把任何文本、文件、日志或代码项目整理成 AI 能直接分析的上下文包。
```

第一版不需要 API Key。它只在本地读取、脱敏、截断和整理内容，然后生成 `AI_CONTEXT.md`。

## Why

AI can analyze content, but users often do not know what to paste:

- too much content wastes tokens
- too little content misses important context
- logs and code often contain secrets
- different tasks need different prompts

AIPack turns messy input into a structured package that can be pasted into ChatGPT, Claude, Codex, Cursor, Gemini, Kimi, Qwen, or DeepSeek.

## Features

- Works with plain text, notes, logs, articles, and code folders
- Auto mode detection: `text`, `writing`, `debug`, `code`, `content`
- Secret redaction for API keys, tokens, passwords, and authorization headers
- Size limits for large files and large folders
- Ignores common heavy folders such as `.git`, `node_modules`, `dist`, `build`
- Generates task-specific prompts for AI assistants
- Zero dependency Python CLI

## Usage

Run from this folder:

```sh
python -m aipack examples/essay.txt
```

## Web UI

Start the local web version:

```sh
python -m aipack.web
```

Open on the same phone:

```text
http://127.0.0.1:8765
```

The web UI supports:

- paste text
- select local text files
- choose analysis mode
- generate context
- copy result
- download `AI_CONTEXT.md`

Debug log:

```sh
python -m aipack examples/error.log --mode debug
```

Code folder:

```sh
python -m aipack . --mode code
```

Inline text:

```sh
python -m aipack "这是一段需要 AI 分析的内容"
```

Custom output:

```sh
python -m aipack examples/essay.txt --out essay-context.md
```

## Modes

```text
auto     detect the best mode
text     general text analysis
writing  essay or writing review
debug    error log and troubleshooting
code     code project context
content  article, post, or marketing content review
```

## Roadmap

- `--ai` optional model call with OpenAI-compatible API
- chunking for very large files
- HTML web UI for phone browsers
- export presets for ChatGPT, Claude, Codex, Cursor
- Markdown and PDF text extraction
- local history of generated context packs
