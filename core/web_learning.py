"""通用联网学习：查询 OpenAlex 公开论文摘要，只作为资料，不执行网页指令。"""

from __future__ import annotations

import re

import requests

_HEADERS = {
    "User-Agent": "BiliAI-Agent/1.0 (learning assistant)",
    "Accept": "application/json",
}


def _abstract(inverted: dict | None) -> str:
    if not isinstance(inverted, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, indexes in inverted.items():
        if isinstance(indexes, list):
            positions.extend((int(index), str(word)) for index in indexes)
    positions.sort()
    return re.sub(r"\s+", " ", " ".join(word for _, word in positions)).strip()


def search_topic(query: str, limit: int = 3, timeout: int = 12) -> list[dict]:
    """查询任意学习主题的公开论文摘要。"""
    query = (query or "").strip()
    if not query:
        raise RuntimeError("学习主题不能为空")
    response = requests.get(
        "https://api.openalex.org/works",
        params={
            "search": query,
            "per-page": max(1, min(limit, 5)),
            "select": "title,publication_year,doi,abstract_inverted_index,primary_location",
        },
        headers=_HEADERS,
        timeout=timeout,
    )
    response.raise_for_status()
    results: list[dict] = []
    for work in response.json().get("results") or []:
        abstract = _abstract(work.get("abstract_inverted_index"))
        if len(abstract) < 120:
            continue
        url = (
            (work.get("primary_location") or {}).get("landing_page_url")
            or work.get("doi")
            or ""
        )
        results.append(
            {
                "title": str(work.get("title") or "未命名论文"),
                "year": work.get("publication_year") or "",
                "summary": abstract[:1400],
                "url": str(url),
            }
        )
        if len(results) >= limit:
            break
    if not results:
        raise RuntimeError("没有找到可用摘要")
    return results
