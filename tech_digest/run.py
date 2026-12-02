from __future__ import annotations

import argparse
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from tech_digest.analyze import analyze, excerpt_analysis, llm_settings
from tech_digest.dingtalk import load_target, send_pdf
from tech_digest.pdf_report import render, shanghai_stamp
from tech_digest.rank import select
from tech_digest.sources import attach_body, collect, make_session

SHANGHAI = ZoneInfo("Asia/Shanghai")


def build(limit: int, allow_excerpt: bool) -> tuple[list, list, datetime]:
    generated = datetime.now(SHANGHAI)
    items, notes = collect(generated)
    chosen = select(items, generated, limit=limit)
    if not chosen:
        detail = "；".join(notes) or "没有来源返回"
        raise RuntimeError("过去 72 小时没有选出来源。" + detail)
    session = make_session()
    settings = llm_settings()
    if settings is None and not allow_excerpt:
        raise RuntimeError("缺少 LLM_API_KEY。分析要调用模型，默认用 DeepSeek 的 deepseek-flash。")
    for item in chosen:
        attach_body(session, item)
        if settings is None:
            item.analysis = excerpt_analysis(item)
        else:
            item.analysis = analyze(item, settings)
    return chosen, notes, generated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成科技日报 PDF，并发送到钉钉。")
    parser.add_argument("--output", default="digest.pdf")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只生成本地 PDF，不发钉钉。没有模型密钥时用正文摘录。",
    )
    args = parser.parse_args(argv)
    if args.limit < 1:
        print("limit 至少是 1", file=sys.stderr)
        return 2
    try:
        chosen, notes, generated = build(args.limit, allow_excerpt=args.dry_run)
        render(args.output, chosen, notes, generated)
        print(f"[digest] wrote {args.output}")
        for item in chosen:
            print(f"[digest] {item.heat:.0f} {item.source} {item.title}")
        if args.dry_run:
            return 0
        filename = f"科技日报-{generated.astimezone(SHANGHAI).strftime('%Y-%m-%d')}.pdf"
        send_pdf(args.output, filename, load_target())
        print(f"[digest] sent {filename} at {shanghai_stamp(generated)}")
    except Exception as exc:
        print(f"[digest] {exc}", file=sys.stderr)
        return 1
    return 0
