#!/usr/bin/env python3
"""Cloud- and local-portable mobile HTML site builder for stockana (pure Python stdlib).

Scans output/review, output/qlib, output/stocks, output/macro_scout/reports and writes:
  - docs/<category>/<slug>.html
  - docs/index.html
  - docs/.nojekyll
"""
import argparse
import html
import re
from pathlib import Path

BASE_URL = "https://guangfu7540-arch.github.io/stockana"
REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"

CATEGORY_META = {
    "review": {"label": "收盘复盘", "color": "#2563eb", "bg": "#eff6ff"},
    "pick": {"label": "收盘选股", "color": "#059669", "bg": "#ecfdf5"},
    "stock": {"label": "个股分析", "color": "#7c3aed", "bg": "#f5f3ff"},
    "macro": {"label": "景气侦查", "color": "#d97706", "bg": "#fffbeb"},
    "brief": {"label": "早间热点", "color": "#db2777", "bg": "#fdf2f8"},
}

COMMON_CSS = """
:root {
  --bg: #f8fafc; --card: #ffffff; --text: #0f172a;
  --muted: #64748b; --border: #e2e8f0; --accent: #2563eb; --code-bg: #f1f5f9;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0b1120; --card: #111827; --text: #f1f5f9;
    --muted: #94a3b8; --border: #1e293b; --accent: #60a5fa; --code-bg: #1e293b;
  }
}
* { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", "Noto Sans SC", sans-serif;
  font-size: 16px; line-height: 1.7; -webkit-font-smoothing: antialiased;
}
.topbar {
  position: sticky; top: 0; z-index: 20;
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 16px;
  background: color-mix(in srgb, var(--card) 92%, transparent);
  backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
}
.topbar a { color: var(--accent); text-decoration: none; font-weight: 600; font-size: 15px; }
.container { max-width: 760px; margin: 0 auto; padding: 16px 14px 48px; }
.article {
  background: var(--card); border: 1px solid var(--border);
  border-radius: 14px; padding: 20px 16px; box-shadow: 0 1px 2px rgba(0,0,0,.04);
}
.meta-row { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
.date-tag { color: var(--muted); font-size: 13px; }
h1 { font-size: 22px; line-height: 1.35; margin: 4px 0 14px; letter-spacing: -0.01em; }
h2 { font-size: 18px; line-height: 1.4; margin: 22px 0 10px; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
h3 { font-size: 16px; line-height: 1.4; margin: 16px 0 8px; }
p { margin: 8px 0; }
ul, ol { margin: 8px 0; padding-left: 20px; }
li { margin: 5px 0; }
blockquote {
  margin: 12px 0; padding: 10px 12px; border-left: 3px solid var(--accent);
  background: var(--code-bg); border-radius: 0 8px 8px 0; color: var(--muted); font-size: 14px;
}
code { background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: .9em; font-family: ui-monospace, Menlo, monospace; }
.table-wrap { width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; margin: 12px 0; border: 1px solid var(--border); border-radius: 10px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; min-width: 420px; }
th, td { padding: 9px 10px; text-align: left; border-bottom: 1px solid var(--border); vertical-align: top; }
th { background: var(--code-bg); font-weight: 600; white-space: nowrap; }
tr:last-child td { border-bottom: none; }
hr { border: none; border-top: 1px solid var(--border); margin: 18px 0; }
.footer-note { margin-top: 18px; text-align: center; color: var(--muted); font-size: 12px; }
.tabs { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; margin-bottom: 12px; }
.tab-btn {
  border: 1px solid var(--border); background: var(--card); color: var(--text);
  padding: 6px 14px; border-radius: 999px; font-size: 14px; font-weight: 500; cursor: pointer; white-space: nowrap;
}
.tab-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
.card-list { display: flex; flex-direction: column; gap: 10px; }
.item-card { display: block; text-decoration: none; color: inherit; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
.item-title { font-size: 16px; font-weight: 600; margin: 4px 0; }
.item-snippet { font-size: 13px; color: var(--muted); margin: 0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
"""


def inline_md(text: str) -> str:
    s = html.escape(text)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def md_to_html(md_text: str) -> str:
    lines = md_text.splitlines()
    out = []
    i = 0
    in_ul = False
    in_ol = False

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    while i < len(lines):
        stripped = lines[i].rstrip().strip()
        if not stripped:
            close_lists()
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:\-\|]+\|\s*$", lines[i + 1]):
            close_lists()
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append('<div class="table-wrap"><table><thead><tr>')
            for c in headers:
                out.append(f"<th>{inline_md(c)}</th>")
            out.append("</tr></thead><tbody>")
            for row in rows:
                out.append("<tr>")
                for idx in range(len(headers)):
                    out.append(f"<td>{inline_md(row[idx] if idx < len(row) else '')}</td>")
                out.append("</tr>")
            out.append("</tbody></table></div>")
            continue

        if stripped.startswith("# "):
            close_lists()
            out.append(f"<h1>{inline_md(stripped[2:])}</h1>")
        elif stripped.startswith("## "):
            close_lists()
            out.append(f"<h2>{inline_md(stripped[3:])}</h2>")
        elif stripped.startswith("### "):
            close_lists()
            out.append(f"<h3>{inline_md(stripped[4:])}</h3>")
        elif stripped.startswith("> "):
            close_lists()
            qs = [stripped[2:]]
            i += 1
            while i < len(lines) and lines[i].strip().startswith("> "):
                qs.append(lines[i].strip()[2:])
                i += 1
            out.append("<blockquote>" + "<br>".join(inline_md(q) for q in qs) + "</blockquote>")
            continue
        elif stripped == "---":
            close_lists()
            out.append("<hr>")
        elif re.match(r"^[-*]\s+", stripped):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            txt = re.sub(r"^[-*]\s+", "", stripped)
            out.append(f"<li>{inline_md(txt)}</li>")
        elif re.match(r"^\d+\.\s+", stripped):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            txt = re.sub(r"^\d+\.\s+", "", stripped)
            out.append(f"<li>{inline_md(txt)}</li>")
        else:
            close_lists()
            out.append(f"<p>{inline_md(stripped)}</p>")
        i += 1

    close_lists()
    return "\n".join(out)


def extract_title_and_snippet(md_text: str, fallback: str):
    title = fallback
    snippet = ""
    for line in md_text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("# ") and title == fallback:
            title = s[2:].strip()
            continue
        if not s.startswith(("#", "|", ">", "---")):
            clean = re.sub(r"[*_`]", "", re.sub(r"^[-*]\s+", "", s))
            if len(clean) >= 8:
                snippet = clean[:120]
                break
    return title, snippet


def extract_date(text: str) -> str:
    m = re.search(r"(20\d{2})-(\d{2})-(\d{2})", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(20\d{2})(\d{2})(\d{2})", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return "0000-00-00"


def collect_sources():
    items = []
    for p in sorted((REPO_ROOT / "output" / "review").glob("*/review.md")):
        d = extract_date(p.parent.name)
        items.append({"category": "review", "date": d, "slug": d, "src": p})
    if (REPO_ROOT / "output" / "qlib").is_dir():
        for p in sorted((REPO_ROOT / "output" / "qlib").glob("*.md")):
            items.append({"category": "pick", "date": extract_date(p.name), "slug": p.stem, "src": p})
    if (REPO_ROOT / "output" / "stocks").is_dir():
        for p in sorted((REPO_ROOT / "output" / "stocks").glob("*.md")):
            items.append({"category": "stock", "date": extract_date(p.name), "slug": p.stem, "src": p})
    if (REPO_ROOT / "output" / "macro_scout" / "reports").is_dir():
        for p in sorted((REPO_ROOT / "output" / "macro_scout" / "reports").glob("*.md")):
            items.append({"category": "macro", "date": extract_date(p.name), "slug": p.stem, "src": p})
    if (REPO_ROOT / "output" / "brief").is_dir():
        for p in sorted((REPO_ROOT / "output" / "brief").glob("*/brief.md")):
            d = extract_date(p.parent.name)
            items.append({"category": "brief", "date": d, "slug": d, "src": p})
    return items


def render_page(item: dict) -> dict:
    md_text = item["src"].read_text(encoding="utf-8", errors="replace")
    meta = CATEGORY_META[item["category"]]
    title, snippet = extract_title_and_snippet(md_text, f"{meta['label']} {item['date']}")
    body_html = md_to_html(md_text)

    out_rel = f"{item['category']}/{item['slug']}.html"
    out_path = DOCS_DIR / out_rel
    out_path.parent.mkdir(parents=True, exist_ok=True)
    page_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(title)}</title>
<style>{COMMON_CSS}</style>
</head>
<body>
<header class="topbar">
  <a href="../index.html">← 全部报告</a>
  <span class="date-tag">{html.escape(meta['label'])} · {html.escape(item['date'])}</span>
</header>
<main class="container">
  <article class="article">
    <div class="meta-row">
      <span class="badge" style="color:{meta['color']};background:{meta['bg']};">{html.escape(meta['label'])}</span>
      <span class="date-tag">{html.escape(item['date'])}</span>
    </div>
    {body_html}
  </article>
  <div class="footer-note">Stockana 移动端投研看板 · 仅供研究备忘，不构成投资建议</div>
</main>
</body>
</html>
"""
    out_path.write_text(page_html, encoding="utf-8")
    return {**item, "title": title, "snippet": snippet, "rel_url": out_rel, "full_url": f"{BASE_URL}/{out_rel}"}


def render_index(rendered) -> None:
    rendered_sorted = sorted(rendered, key=lambda x: (x["date"], x["slug"]), reverse=True)
    cards = []
    for it in rendered_sorted:
        meta = CATEGORY_META[it["category"]]
        cards.append(
            f'<a class="item-card" data-cat="{it["category"]}" href="{html.escape(it["rel_url"])}">'
            f'<div class="meta-row">'
            f'<span class="badge" style="color:{meta["color"]};background:{meta["bg"]};">{html.escape(meta["label"])}</span>'
            f'<span class="date-tag">{html.escape(it["date"])}</span>'
            f'</div>'
            f'<div class="item-title">{html.escape(it["title"])}</div>'
            f'<p class="item-snippet">{html.escape(it["snippet"])}</p>'
            f'</a>'
        )
    index_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Stockana 投研日报</title>
<style>{COMMON_CSS}</style>
</head>
<body>
<header class="topbar">
  <strong>Stockana 投研日报</strong>
  <span class="date-tag">共 {len(rendered_sorted)} 篇</span>
</header>
<main class="container">
  <div class="tabs">
    <button class="tab-btn active" onclick="filterCat('all', this)">全部</button>
    <button class="tab-btn" onclick="filterCat('brief', this)">早间热点</button>
    <button class="tab-btn" onclick="filterCat('review', this)">收盘复盘</button>
    <button class="tab-btn" onclick="filterCat('pick', this)">收盘选股</button>
    <button class="tab-btn" onclick="filterCat('stock', this)">个股分析</button>
    <button class="tab-btn" onclick="filterCat('macro', this)">景气侦查</button>
  </div>
  <div class="card-list" id="list">
    {''.join(cards) if cards else '<p class="date-tag">暂无报告</p>'}
  </div>
  <div class="footer-note">仅供研究备忘，不构成投资建议</div>
</main>
<script>
function filterCat(cat, btn) {{
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.item-card').forEach(el => {{
    el.style.display = (cat === 'all' || el.dataset.cat === cat) ? 'block' : 'none';
  }});
}}
</script>
</body>
</html>
"""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    (DOCS_DIR / "index.html").write_text(index_html, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--print-url-for", help="Source .md path whose generated URL should be printed.")
    args = ap.parse_args()
    rendered = [render_page(it) for it in collect_sources()]
    render_index(rendered)
    target_url = f"{BASE_URL}/index.html"
    if args.print_url_for:
        want = Path(args.print_url_for).resolve()
        for it in rendered:
            if it["src"].resolve() == want:
                target_url = it["full_url"]
                break
    print(f"SITE_BUILT pages={len(rendered)} index={BASE_URL}/index.html")
    print(f"PAGE_URL={target_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
