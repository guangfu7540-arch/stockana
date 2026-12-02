from __future__ import annotations

import os
from datetime import datetime
from zoneinfo import ZoneInfo

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from tech_digest.rank import Item

SHANGHAI = ZoneInfo("Asia/Shanghai")
FONT_CANDIDATES = (
    os.environ.get("DIGEST_FONT", ""),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
)


def find_font() -> str | None:
    for path in FONT_CANDIDATES:
        if path and os.path.isfile(path):
            return path
    return None


def shanghai_stamp(moment: datetime) -> str:
    return moment.astimezone(SHANGHAI).strftime("%Y-%m-%d %H:%M")


def _peel(pdf: FPDF, current: str, width: float, lines: list[str]) -> str:
    while current and pdf.get_string_width(current) > width:
        cut = len(current)
        while cut > 1 and pdf.get_string_width(current[:cut]) > width:
            cut -= 1
        lines.append(current[:cut])
        current = current[cut:]
    return current


def _lines(pdf: FPDF, text: str, width: float) -> list[str]:
    """Break on spaces when a word fits, and between characters when it does not."""
    lines: list[str] = []
    current = ""
    for char in text.replace("\r", ""):
        if char == "\n":
            lines.append(current.rstrip())
            current = ""
            continue
        if pdf.get_string_width(current + char) <= width:
            current += char
            continue
        if " " in current.rstrip():
            head, tail = current.rstrip().rsplit(" ", 1)
            if head:
                lines.append(head)
                current = tail + char
            else:
                lines.append(current.rstrip())
                current = "" if char == " " else char
        elif current.strip():
            lines.append(current.rstrip())
            current = "" if char == " " else char
        else:
            current = "" if char == " " else char
        current = _peel(pdf, current, width, lines)
    if current.strip():
        lines.append(current.rstrip())
    return lines or [""]


class _Report(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_x(self.l_margin)
        self.set_font("Noto", size=8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, f"{self.page_no()}", align="C")


def _write(pdf: FPDF, size: int, text: str, height: float, color: tuple[int, int, int]) -> None:
    pdf.set_font("Noto", size=size)
    pdf.set_text_color(*color)
    for line in _lines(pdf, text, pdf.epw):
        pdf.set_x(pdf.l_margin)
        pdf.cell(pdf.epw, height, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render(path: str, items: list[Item], notes: list[str], generated: datetime) -> None:
    font = find_font()
    if font is None:
        raise RuntimeError("找不到中文字体。云端任务需要安装 fonts-noto-cjk。")
    pdf = _Report(format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(16, 16, 16)
    pdf.add_font("Noto", fname=font)
    pdf.add_page()
    _write(pdf, 18, "科技与人工智能日报", 10, (20, 20, 20))
    _write(
        pdf,
        10,
        f"北京时间 {shanghai_stamp(generated)}    过去 36 小时热度最高的 {len(items)} 条",
        6,
        (80, 80, 80),
    )
    pdf.ln(2)
    _write(pdf, 9, "扫描：" + "；".join(notes), 5, (80, 80, 80))
    pdf.ln(3)

    sections = (
        ("发生了什么", "what"),
        ("为什么值得看", "why"),
        ("可以怎么跟进", "use"),
    )
    for index, item in enumerate(items, start=1):
        analysis = item.analysis or {}
        _write(pdf, 13, f"{index}. {item.title}", 7, (20, 20, 20))
        _write(
            pdf,
            9,
            f"{item.source}  ·  {item.heat_label}  ·  {shanghai_stamp(item.published)}",
            5,
            (90, 90, 90),
        )
        _write(pdf, 9, item.url, 5, (30, 80, 140))
        pdf.ln(1)
        for label, key in sections:
            _write(pdf, 11, label, 6, (20, 70, 110))
            _write(pdf, 10, analysis.get(key) or "（无）", 6, (20, 20, 20))
            pdf.ln(1)
        gap = (analysis.get("gap") or "").strip()
        if gap:
            _write(pdf, 9, "材料边界：" + gap, 5, (120, 80, 20))
        pdf.ln(4)
    pdf.output(path)
