from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path


DEFAULT_OUTPUT = "AI_CONTEXT.md"
DEFAULT_MAX_FILE_BYTES = 80 * 1024
DEFAULT_MAX_TOTAL_BYTES = 600 * 1024

IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "dist",
    "build",
    "target",
    "__pycache__",
    ".venv",
    "venv",
    ".idea",
    ".vscode",
}

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".markdown",
    ".log",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".env",
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".html",
    ".css",
    ".java",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".go",
    ".rs",
    ".sh",
    ".sql",
}


@dataclass
class CollectedFile:
    path: str
    size: int
    content: str
    truncated: bool


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="aipack",
        description="Turn text, logs, notes, or code folders into an AI-ready context pack.",
    )
    parser.add_argument("inputs", nargs="+", help="Files, folders, or inline text to package.")
    parser.add_argument("--mode", choices=["auto", "text", "writing", "debug", "code", "content"], default="auto")
    parser.add_argument("--out", default=DEFAULT_OUTPUT, help=f"Output markdown file. Default: {DEFAULT_OUTPUT}")
    parser.add_argument("--max-file-kb", type=int, default=DEFAULT_MAX_FILE_BYTES // 1024)
    parser.add_argument("--max-total-kb", type=int, default=DEFAULT_MAX_TOTAL_BYTES // 1024)
    parser.add_argument("--no-redact", action="store_true", help="Disable secret redaction.")
    args = parser.parse_args()

    max_file_bytes = max(1024, args.max_file_kb * 1024)
    max_total_bytes = max(1024, args.max_total_kb * 1024)
    files, inline_texts, skipped = collect_inputs(args.inputs, max_file_bytes, max_total_bytes)

    if not files and not inline_texts:
        print("No readable text content found.", file=sys.stderr)
        return 2

    mode = detect_mode(args.mode, files, inline_texts)
    report = build_report(
        mode=mode,
        inputs=args.inputs,
        files=files,
        inline_texts=inline_texts,
        skipped=skipped,
        redact=not args.no_redact,
    )

    output = Path(args.out)
    output.write_text(report, encoding="utf-8")
    print(f"wrote {output}")
    return 0


def collect_inputs(raw_inputs: list[str], max_file_bytes: int, max_total_bytes: int):
    files: list[CollectedFile] = []
    inline_texts: list[str] = []
    skipped: list[str] = []
    total = 0

    for raw in raw_inputs:
        path = Path(raw)
        if path.exists():
            if path.is_dir():
                for item in walk_text_files(path):
                    if total >= max_total_bytes:
                        skipped.append(f"{item}: skipped because total limit was reached")
                        continue
                    collected = read_text_file(item, path, max_file_bytes)
                    if collected:
                        files.append(collected)
                        total += len(collected.content.encode("utf-8"))
                    else:
                        skipped.append(f"{item}: skipped because it is not readable text")
            else:
                collected = read_text_file(path, path.parent, max_file_bytes)
                if collected:
                    files.append(collected)
                    total += len(collected.content.encode("utf-8"))
                else:
                    skipped.append(f"{path}: skipped because it is not readable text")
        else:
            inline_texts.append(raw)

    return files, inline_texts, skipped


def walk_text_files(root: Path):
    for current_root, dirs, names in os.walk(root):
        dirs[:] = [name for name in dirs if name not in IGNORE_DIRS and not name.startswith(".cache")]
        for name in sorted(names):
            path = Path(current_root) / name
            if looks_text_path(path):
                yield path


def looks_text_path(path: Path) -> bool:
    if path.name in {"README", "LICENSE", "Dockerfile", "Makefile"}:
        return True
    return path.suffix.lower() in TEXT_EXTENSIONS


def read_text_file(path: Path, base: Path, max_file_bytes: int):
    try:
        data = path.read_bytes()
    except OSError:
        return None

    truncated = len(data) > max_file_bytes
    data = data[:max_file_bytes]

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("gb18030")
        except UnicodeDecodeError:
            return None

    rel = safe_relative(path, base)
    return CollectedFile(path=rel, size=path.stat().st_size, content=text, truncated=truncated)


def safe_relative(path: Path, base: Path) -> str:
    try:
        return str(path.relative_to(base))
    except ValueError:
        return str(path)


def detect_mode(requested: str, files: list[CollectedFile], inline_texts: list[str]) -> str:
    if requested != "auto":
        return requested

    joined = "\n".join([item.content[:3000] for item in files] + inline_texts)
    lower_paths = " ".join(item.path.lower() for item in files)
    lower_text = joined.lower()

    if any(marker in lower_paths for marker in ["package.json", "pyproject.toml", "requirements.txt", "cargo.toml"]):
        return "code"
    if re.search(r"(traceback|exception|error:|fatal:|failed|stack trace)", lower_text):
        return "debug"
    if re.search(r"(公众号|小红书|标题|读者|爆款|文案|文章)", joined):
        return "content"
    if len(joined) > 300 and re.search(r"[。！？]\s*$", joined.strip()):
        return "writing"
    return "text"


def build_report(
    mode: str,
    inputs: list[str],
    files: list[CollectedFile],
    inline_texts: list[str],
    skipped: list[str],
    redact: bool,
) -> str:
    content_blocks = []
    for index, text in enumerate(inline_texts, start=1):
        content_blocks.append(("inline-" + str(index), text, False))
    for item in files:
        content_blocks.append((item.path, item.content, item.truncated))

    combined_text = "\n\n".join(text for _name, text, _truncated in content_blocks)
    if redact:
        combined_text = redact_secrets(combined_text)

    title = mode_title(mode)
    lines = [
        f"# {title}",
        "",
        "## Summary",
        "",
        f"- Mode: `{mode}`",
        f"- Inputs: {', '.join(f'`{item}`' for item in inputs)}",
        f"- Files included: {len(files)}",
        f"- Inline text blocks: {len(inline_texts)}",
        f"- Approx characters: {len(combined_text)}",
        "",
        "## What To Ask AI",
        "",
        prompt_for_mode(mode, combined_text),
        "",
        "## Signals",
        "",
        *signals_for_text(combined_text, mode),
        "",
        "## Included Content",
        "",
    ]

    for name, text, truncated in content_blocks:
        text = redact_secrets(text) if redact else text
        lines.extend([
            f"### {name}",
            "",
            f"- Size: {len(text)} characters",
            f"- Truncated: {'yes' if truncated else 'no'}",
            "",
            "```text",
            text.strip(),
            "```",
            "",
        ])

    if skipped:
        lines.extend(["## Skipped", ""])
        lines.extend(f"- {item}" for item in skipped)
        lines.append("")

    lines.extend([
        "## Notes For AI",
        "",
        "- Prefer concrete findings over generic advice.",
        "- If information is missing, list the smallest set of extra details needed.",
        "- Preserve the user's original intent and avoid inventing facts.",
        "- For long content, work from the included excerpts and call out uncertainty.",
    ])

    return "\n".join(lines).rstrip() + "\n"


def mode_title(mode: str) -> str:
    return {
        "text": "AI Text Context Pack",
        "writing": "AI Writing Review Pack",
        "debug": "AI Debug Context Pack",
        "code": "AI Code Context Pack",
        "content": "AI Content Review Pack",
    }.get(mode, "AI Context Pack")


def prompt_for_mode(mode: str, text: str = "") -> str:
    if looks_chinese(text):
        prompts = {
            "text": "请分析下面的内容，概括重点，指出不清楚或逻辑不足的地方，并给出具体下一步建议。",
            "writing": "请从结构、表达、逻辑、语病、语气和读者感受几个方面审阅这篇文字。先指出具体问题，再给修改建议。",
            "debug": "请根据下面的报错和上下文排查问题。按可能性排序列出原因，并给出最小验证命令或修改建议。",
            "code": "请理解下面的代码上下文，指出项目结构、潜在风险、可能 bug，以及完成用户目标的最小安全改法。",
            "content": "请审阅下面的内容，分析受众、标题/开头吸引力、AI 味、逻辑薄弱点，并给出可执行的优化建议。",
        }
    else:
        prompts = {
            "text": "Please analyze the included text, summarize the key points, identify gaps or contradictions, and suggest concrete next steps.",
            "writing": "Please review this writing for structure, clarity, logic, grammar, tone, and audience fit. Give specific edits before rewriting anything.",
            "debug": "Please diagnose the error from the logs and context. Identify the most likely root causes, rank them, and give minimal commands or code changes to verify.",
            "code": "Please understand this code context, identify the project structure, risks, likely bugs, and the smallest safe implementation path for the user's request.",
            "content": "Please review this content for audience fit, headline strength, AI-sounding phrases, weak logic, and practical improvements. Keep the author's intent.",
        }
    return f"> {prompts.get(mode, prompts['text'])}"


def signals_for_text(text: str, mode: str) -> list[str]:
    lines = []
    words = re.findall(r"\w+", text)
    chinese_chars = re.findall(r"[\u4e00-\u9fff]", text)
    lines.append(f"- Word-like tokens: {len(words)}")
    if chinese_chars:
        lines.append(f"- Chinese characters: {len(chinese_chars)}")
    lines.append(f"- Lines: {len(text.splitlines())}")
    if len(text.strip()) < 50:
        lines.append("- Short content warning: the input is very short, so AI can only give limited analysis unless more context is provided.")

    if mode in {"writing", "content"}:
        cliches = count_matches(text, [r"首先", r"其次", r"最后", r"总之", r"综上所述", r"值得注意的是"])
        lines.append(f"- Common template phrases: {cliches}")

    if mode == "debug":
        errors = count_matches(text.lower(), [r"error", r"exception", r"traceback", r"failed", r"fatal"])
        lines.append(f"- Error markers: {errors}")

    if mode == "code":
        code_markers = count_matches(text, [r"function ", r"def ", r"class ", r"import ", r"#include", r"package.json"])
        lines.append(f"- Code markers: {code_markers}")

    return lines


def looks_chinese(text: str) -> bool:
    chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    return chinese_chars >= 4


def count_matches(text: str, patterns: list[str]) -> int:
    return sum(len(re.findall(pattern, text)) for pattern in patterns)


def redact_secrets(text: str) -> str:
    patterns = [
        (r"sk-[A-Za-z0-9_\-]{16,}", "sk-***REDACTED***"),
        (r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[^'\"\s]+", r"\1=***REDACTED***"),
        (r"(?i)(authorization:\s*bearer\s+)[A-Za-z0-9._\-]+", r"\1***REDACTED***"),
        (r"(?i)(appid|appsecret)\s*[:=]\s*['\"]?[^'\"\s]+", r"\1=***REDACTED***"),
    ]
    output = text
    for pattern, repl in patterns:
        output = re.sub(pattern, repl, output)
    return output


if __name__ == "__main__":
    raise SystemExit(main())
