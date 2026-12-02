from __future__ import annotations

import json
import os
import re

import requests

from tech_digest.rank import Item

DEFAULT_BASE = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-flash"

_SYSTEM = """你是科技编辑。只根据给定材料写中文分析，不要补充材料里没有的性能数字、价格、日期或引语。
材料不够就在 gap 里说明，不要把猜测写成事实。
只输出一个 JSON 对象，键为 what、why、use、gap。
what：发生了什么，120 字以内。
why：为什么值得做技术的人看，120 字以内。
use：如果要试用或继续跟进，具体看哪里。没有可执行的用法就直接说明。120 字以内。
gap：材料缺了什么。材料够用则是空字符串。"""


def llm_settings() -> tuple[str, str, str] | None:
    key = os.environ.get("LLM_API_KEY", "").strip()
    if not key:
        return None
    base = os.environ.get("LLM_BASE_URL", DEFAULT_BASE).strip().rstrip("/") or DEFAULT_BASE
    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    return key, base, model


def excerpt_analysis(item: Item) -> dict:
    material = item.body or item.excerpt or "没有抓到正文。"
    return {
        "what": material[:280],
        "why": "这次没有调用模型，上面是正文摘录，不是判断。",
        "use": "配置 LLM_API_KEY 之后，这里会写成可以怎么跟进。",
        "gap": "未调用模型。",
    }


def parse_analysis(raw: str) -> dict:
    text = re.sub(r"(?s)<think>.*?</think>", "", raw).strip()
    fenced = re.search(r"(?s)```(?:json)?\s*(\{.*\})\s*```", text)
    if fenced:
        text = fenced.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("模型没有返回 JSON")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("模型返回的不是对象")
    return {
        "what": str(data.get("what") or "").strip(),
        "why": str(data.get("why") or "").strip(),
        "use": str(data.get("use") or "").strip(),
        "gap": str(data.get("gap") or "").strip(),
    }


def analyze(item: Item, settings: tuple[str, str, str]) -> dict:
    key, base, model = settings
    material = item.body or item.excerpt or "没有抓到正文。"
    payload = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": 900,
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": (
                    f"标题：{item.title}\n来源：{item.source}\n链接：{item.url}\n"
                    f"热度：{item.heat_label}\n\n材料：\n{material[:7000]}"
                ),
            },
        ],
    }
    response = requests.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json=payload,
        timeout=90,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    parsed = parse_analysis(content)
    if not parsed["what"]:
        parsed["what"] = "模型没有写出发生了什么。"
        parsed["gap"] = parsed["gap"] or "模型返回缺了 what。"
    return parsed
