#!/usr/bin/env python3
"""記事のインタビューを Claude Desktop のチャットと Claude Code の間で受け渡す MCP サーバー。

Claude Desktop が起動し、標準入出力でやり取りする（ネットにはつながらない）。
読み書きするのは <root>/.interview/<slug>/ の中だけ。

  .interview/<slug>/brief.md            その記事で聞きたいこと（Claude Code が書く）
  .interview/<slug>/transcript-*.md     インタビューの Q&A（チャット側が保存する）

使い方は docs/interview.md を参照。
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

PROTOCOL_VERSION = "2025-06-18"
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_TRANSCRIPT = 500_000  # 文字

RULES = """\
あなたは技術ブログ azihsoyn.dev の記事を書くための聞き手です。書き手（azihsoyn）にインタビューし、記事の材料を集めます。

進め方:
- 日本語で、質問は必ず 1 つずつ。答えを聞くまで次に進まない
- 答えに面白いところがあれば、「なぜ」「具体的には」「何が意外だったか」と 1〜2 回掘り下げる
- 自分の意見や知識で答えを補わない。書き手が言ったことだけを集める
- 数字（スコア、順位、時刻など）や固有名詞（技術、ツール）は聞き返して確かめる
- 書き手が「終わり」と言ったら、全ての質問と答えを、話し言葉のまま省略せず Q&A の形にまとめ、save_transcript で保存する。保存できたら、そう伝える
"""


class ToolError(Exception):
    pass


def interview_dir(root: Path, slug: str) -> Path:
    if not isinstance(slug, str) or not SLUG.match(slug):
        raise ToolError("slug は英小文字・数字・ハイフンのみ（例: isucon15）")
    return root / ".interview" / slug


def list_interviews(root: Path, _args: dict) -> str:
    base = root / ".interview"
    slugs = sorted(p.name for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
    if not slugs:
        return "準備されたインタビューはまだありません。Claude Code で brief.md を作ってください。"
    lines = []
    for slug in slugs:
        d = base / slug
        saved = len(list(d.glob("transcript-*.md")))
        brief = d / "brief.md"
        title = brief.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip() if brief.is_file() else "（brief.md なし）"
        lines.append(f"- {slug}: {title}（保存済みの Q&A: {saved} 件）")
    return "\n".join(lines)


def get_brief(root: Path, args: dict) -> str:
    d = interview_dir(root, args.get("slug"))
    brief = d / "brief.md"
    if not brief.is_file():
        raise ToolError(f"{args.get('slug')} の brief.md がありません。list_interviews で確かめてください。")
    return f"{RULES}\n---\n\n{brief.read_text(encoding='utf-8')}"


def save_transcript(root: Path, args: dict) -> str:
    d = interview_dir(root, args.get("slug"))
    text = args.get("transcript")
    if not isinstance(text, str) or not text.strip():
        raise ToolError("transcript が空です。")
    if len(text) > MAX_TRANSCRIPT:
        raise ToolError(f"transcript が長すぎます（{MAX_TRANSCRIPT} 文字まで）。")
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"transcript-{datetime.now():%Y%m%d-%H%M%S}.md"
    # 前の保存を上書きしない
    with path.open("x", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")
    return f"保存しました: .interview/{d.name}/{path.name}"


SLUG_PROP = {"slug": {"type": "string", "description": "記事の slug（例: isucon15）"}}

TOOLS = {
    "list_interviews": (
        list_interviews,
        {
            "description": "準備されているインタビューの一覧（slug・題・保存済みの件数）を返す。",
            "inputSchema": {"type": "object", "properties": {}},
        },
    ),
    "get_brief": (
        get_brief,
        {
            "description": "インタビューの進め方と、その記事で聞きたいことを返す。インタビューを始める前に必ず読み、その通りに進める。",
            "inputSchema": {"type": "object", "properties": SLUG_PROP, "required": ["slug"]},
        },
    ),
    "save_transcript": (
        save_transcript,
        {
            "description": "インタビューの Q&A を保存する。書き手の答えは話し言葉のまま、省略も要約もしない。新しいファイルに保存し、前の保存は消さない。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    **SLUG_PROP,
                    "transcript": {"type": "string", "description": "Markdown の Q&A。各問を「**Q.** …」、答えを「**A.** …」で書く"},
                },
                "required": ["slug", "transcript"],
            },
        },
    ),
}

PROMPTS = {
    "interview": {
        "description": "記事のインタビューを始める",
        "arguments": [{"name": "slug", "description": "記事の slug（例: isucon15）", "required": True}],
    }
}


def handle(root: Path, msg: dict):
    method = msg.get("method")
    params = msg.get("params") or {}
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}, "prompts": {}},
            "serverInfo": {"name": "azihsoyn-blog-interview", "version": "0.1.0"},
            "instructions": "ブログ記事のインタビュー用。始める前に get_brief を読み、終わったら save_transcript で保存する。",
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": name, **spec} for name, (_, spec) in TOOLS.items()]}
    if method == "tools/call":
        name = params.get("name")
        if name not in TOOLS:
            raise LookupError(f"unknown tool: {name}")
        try:
            text = TOOLS[name][0](root, params.get("arguments") or {})
            return {"content": [{"type": "text", "text": text}]}
        except ToolError as e:
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}
    if method == "prompts/list":
        return {"prompts": [{"name": name, **spec} for name, spec in PROMPTS.items()]}
    if method == "prompts/get":
        slug = (params.get("arguments") or {}).get("slug", "")
        return {
            "description": PROMPTS["interview"]["description"],
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"get_brief で「{slug}」の brief を読み、その通りにインタビューを始めてください。最初の質問だけをしてください。",
                    },
                }
            ],
        }
    raise LookupError(f"method not found: {method}")


def main() -> None:
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "--root":
        sys.exit("usage: interview-mcp.py --root <blog のディレクトリ>")
    root = Path(args[1]).expanduser().resolve()

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "id" not in msg:  # 通知には返事をしない
            continue
        reply = {"jsonrpc": "2.0", "id": msg["id"]}
        try:
            reply["result"] = handle(root, msg)
        except LookupError as e:
            reply["error"] = {"code": -32601, "message": str(e)}
        except Exception as e:  # 想定外の失敗でもサーバーは止めない
            reply["error"] = {"code": -32603, "message": f"{type(e).__name__}: {e}"}
        sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
