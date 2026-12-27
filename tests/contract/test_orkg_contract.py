import inspect

from orkg_system.adapters.orkg import InMemoryOrkgClient, OrkgPaperClient


def test_read_only_orkg_contract_has_expected_methods() -> None:
    assert inspect.iscoroutinefunction(InMemoryOrkgClient.get_resource)
    assert inspect.iscoroutinefunction(InMemoryOrkgClient.search_resources)
    assert not hasattr(InMemoryOrkgClient, "update_resource")
    assert not hasattr(InMemoryOrkgClient, "delete_resource")


def test_paper_client_contract_is_explicit_and_read_only() -> None:
    assert inspect.iscoroutinefunction(OrkgPaperClient.get_paper)
    assert inspect.iscoroutinefunction(OrkgPaperClient.search_papers)
    for method in ("create_paper", "update_paper", "delete_paper"):
        assert not hasattr(OrkgPaperClient, method)
