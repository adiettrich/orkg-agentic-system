import httpx

from orkg_system.adapters.openalex import OpenAlexClient


async def test_openalex_page_contract() -> None:
    # Synthetic response in the documented OpenAlex work/list shape; not a real work.
    payload = {
        "meta": {"count": 2, "page": 1, "per_page": 1},
        "results": [{
            "id": "https://openalex.org/W123",
            "doi": "https://doi.org/10.1234/example%3Fpart",
            "title": None,
            "publication_year": 2020,
            "publication_date": None,
            "abstract_inverted_index": None,
            "authorships": [],
        }],
    }
    async with OpenAlexClient(transport=httpx.MockTransport(
        lambda _: httpx.Response(200, json=payload)
    )) as client:
        page = await client.search_works("knowledge graph", limit=1)

    assert page.source == "OpenAlex" and page.source_order == "publication_date:desc"
    assert page.search_field == "title_abstract_fulltext_keywords"
    assert page.search_phrase == "knowledge graph" and page.has_next
    assert page.works[0].openalex_id == "W123" and page.works[0].title is None
    assert page.works[0].publication_year == 2020
    assert page.works[0].publication_date is None
    assert page.works[0].publication_date_precision is None
    assert page.works[0].doi == "10.1234/example?part"
    assert b'"results"' in page.raw_body
    assert '"results"' not in repr(page) and "raw_body" not in repr(page)
