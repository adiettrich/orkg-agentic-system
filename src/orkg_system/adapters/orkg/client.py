"""Read-only ORKG adapter contracts and deterministic local mock."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Protocol

from orkg_system.domain import OrkgResource, SearchQuery


class OrkgClientError(RuntimeError):
    """Base class for adapter failures."""


class OrkgNotFoundError(OrkgClientError):
    """Raised when a resource does not exist or is not accessible."""


class OrkgClient(Protocol):
    """Minimal read-only ORKG contract."""

    async def get_resource(self, resource_id: str) -> OrkgResource:
        """Read one normalized resource."""
        ...

    async def search_resources(self, query: SearchQuery) -> Sequence[OrkgResource]:
        """Search resources using a bounded query."""
        ...


class InMemoryOrkgClient:
    """Deterministic fixture client; it has no external side effects."""

    def __init__(self, resources: Sequence[OrkgResource] = ()) -> None:
        self._resources = {resource.resource_id: resource for resource in resources}

    async def get_resource(self, resource_id: str) -> OrkgResource:
        if resource_id not in self._resources:
            raise OrkgNotFoundError(f"resource not found: {resource_id}")
        return self._resources[resource_id]

    async def search_resources(self, query: SearchQuery) -> Sequence[OrkgResource]:
        normalized = query.text.casefold()
        matches = [
            resource
            for resource in self._resources.values()
            if normalized in resource.title.casefold()
            or normalized in (resource.abstract or "").casefold()
        ]
        start = (query.page - 1) * query.page_size
        return matches[start : start + query.page_size]


def fixture_resource(
    resource_id: str = "R1",
    title: str = "A fixture resource",
) -> OrkgResource:
    """Create a stable resource for unit and contract tests."""

    return OrkgResource(
        resource_id=resource_id,
        title=title,
        abstract="Deterministic fixture content.",
        authors=["Fixture Author"],
        retrieved_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
