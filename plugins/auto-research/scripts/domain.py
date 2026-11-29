"""Trusted adapter boundary. Native systems own execution, permissions and budgets."""

from typing import Protocol


class DomainAdapter(Protocol):
    name: str
    mode: str

    def describe(self) -> dict: ...

    def validate_contract(self, global_config: dict, domain_config: dict) -> dict: ...

    def prepare(self, proposal: dict, contract: dict) -> dict: ...

    def budget(self, contract: dict) -> dict: ...

    def submit(self, stable_key: str, prepared: dict, contract: dict) -> dict: ...

    def lookup(self, stable_key: str, prepared: dict, contract: dict) -> dict: ...

    def outcome(self, evidence: list[dict], contract: dict) -> dict: ...


# Core supplies the opaque, campaign-scoped stable_key; adapters persist it unchanged.
# lookup is read-only. NOT_FOUND means authoritative absence, not timeout.
# submit MUST atomically bind stable_key, reserve native budget and enforce data access.
# UNKNOWN never authorizes retry; completed/failed records are native facts.
# All adapter implementations must be installed and trusted explicitly, not loaded
# from arbitrary YAML module paths. The shipped registry permits only the Mock.
NATIVE_STATES = frozenset(
    ("NOT_FOUND", "UNKNOWN", "RUNNING", "SUCCEEDED", "FAILED", "ABORTED", "REJECTED")
)
TERMINAL = frozenset(("SUCCEEDED", "FAILED", "ABORTED", "REJECTED"))
