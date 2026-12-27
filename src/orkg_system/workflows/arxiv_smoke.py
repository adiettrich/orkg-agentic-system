"""Explicit manual arXiv smoke test; does not store data or call a model."""

import argparse
import asyncio
import sys
from collections.abc import Sequence

from orkg_system.adapters.arxiv import ArxivClient, ArxivError


async def _run() -> None:
    # One attempt only; global arXiv rate limits remain the operator's responsibility.
    async with ArxivClient(max_retries=0) as client:
        page = await client.search_papers("knowledge graph", limit=5)
    print(f"arXiv: {page.total_results} Treffer insgesamt, {len(page.papers)} angezeigt")
    for paper in page.papers:
        print(f"- {paper.title}\n  {paper.abstract_url}")
    print("Nur eine Seite; keine Volltextsuche oder Relevanzbewertung.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Test one public arXiv metadata search.")
    parser.parse_args(argv)
    try:
        asyncio.run(_run())
    except ArxivError as exc:
        # Adapter errors are deliberately sanitized; never print response bodies.
        print(f"arXiv-Test fehlgeschlagen: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
