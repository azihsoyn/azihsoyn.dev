# インタビューで記事を書く

Claude Desktop のチャット（音声モードも使える）でインタビューを受け、その Q&A を Claude Code が記事にする。
受け渡しは手元のファイルだけで行い、外のサーバーは使わない。

```
Claude Code ──brief.md──▶ .interview/<slug>/ ◀──transcript-*.md── Claude Desktop のチャット
                                  ▲                                     │
                                  └──── scripts/interview-mcp.py ───────┘
```

- `.interview/` は Git に入れない（生の Q&A を公開リポジトリに残さないため）
- `scripts/interview-mcp.py` は Python の標準ライブラリだけで動く MCP サーバー。読み書きするのは `.interview/<slug>/` の中だけ

## 準備（一度だけ）

`~/Library/Application Support/Claude/claude_desktop_config.json` に登録し、Claude Desktop を再起動する。

```json
{
  "mcpServers": {
    "blog-interview": {
      "command": "/usr/bin/python3",
      "args": ["<blog のディレクトリ>/scripts/interview-mcp.py", "--root", "<blog のディレクトリ>"]
    }
  }
}
```

## 流れ

1. Claude Code で `.interview/<slug>/brief.md` を書く。1 行目が題、続けて聞きたいことの順番
2. Claude Desktop のチャットで「blog-interview で <slug> のインタビューを始めて」と頼む（入力欄の「＋」からプロンプト `interview` を選んでもよい）。音声モードで答えてよい
3. 「終わり」と言うと、チャット側が Q&A を `.interview/<slug>/transcript-<日時>.md` に保存する。音声モードのまま保存できない時は、音声を止めて文字で「保存して」と頼む
4. Claude Code に戻り、Q&A から `content/posts/<slug>/index.md` を書いてもらう。答えにないことは足さない
