import inspect

from orkg_system.adapters.orkg import InMemoryOrkgClient


def test_read_only_orkg_contract_has_expected_methods() -> None:
    assert inspect.iscoroutinefunction(InMemoryOrkgClient.get_resource)
    assert inspect.iscoroutinefunction(InMemoryOrkgClient.search_resources)
    assert not hasattr(InMemoryOrkgClient, "update_resource")
    assert not hasattr(InMemoryOrkgClient, "delete_resource")
