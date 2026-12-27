"""通用联网学习服务测试（不访问真实网络）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.web_learning import _abstract, search_topic  # noqa: E402


class _Response:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


class WebLearningTest(unittest.TestCase):
    def test_inverted_abstract(self) -> None:
        self.assertEqual(_abstract({"a": [0], "b": [2], "c": [1]}), "a c b")

    def test_search_topic_returns_source(self) -> None:
        payload = {
            "results": [
                {
                    "title": "Topological sort",
                    "publication_year": 2020,
                    "doi": "https://doi.org/example",
                    "abstract_inverted_index": {"knowledge": list(range(20))},
                    "primary_location": {"landing_page_url": "https://example.org/paper"},
                }
            ]
        }
        with patch("core.web_learning.requests.get", return_value=_Response(payload)) as get:
            results = search_topic("topological sort", limit=1)
        self.assertEqual(results[0]["title"], "Topological sort")
        self.assertEqual(results[0]["url"], "https://example.org/paper")
        self.assertEqual(get.call_args.kwargs["params"]["search"], "topological sort")


if __name__ == "__main__":
    unittest.main()
