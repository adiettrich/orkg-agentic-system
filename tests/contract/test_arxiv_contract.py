from datetime import UTC, datetime

from orkg_system.adapters.arxiv import ArxivPage, ArxivPaper


def test_arxiv_paper_identity_and_page_contract() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    paper = ArxivPaper(
        arxiv_id="2401.01234", version="v2", title="Example",
        abstract="Example abstract.", authors=("Researcher",), doi=None,
        published=now, updated=now, abstract_url="https://arxiv.org/abs/2401.01234v2",
        retrieved_at=now,
    )
    page = ArxivPage(
        papers=(paper,), total_results=2, start_index=0, items_per_page=1,
        retrieved_at=now, raw_body=b"transient",
    )
    assert page.papers[0].arxiv_id == "2401.01234"
    assert page.papers[0].version == "v2"
    assert page.papers[0].doi is None
    assert page.has_next and page.raw_body == b"transient"
