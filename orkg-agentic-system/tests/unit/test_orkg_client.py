import pytest

from orkg_system.adapters.orkg import InMemoryOrkgClient, OrkgNotFoundError
from orkg_system.adapters.orkg.client import fixture_resource
from orkg_system.domain import SearchQuery


@pytest.mark.asyncio
async def test_in_memory_client_gets_resource_without_external_side_effects() -> None:
    resource = fixture_resource()
    client = InMemoryOrkgClient([resource])

    assert await client.get_resource("R1") == resource


@pytest.mark.asyncio
async def test_in_memory_client_reports_missing_resource() -> None:
    client = InMemoryOrkgClient()

    with pytest.raises(OrkgNotFoundError):
        await client.get_resource("missing")


@pytest.mark.asyncio
async def test_in_memory_client_searches_and_paginates() -> None:
    client = InMemoryOrkgClient(
        [
            fixture_resource("R1", "Graph systems"),
            fixture_resource("R2", "Graph evaluation"),
            fixture_resource("R3", "Other topic"),
        ]
    )

    result = await client.search_resources(SearchQuery(text="graph", page_size=1, page=2))

    assert [resource.resource_id for resource in result] == ["R2"]
