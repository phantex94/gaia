"""Synthetic native Env: separate transactional authority for fixture trials."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

FIXTURE = {
    ("full", 42): 0.0600,
    ("carve_b3", 42): 0.0612,
    ("full", 17): 0.0601,
    ("carve_b3", 17): 0.0597,
}
ROOT = Path(__file__).resolve().parents[1]
NATIVE_DDL = """
CREATE TABLE IF NOT EXISTS native (
    stable_key TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL,
    contract_id TEXT NOT NULL,
    spec TEXT NOT NULL,
    body TEXT NOT NULL
)
"""


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check_native_schema(connection):
    columns = {row[1] for row in connection.execute("PRAGMA table_info(native)")}
    if not columns:
        # A concurrent first writer may have opened the DB but not committed its table.
        raise sqlite3.OperationalError("NATIVE_TABLE_UNAVAILABLE")
    if columns != {"stable_key", "campaign_id", "contract_id", "spec", "body"}:
        raise ValueError("NATIVE_IDENTITY_SCHEMA_MISMATCH")


class MockAdapter:
    name = "mock"
    mode = "mock"

    def __init__(self, root):
        self.path = Path(root) / "mock-native.sqlite"

    def describe(self):
        return {
            "environment": self.name,
            "mode": self.mode,
            "revision": "fixture-v1",
            "domain_schema": json.loads((ROOT / "schemas/mock-domain.schema.json").read_text()),
            "proposal_schema": json.loads((ROOT / "schemas/mock-proposal.schema.json").read_text()),
            "template": (ROOT / "templates/domain.research.yaml").read_text(),
        }

    def validate_contract(self, global_config, domain_config):
        limits = global_config["domain_limits"]
        if (
            set(limits) != {"experiments", "val_trials", "gpu_hours"}
            or any(type(value) is not int or value < 0 for value in limits.values())
            or limits["experiments"] < 1
        ):
            raise ValueError("INVALID_NATIVE_LIMITS")
        if (
            global_config["scope"]["allowed_partitions"] != ["dev"]
            or limits["val_trials"]
            or limits["gpu_hours"]
        ):
            raise ValueError("MOCK_DEV_ONLY")
        return {
            "native_experiments": min(limits["experiments"], domain_config["max_experiments"]),
            "reviews": min(global_config["budget"]["reviews"], domain_config["max_reviews"]),
        }

    def prepare(self, proposal, contract):
        if (proposal["architecture"], proposal["seed"]) not in FIXTURE:
            raise ValueError("UNSUPPORTED_FIXTURE")
        return {
            "proposal": proposal,
            "code_ref": "mock:fixture-v1",
            "spec_ref": canon(proposal),
            "data_ref": "mock:paired-ic-v1",
            "evaluation_ref": "mock:replication-v1",
            "gate_ref": "mock:validated",
            "partition": "dev",
        }

    def budget(self, contract):
        campaign_id = contract["global"]["campaign_id"]
        used = 0
        if self.path.exists():
            with closing(sqlite3.connect(self.path)) as connection:
                check_native_schema(connection)
                used = self._used(connection, campaign_id)
        limit = contract["effective"]["native_experiments"]
        return {
            "owner": "mock-native",
            "unit": "fixture_runs",
            "used": used,
            "limit": limit,
            "remaining": limit - used,
        }

    @staticmethod
    def _used(connection, campaign_id):
        # This fixture's allowance is campaign-scoped, even on a shared native DB.
        # Real statistical history is owned by the native domain, not this count.
        return connection.execute(
            "SELECT count(*) FROM native WHERE campaign_id=?", (campaign_id,)
        ).fetchone()[0]

    @staticmethod
    def _existing(connection, stable_key, prepared, contract):
        row = connection.execute(
            "SELECT campaign_id, contract_id, spec, body FROM native WHERE stable_key=?",
            (stable_key,),
        ).fetchone()
        if row is None:
            return None
        expected = (
            contract["global"]["campaign_id"],
            contract["contract_id"],
            canon(prepared),
        )
        if row[:3] != expected:
            raise ValueError("NATIVE_ID_CONFLICT")
        return json.loads(row[3])

    def lookup(self, stable_key, prepared, contract):
        if not self.path.exists():
            return {"status": "NOT_FOUND"}
        try:
            with closing(sqlite3.connect(self.path)) as connection:
                check_native_schema(connection)
                existing = self._existing(connection, stable_key, prepared, contract)
            return existing if existing is not None else {"status": "NOT_FOUND"}
        except sqlite3.Error:
            return {"status": "UNKNOWN", "reason": "NATIVE_LOOKUP_FAILED"}

    def submit(self, stable_key, prepared, contract):
        campaign_id = contract["global"]["campaign_id"]
        contract_id = contract["contract_id"]
        # Single native transaction: stable identity binding + budget + result.
        with closing(
            sqlite3.connect(self.path, timeout=10, isolation_level=None)
        ) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(NATIVE_DDL)
                check_native_schema(connection)
                existing = self._existing(connection, stable_key, prepared, contract)
                if existing is not None:
                    result = existing
                elif (
                    self._used(connection, campaign_id)
                    >= contract["effective"]["native_experiments"]
                ):
                    # A rejection is not a native trial. ARP retains its refusal observation.
                    result = {
                        "status": "REJECTED",
                        "native_ref": "mock-" + stable_key,
                        "reason": "NATIVE_BUDGET_EXHAUSTED",
                    }
                else:
                    proposal = prepared["proposal"]
                    ic = FIXTURE[(proposal["architecture"], proposal["seed"])]
                    result = {
                        "status": "SUCCEEDED",
                        "native_ref": "mock-" + stable_key,
                        "evidence": {**proposal, "ic": ic, "partition": "dev"},
                    }
                    connection.execute(
                        "INSERT INTO native(stable_key, campaign_id, contract_id, spec, body) "
                        "VALUES(?,?,?,?,?)",
                        (stable_key, campaign_id, contract_id, canon(prepared), canon(result)),
                    )
                connection.execute("COMMIT")
                return result
            except BaseException:
                connection.execute("ROLLBACK")
                raise

    def outcome(self, evidence, contract):
        scores = {(item["architecture"], item["seed"]): item["ic"] for item in evidence}
        deltas = [
            round(scores["carve_b3", seed] - scores["full", seed], 10)
            for seed in (42, 17)
            if ("full", seed) in scores and ("carve_b3", seed) in scores
        ]
        mean = round(sum(deltas) / len(deltas), 10) if deltas else None
        passed = (
            len(deltas) == 2
            and all(delta > 0 for delta in deltas)
            and mean >= contract["domain"]["min_mean_delta"]
        )
        return {
            "paired_deltas": deltas,
            "mean_delta": mean,
            "decision": "FREEZE_MOCK" if passed else "KEEP_BASELINE",
            "hypothesis_status": "SUPPORTED" if passed else "INCONCLUSIVE",
            "mock_only": True,
        }
