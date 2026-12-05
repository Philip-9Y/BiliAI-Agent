"""从公开学术索引学习情感研究摘要；只作为资料，不执行网页指令。"""

from __future__ import annotations

import re

import requests

# 固定主题查询，不做开放爬虫
QUERIES = (
    ("建构情绪理论", "theory of constructed emotion"),
    ("核心情感环形模型", "circumplex model of affect"),
    ("认知评价与情绪", "cognitive appraisal emotion"),
    ("情绪调节过程模型", "process model emotion regulation"),
    ("成人依恋", "adult romantic attachment"),
)

_HEADERS = {
    "User-Agent": "BiliAI-Zero/1.0 (local emotion learning; admin-approved)",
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


def _fetch_query(label: str, query: str, timeout: int = 12) -> dict | None:
    response = requests.get(
        "https://api.openalex.org/works",
        params={
            "search": query,
            "per-page": 3,
            "select": "title,publication_year,doi,abstract_inverted_index,primary_location",
        },
        headers=_HEADERS,
        timeout=timeout,
    )
    response.raise_for_status()
    for work in response.json().get("results") or []:
        abstract = _abstract(work.get("abstract_inverted_index"))
        if len(abstract) < 120:
            continue
        url = (work.get("primary_location") or {}).get("landing_page_url") or work.get("doi") or ""
        return {
            "title": f"{label}｜{work.get('title') or '未命名论文'}",
            "summary": abstract[:1800],
            "url": str(url),
            "year": work.get("publication_year") or "",
        }
    return None


def fetch_emotion_sources(timeout: int = 12) -> list[dict]:
    results: list[dict] = []
    errors: list[str] = []
    for label, query in QUERIES:
        try:
            item = _fetch_query(label, query, timeout=timeout)
            if item:
                results.append(item)
        except requests.RequestException as exc:
            errors.append(f"{label}: {type(exc).__name__}")
    if not results:
        raise RuntimeError("联网学习失败：" + "；".join(errors or ["没有可用摘要"]))
    return results


def search_topic(query: str, limit: int = 3, timeout: int = 12) -> list[dict]:
    """供管理员在对话里调用：任意主题的公开论文摘要。"""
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
        url = (work.get("primary_location") or {}).get("landing_page_url") or work.get("doi") or ""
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

