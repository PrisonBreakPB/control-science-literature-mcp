import json
import os
import inspect
import urllib.error
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from control_science_literature_mcp.constants import (
    COVERAGE_NOTE,
    MAX_QUERY_CHARS,
    MAX_RESPONSE_BYTES,
)
from control_science_literature_mcp.search import (
    _format_abstract,
    search_control_science_papers,
)

MOCK_RESPONSE = {
    "results": [
        {
            "id": "https://openalex.org/W2741809807",
            "title": "Attention Is All You Need",
            "authorships": [
                {"author": {"display_name": "Ashish Vaswani"}},
                {"author": {"display_name": "Noam Shazeer"}},
            ],
            "publication_year": 2017,
            "cited_by_count": 120000,
            "doi": "https://doi.org/10.48550/arXiv.1706.03762",
            "abstract_inverted_index": {
                "Attention": [0],
                "is": [1],
                "all": [2],
                "you": [3],
                "need": [4],
            },
            "primary_location": {"source": {"display_name": "NeurIPS"}},
            "type": "proceedings-article",
        }
    ]
}


def _mock_response(payload):
    response = MagicMock()
    response.read.return_value = payload
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


class PaperSearchTests(unittest.TestCase):
    @patch.dict(os.environ, {"OPENALEX_API_KEY": "secret-key"}, clear=True)
    @patch(
        "control_science_literature_mcp.search.effective_source_ids",
        return_value=("S51360982", "S184954342"),
    )
    @patch("control_science_literature_mcp.search.urllib.request.urlopen")
    def test_search_returns_structured_results(self, mock_urlopen, mock_source_ids):
        mock_urlopen.return_value = _mock_response(
            json.dumps(MOCK_RESPONSE).encode("utf-8")
        )

        result = search_control_science_papers(
            query="attention mechanism", max_results=2
        )

        self.assertEqual(result["query"], "attention mechanism")
        self.assertEqual(result["source"], "openalex")
        self.assertEqual(result["coverage_note"], COVERAGE_NOTE)
        self.assertEqual(result["count"], 1)
        self.assertEqual(
            result["results"][0],
            {
                "rank": 1,
                "title": "Attention Is All You Need",
                "authors": ["Ashish Vaswani", "Noam Shazeer"],
                "year": 2017,
                "citations": 120000,
                "type": "Conference",
                "venue": "NeurIPS",
                "doi": "https://doi.org/10.48550/arXiv.1706.03762",
                "abstract": "Attention is all you need",
                "source": "openalex",
                "openalex_id": "https://openalex.org/W2741809807",
                "evidence_url": "https://openalex.org/W2741809807",
                "verification_status": "confirmed",
            },
        )
        self.assertNotIn("profile", result)
        self.assertNotIn("source_ids", result)
        self.assertNotIn("secret-key", json.dumps(result))

        request = mock_urlopen.call_args.args[0]
        parsed_url = urlparse(request.full_url)
        parameters = parse_qs(parsed_url.query)
        filters = parameters["filter"][0]

        self.assertEqual(
            f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}",
            "https://api.openalex.org/works",
        )
        self.assertEqual(parameters["api_key"], ["secret-key"])
        self.assertIn(
            "primary_location.source.id:S51360982|S184954342", filters
        )
        self.assertIn("primary_location.source.type:journal", filters)
        self.assertIn("language:en", filters)

    def test_publication_type_is_not_a_search_parameter(self):
        parameters = inspect.signature(search_control_science_papers).parameters

        self.assertNotIn("publication_type", parameters)

    def test_invalid_arguments_are_rejected_without_network_access(self):
        cases = [
            ({"query": " "}, "query must not be empty"),
            ({"query": "x" * (MAX_QUERY_CHARS + 1)}, "query must be at most"),
            ({"query": "test", "max_results": 0}, "max_results must be between"),
            ({"query": "test", "sort": "random"}, "sort must be one of"),
            (
                {"query": "test", "year_from": 2026, "year_to": 2025},
                "year_from must not",
            ),
            ({"query": "test", "language": "English"}, "language must be"),
        ]

        for kwargs, message in cases:
            with self.subTest(kwargs=kwargs):
                with patch(
                    "control_science_literature_mcp.search.urllib.request.urlopen"
                ) as mock_urlopen:
                    result = search_control_science_papers(**kwargs)

                self.assertEqual(result["error"]["code"], "invalid_arguments")
                self.assertIn(message, result["error"]["message"])
                mock_urlopen.assert_not_called()

    @patch(
        "control_science_literature_mcp.search.effective_source_ids",
        return_value=("S51360982",),
    )
    @patch("control_science_literature_mcp.search.urllib.request.urlopen")
    def test_api_key_is_optional(self, mock_urlopen, mock_source_ids):
        with patch.dict(os.environ, {}, clear=True):
            mock_urlopen.return_value = _mock_response(
                json.dumps(MOCK_RESPONSE).encode("utf-8")
            )
            result = search_control_science_papers(query="robust control")

        self.assertEqual(result["count"], 1)
        request = mock_urlopen.call_args.args[0]
        parameters = parse_qs(urlparse(request.full_url).query)
        self.assertNotIn("api_key", parameters)

    @patch.dict(os.environ, {"OPENALEX_API_KEY": "super-secret-key"}, clear=True)
    @patch(
        "control_science_literature_mcp.search.effective_source_ids",
        return_value=("S51360982",),
    )
    @patch("control_science_literature_mcp.search.urllib.request.urlopen")
    def test_upstream_errors_are_redacted(self, mock_urlopen, mock_source_ids):
        mock_urlopen.side_effect = urllib.error.HTTPError(
            "https://api.openalex.org/works?api_key=super-secret-key",
            429,
            "rate limited",
            None,
            None,
        )

        result = search_control_science_papers(query="robust control")

        rendered = json.dumps(result)
        self.assertEqual(result["error"]["code"], "openalex_http_error")
        self.assertNotIn("super-secret-key", rendered)
        self.assertNotIn("https://", rendered)

    @patch.dict(os.environ, {"OPENALEX_API_KEY": "secret-key"}, clear=True)
    @patch(
        "control_science_literature_mcp.search.effective_source_ids",
        return_value=("S51360982",),
    )
    @patch("control_science_literature_mcp.search.urllib.request.urlopen")
    def test_oversized_response_is_rejected(self, mock_urlopen, mock_source_ids):
        mock_urlopen.return_value = _mock_response(b"x" * (MAX_RESPONSE_BYTES + 1))

        result = search_control_science_papers(query="robust control")

        self.assertEqual(result["error"]["code"], "openalex_response_too_large")

    @patch.dict(os.environ, {"OPENALEX_API_KEY": "secret-key"}, clear=True)
    @patch(
        "control_science_literature_mcp.search.effective_source_ids",
        return_value=("S51360982",),
    )
    @patch("control_science_literature_mcp.search.urllib.request.urlopen")
    def test_invalid_json_is_rejected(self, mock_urlopen, mock_source_ids):
        mock_urlopen.return_value = _mock_response(b"not-json")

        result = search_control_science_papers(query="robust control")

        self.assertEqual(result["error"]["code"], "openalex_invalid_response")

    def test_abstract_positions_are_bounded(self):
        abstract = _format_abstract({"untrusted": [10_000_000]})

        self.assertEqual(abstract, "")


if __name__ == "__main__":
    unittest.main()
