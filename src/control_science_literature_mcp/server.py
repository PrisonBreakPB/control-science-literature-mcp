"""MCP server entry point."""

from __future__ import annotations

from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from .constants import DEFAULT_LANGUAGE, DEFAULT_PUBLICATION_TYPE, DEFAULT_RESULTS
from .search import search_control_science_papers as run_search

mcp = FastMCP(
    "Control Science Literature MCP",
    instructions=(
        "This server only searches control science and engineering literature "
        "metadata through OpenAlex. Use search_control_science_papers for "
        "literature retrieval only. It has no file, shell, browser, upload, "
        "download, or configuration-writing capabilities."
    ),
)


@mcp.tool()
def search_control_science_papers(
    query: str,
    max_results: int = DEFAULT_RESULTS,
    sort: Literal["relevance", "citations", "date"] = "relevance",
    year_from: int | None = None,
    year_to: int | None = None,
    publication_type: Literal[
        "journal", "conference", "repository", "book-series", "platform"
    ] = DEFAULT_PUBLICATION_TYPE,
    language: str = DEFAULT_LANGUAGE,
) -> dict[str, Any]:
    """Search papers from the configured control science journal collection."""
    return run_search(
        query=query,
        max_results=max_results,
        sort=sort,
        year_from=year_from,
        year_to=year_to,
        publication_type=publication_type,
        language=language,
    )


def main() -> None:
    mcp.run(transport="stdio")
