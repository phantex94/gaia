#!/usr/bin/env python3
"""ARP cognition/coordination core. Shipped executable registry: offline Mock."""

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from adapter_registry import registry
from domain import NATIVE_STATES, TERMINAL

ROOT = Path(__file__).resolve().parents[1]
VERSION = "arp/v0.2-mvp"
ID = {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$"}
TEXT = {"type": "string", "minLength": 1}
POS = {"type": "integer", "minimum": 1}
LEASE_FIELDS = {"session": ID, "generation": POS}
TERMINAL_CAMPAIGN = {"CLOSED", "ABORTED"}
CONTROL_STATES = {
    "pause": "PAUSED",
    "resume": "ACTIVE",
    "block": "BLOCKED",
    "abort": "ABORTED",
    "close": "CLOSED",
}


class Refusal(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


def obj(**fields):
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def check(schema, value):
    error = next(Draft202012Validator(schema).iter_errors(value), None)
    require(error is None, "SCHEMA_INVALID: " + (error.message if error else ""))


def schema(name):
    return json.loads((ROOT / "schemas" / name).read_text())


def canonical(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def compose_stable_key(contract, experiment_id):
    """Canonical JSON tuple; adapters use this opaque string without rewriting it."""
    return canonical(
        [contract["global"]["campaign_id"], contract["contract_id"], experiment_id]
    )


class StrictLoader(yaml.SafeLoader):
    pass


def mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        require(isinstance(key, str) and key not in result, "INVALID_OR_DUPLICATE_KEY")
        result[key] = loader.construct_object(value_node, deep=True)
    return result


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)


def read_yaml(text):
    return yaml.load(text, Loader=StrictLoader)


def configs(root, adapters):
    global_config = read_yaml((root / "contracts/research.yaml").read_text())
    check(schema("global.schema.json"), global_config)
    adapter = adapters.get(global_config["environment"])
    require(adapter is not None and adapter.mode == global_config["mode"], "ENV_NOT_ENABLED")
    require(global_config["mode"] == "mock", "REAL_EXECUTION_NOT_ENABLED")
    require(
        global_config["execution"]["primary"] != global_config["execution"]["critic"],
        "CROSS_MODEL_REQUIRED",
    )
    domain_config = read_yaml((root / "contracts/domain.research.yaml").read_text())
    description = adapter.describe()
    check(description["domain_schema"], domain_config)
    require(
        domain_config["campaign_id"] == global_config["campaign_id"]
        and domain_config["global_revision"] == global_config["revision"],
        "BINDING_MISMATCH",
    )
    require(domain_config["root"]["id"].startswith("H-"), "ROOT_ID_NAMESPACE")
    effective = adapter.validate_contract(global_config, domain_config)
    # Config and adapter identity only; never hash a raw dataset.
    body = {
        "global": global_config,
        "domain": domain_config,
        "effective": effective,
        "adapter_revision": description["revision"],
    }
    fingerprint = hashlib.sha256(canonical(body).encode()).hexdigest()[:16]
    contract_id = f"{global_config['campaign_id']}@{global_config['revision']}:{fingerprint}"
    return {**body, "contract_id": contract_id}, adapter


def init(root, execute, adapters):
    global_template = (ROOT / "templates/research.yaml").read_text()
    domain_template = adapters["mock"].describe()["template"]
    if not execute:
        return {
            "global": read_yaml(global_template),
            "domain": read_yaml(domain_template),
            "dry_run": True,
        }
    contracts_path = root / "contracts"
    contracts_path.mkdir(parents=True, exist_ok=True)
    for name, content in (
        ("research.yaml", global_template),
        ("domain.research.yaml", domain_template),
    ):
        target = contracts_path / name
        if not target.exists():
            with target.open("x") as file:
                file.write(content)
    return configs(root, adapters)[0]


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_path = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary_path, path)
    finally:
        if os.path.exists(temporary_path):
            os.unlink(temporary_path)


DDL = """
CREATE TABLE IF NOT EXISTS records(
    seq INTEGER PRIMARY KEY, rid TEXT NOT NULL UNIQUE, body TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON records
    BEGIN SELECT RAISE(ABORT,'append_only'); END;
CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON records
    BEGIN SELECT RAISE(ABORT,'append_only'); END;
CREATE TRIGGER IF NOT EXISTS no_replace BEFORE INSERT ON records
    WHEN EXISTS(SELECT 1 FROM records WHERE rid=NEW.rid)
    BEGIN SELECT RAISE(ABORT,'append_only'); END;
"""


class Ledger:
    def __init__(self, connection, contract, now, adapter):
        self.connection = connection
        self.contract = contract
        self.now = now
        self.adapter = adapter
        self.global_config = contract["global"]
        self.domain_config = contract["domain"]
        self.rows = [
            json.loads(row[0])
            for row in connection.execute("SELECT body FROM records ORDER BY seq")
        ]
        self.by_id = {record["record_id"]: record for record in self.rows}
        self.approval = self.by_id.get("approval")
        if self.approval:
            require(
                canonical(self.approval["payload"]["contract"]) == canonical(contract),
                "APPROVED_CONTRACT_CHANGED",
            )

    def records(self, kind):
        return [record for record in self.rows if record["record_type"] == kind]

    def emit(self, record_id, kind, actor, payload, parents=()):
        record = dict(
            schema="arp.record/v1",
            record_id=record_id,
            record_type=kind,
            campaign_id=self.global_config["campaign_id"],
            contract_id=self.contract["contract_id"],
            actor=actor,
            created_at=self.now,
            visibility="research_open",
            parent_refs=list(parents),
            payload=payload,
        )
        check(schema("record.schema.json"), record)
        require(all(parent in self.by_id for parent in parents), "MISSING_PARENT")
        if record_id in self.by_id:
            existing = self.by_id[record_id]
            comparable = {
                **record,
                "created_at": existing["created_at"],
                "actor": existing["actor"],
            }
            require(canonical(comparable) == canonical(existing), "ID_CONFLICT")
            return existing
        self.connection.execute(
            "INSERT INTO records(rid,body) VALUES(?,?)", (record_id, canonical(record))
        )
        self.rows.append(record)
        self.by_id[record_id] = record
        return record

    def experiment_ids(self):
        return [record["record_id"] for record in self.records("experiment")]

    def observations(self, experiment_id):
        return [
            record
            for record in self.records("native_observation")
            if record["payload"]["experiment_id"] == experiment_id
        ]

    def native_refs(self, experiment_id):
        return [
            record["payload"]["observation"]["native_ref"]
            for record in self.observations(experiment_id)
            if record["payload"]["observation"].get("native_ref")
        ]

    def state(self):
        native_states = {
            record["payload"]["experiment_id"]: record["payload"]["native_status"]
            for record in self.records("native_observation")
        }
        intents = self.experiment_ids()
        pending = [eid for eid in intents if native_states.get(eid) not in TERMINAL]
        state_records = self.records("campaign_state")
        status = (
            state_records[-1]["payload"]["state"]
            if state_records
            else ("ACTIVE" if self.approval else "DRAFT")
        )
        return {
            "status": status,
            "mode": self.global_config["mode"],
            "pending": pending,
            "native_states": native_states,
            "requests_used": len(intents),
            "requests_limit": self.global_config["budget"]["research_requests"],
            "reviews_used": len(self.records("review_request")),
            "reviews_limit": self.contract["effective"]["reviews"],
            "evidence_ids": [record["record_id"] for record in self.records("evidence")],
            "record_count": len(self.rows),
        }

    def lease(self, role):
        leases = [
            record["payload"]
            for record in self.records("lease")
            if record["payload"]["role"] == role
        ]
        return leases[-1] if leases else None

    def identity(self, role):
        lease = self.lease(role)
        return {
            key: lease[key]
            for key in ("harness", "model", "session", "generation", "identity_source")
        }

    def holder(self, role, params):
        lease = self.lease(role)
        require(
            lease
            and lease["session"] == params["session"]
            and lease["generation"] == params["generation"]
            and lease["expires"] > self.now,
            "LEASE_REQUIRED_OR_STALE",
        )
        return lease["harness"] + ":" + lease["session"]

    def active(self):
        require(self.state()["status"] == "ACTIVE", "CAMPAIGN_NOT_ACTIVE")
        deadline = self.approval["created_at"] + self.global_config["budget"]["elapsed_seconds"]
        require(self.now < deadline, "DEADLINE_REACHED")

    def experiment(self, experiment_id):
        record = self.by_id.get(experiment_id)
        require(record and record["record_type"] == "experiment", "UNKNOWN_EXPERIMENT")
        # Do not silently re-key an experiment from the pre-key draft format.
        require(
            record["payload"].get("stable_key")
            == compose_stable_key(self.contract, experiment_id),
            "STABLE_KEY_MISSING_OR_MISMATCH",
        )
        return record

    def observe(self, experiment_id, observation):
        experiment = self.experiment(experiment_id)
        stable_key = experiment["payload"]["stable_key"]
        status = observation.get("status")
        require(status in NATIVE_STATES, "BAD_NATIVE_STATUS")
        previous_status = self.state()["native_states"].get(experiment_id)
        observations = self.observations(experiment_id)
        if previous_status in TERMINAL:
            # Never regress a final native fact or overwrite its evidence.
            prior = observations[-1]
            require(prior["payload"]["observation"] == observation, "NATIVE_TERMINAL_CONFLICT")
            return prior
        known_refs = self.native_refs(experiment_id)
        if known_refs and observation.get("native_ref"):
            require(
                all(native_ref == observation["native_ref"] for native_ref in known_refs),
                "NATIVE_IDENTITY_CONFLICT",
            )
        if status == "RUNNING":
            require(bool(observation.get("native_ref")), "NATIVE_IDENTITY_MISSING")
        if status == "SUCCEEDED":
            require(
                isinstance(observation.get("evidence"), dict)
                and bool(observation.get("native_ref")),
                "NATIVE_EVIDENCE_MISSING",
            )
        payload = {
            "experiment_id": experiment_id,
            "stable_key": stable_key,
            "native_status": status,
            "observation": observation,
        }
        if observations and observations[-1]["payload"] == payload:
            return observations[-1]
        actor = "domain:" + self.adapter.name
        record = self.emit(
            "OBS-" + str(len(self.rows) + 1),
            "native_observation",
            actor,
            payload,
            (experiment_id,),
        )
        if status == "SUCCEEDED":
            self.emit(
                "EV-" + experiment_id,
                "evidence",
                actor,
                {
                    "experiment_id": experiment_id,
                    "stable_key": stable_key,
                    "native_ref": observation["native_ref"],
                    "result": observation["evidence"],
                },
                (experiment_id, record["record_id"]),
            )
        return record

    def action(self, command, params):
        """Single transaction entry point, with common authority checks before handlers."""
        if command == "approve":
            return self.handle_approve(params)
        require(self.approval, "NOT_APPROVED")
        if command in ("status", "export"):
            check(obj(), params)
            return self.state()
        if command == "observe":  # internal only
            return self.observe(params["id"], params["observation"])
        if command in CONTROL_STATES:
            return self.handle_control(command, params)
        require(self.state()["status"] not in TERMINAL_CAMPAIGN, "TERMINAL_CAMPAIGN")
        if command in ("claim", "renew"):
            return self.handle_lease(command, params)
        if command == "review":
            return self.handle_review(params)
        actor = (
            self.holder("researcher", params)
            if all(key in params for key in LEASE_FIELDS)
            else None
        )
        require(actor, "RESEARCHER_LEASE_REQUIRED")
        handlers = {
            "request-review": self.handle_request_review,
            "hypothesis": self.handle_hypothesis,
            "submit": self.handle_submit,
            "dispatch": self.handle_dispatch,
            "decision": self.handle_decision,
        }
        require(command in handlers, "UNSUPPORTED_ACTION")
        return handlers[command](params, actor)

    def handle_approve(self, params):
        check(obj(), params)
        require(not self.approval or self.state()["status"] == "ACTIVE", "ALREADY_STOPPED")
        approval = self.emit("approval", "approval", "human-mock", {"contract": self.contract})
        root_hypothesis = self.domain_config["root"]
        self.emit(root_hypothesis["id"], "hypothesis", "human-mock", root_hypothesis, ("approval",))
        return approval

    def handle_control(self, command, params):
        fields = dict(id=ID)
        if command in ("block", "abort"):
            fields["reason"] = TEXT
        check(obj(**fields), params)
        require(params["id"].startswith("CTL-"), "CONTROL_ID_NAMESPACE")
        target = CONTROL_STATES[command]
        existing = self.by_id.get(params["id"])
        if existing:
            require(
                existing["record_type"] == "campaign_state"
                and existing["payload"]["state"] == target
                and existing["payload"].get("reason") == params.get("reason"),
                "ID_CONFLICT",
            )
            return existing
        state = self.state()
        require(state["status"] not in TERMINAL_CAMPAIGN, "TERMINAL_CAMPAIGN")
        payload = {"state": target}
        parents = ()
        if command in ("block", "abort"):
            payload.update(reason=params["reason"], pending=state["pending"])
        if command == "close":
            outcome = self.final_outcome(state)
            payload["outcome"] = outcome
            parents = ("final-decision",)
        return self.emit(params["id"], "campaign_state", "human-mock", payload, parents)

    def final_outcome(self, state):
        require(not state["pending"], "NOT_CLOSABLE")
        experiment_ids = self.experiment_ids()
        final_reviews = []
        for review in self.records("review"):
            if review["payload"]["verdict"] != "accept":
                continue
            request = self.by_id[review["payload"]["request_id"]]["payload"]
            if (
                request["purpose"] == "final"
                and request["evidence_ids"] == state["evidence_ids"]
                and request["experiment_ids"] == experiment_ids
            ):
                final_reviews.append(review)
        require(final_reviews, "FINAL_REVIEW_REQUIRED")
        evidence = [record["payload"]["result"] for record in self.records("evidence")]
        outcome = self.adapter.outcome(evidence, self.contract)
        self.emit(
            "final-decision",
            "decision",
            "human-mock",
            outcome,
            tuple(state["evidence_ids"]) + (final_reviews[-1]["record_id"],),
        )
        return outcome

    def handle_lease(self, command, params):
        fields = dict(
            role={"enum": ["researcher", "critic"]}, session=ID, harness=TEXT, model=TEXT, ttl=POS
        )
        if command == "renew":
            fields["generation"] = POS
        check(obj(**fields), params)
        require(params["ttl"] <= 3600, "LEASE_TTL_LIMIT")
        role = params["role"]
        expected_harness = self.global_config["execution"][
            "primary" if role == "researcher" else "critic"
        ]
        require(params["harness"] == expected_harness, "HARNESS_MISMATCH")
        prior = self.lease(role)
        live = prior and prior["expires"] > self.now
        identity_fields = ("session", "harness", "model")
        if command == "renew":
            require(
                live
                and prior["generation"] == params["generation"]
                and all(prior[key] == params[key] for key in identity_fields),
                "LEASE_REQUIRED_OR_STALE",
            )
            generation = prior["generation"]
            expires = max(prior["expires"], self.now + params["ttl"])
        else:
            if live:
                require(all(prior[key] == params[key] for key in identity_fields), "LEASE_BUSY")
                return prior
            generation = prior["generation"] + 1 if prior else 1
            expires = self.now + params["ttl"]
        payload = {key: params[key] for key in ("role", *identity_fields)}
        payload.update(generation=generation, expires=expires, identity_source="self_declared_mock")
        if payload == prior:
            return prior
        self.emit("LEASE-" + str(len(self.rows) + 1), "lease", params["session"], payload)
        return payload

    def handle_review(self, params):
        check(
            obj(
                id=ID,
                request_id=ID,
                verdict={"enum": ["challenge", "accept", "blocked"]},
                finding=TEXT,
                **LEASE_FIELDS,
            ),
            params,
        )
        require(params["id"].startswith("REV-"), "REVIEW_ID_NAMESPACE")
        actor = self.holder("critic", params)
        request = self.by_id.get(params["request_id"])
        require(
            request
            and request["record_type"] == "review_request"
            and request["actor"].split(":", 1)[1] != params["session"],
            "INVALID_REVIEW_REQUEST",
        )
        require(
            not any(
                record["payload"]["request_id"] == params["request_id"]
                and record["record_id"] != params["id"]
                for record in self.records("review")
            ),
            "REVIEW_ALREADY_COMMITTED",
        )
        payload = {key: params[key] for key in ("request_id", "verdict", "finding")}
        if params["id"] in self.by_id:
            existing = self.by_id[params["id"]]
            require(
                existing["record_type"] == "review"
                and all(existing["payload"][key] == value for key, value in payload.items()),
                "ID_CONFLICT",
            )
            return existing
        payload["reviewer_identity"] = self.identity("critic")
        state = self.state()
        result = self.emit(params["id"], "review", actor, payload, (params["request_id"],))
        if (
            request["payload"]["purpose"] == "final"
            and params["verdict"] != "accept"
            and state["reviews_used"] >= state["reviews_limit"]
            and state["status"] == "ACTIVE"
        ):
            self.emit(
                "BLOCK-" + str(len(self.rows) + 1),
                "campaign_state",
                "protocol",
                {
                    "state": "BLOCKED",
                    "reason": "FINAL_REVIEW_UNRESOLVED",
                    "pending": state["pending"],
                },
                (params["id"],),
            )
        return result

    def handle_request_review(self, params, actor):
        check(
            obj(id=ID, purpose={"enum": ["interim", "final"]}, question=TEXT, **LEASE_FIELDS),
            params,
        )
        require(params["id"].startswith("REQ-"), "REQUEST_ID_NAMESPACE")
        if params["id"] in self.by_id:
            existing = self.by_id[params["id"]]
            require(
                existing["record_type"] == "review_request"
                and all(existing["payload"][key] == params[key] for key in ("purpose", "question")),
                "ID_CONFLICT",
            )
            return existing
        state = self.state()
        require(state["evidence_ids"] and not state["pending"], "NO_COMPLETE_EVIDENCE")
        require(state["reviews_used"] < state["reviews_limit"], "REVIEW_BUDGET_EXHAUSTED")
        reviewed_ids = {record["payload"]["request_id"] for record in self.records("review")}
        require(
            all(record["record_id"] in reviewed_ids for record in self.records("review_request")),
            "REVIEW_PENDING",
        )
        payload = dict(
            purpose=params["purpose"],
            question=params["question"],
            evidence_ids=state["evidence_ids"],
            experiment_ids=self.experiment_ids(),
            author_identity=self.identity("researcher"),
        )
        parents = tuple(payload["experiment_ids"] + payload["evidence_ids"])
        return self.emit(params["id"], "review_request", actor, payload, parents)

    def handle_hypothesis(self, params, actor):
        check(
            obj(
                id=ID, parent_id=ID, claim=TEXT, falsification=TEXT,
                evidence_id=ID, **LEASE_FIELDS,
            ),
            params,
        )
        require(
            params["id"].startswith("H-") and params["id"] != self.domain_config["root"]["id"],
            "HYPOTHESIS_ID_NAMESPACE",
        )
        parent = self.by_id.get(params["parent_id"])
        evidence = self.by_id.get(params["evidence_id"])
        require(
            parent and parent["record_type"] == "hypothesis"
            and evidence and evidence["record_type"] == "evidence",
            "CHILD_NOT_AUTHORIZED",
        )
        experiment = self.experiment(evidence["payload"]["experiment_id"])
        require(
            experiment["payload"]["hypothesis_id"] == params["parent_id"],
            "EVIDENCE_NOT_FOR_PARENT",
        )
        require(self.global_config["scope"]["allow_child"], "CHILD_NOT_AUTHORIZED")
        if params["id"] not in self.by_id:
            self.active()
        payload = {key: params[key] for key in ("claim", "falsification")}
        return self.emit(
            params["id"], "hypothesis", actor, payload,
            (params["parent_id"], params["evidence_id"]),
        )

    def handle_submit(self, params, actor):
        check(
            obj(
                id=ID, hypothesis_id=ID,
                proposal=self.adapter.describe()["proposal_schema"], **LEASE_FIELDS,
            ),
            params,
        )
        experiment_id = params["id"]
        require(
            experiment_id.startswith("EXP-") and len(experiment_id) <= 76,
            "EXPERIMENT_ID_NAMESPACE",
        )
        hypothesis = self.by_id.get(params["hypothesis_id"])
        require(hypothesis and hypothesis["record_type"] == "hypothesis", "UNKNOWN_HYPOTHESIS")
        if experiment_id in self.by_id:
            existing = self.experiment(experiment_id)
            require(
                existing["payload"]["hypothesis_id"] == params["hypothesis_id"]
                and existing["payload"]["proposal"] == params["proposal"],
                "ID_CONFLICT",
            )
            return existing
        self.active()
        state = self.state()
        require(
            state["requests_used"] < state["requests_limit"],
            "RESEARCH_REQUEST_BUDGET_EXHAUSTED",
        )
        require(not state["pending"], "EXPERIMENT_IN_FLIGHT")
        prepared = self.adapter.prepare(params["proposal"], self.contract)
        require(
            all(
                prepared.get(key)
                for key in ("code_ref", "spec_ref", "data_ref", "evaluation_ref", "gate_ref", "partition")
            ),
            "PREPARED_IDENTITY_REQUIRED",
        )
        require(
            prepared["partition"] in self.global_config["scope"]["allowed_partitions"],
            "PARTITION_FORBIDDEN",
        )
        require(
            not any(
                canonical(record["payload"]["prepared"]) == canonical(prepared)
                for record in self.records("experiment")
            ),
            "DUPLICATE_EXPERIMENT",
        )
        payload = {
            "hypothesis_id": params["hypothesis_id"],
            "proposal": params["proposal"],
            "prepared": prepared,
            "stable_key": compose_stable_key(self.contract, experiment_id),
        }
        return self.emit(experiment_id, "experiment", actor, payload, (params["hypothesis_id"],))

    def handle_dispatch(self, params, actor):
        check(obj(id=ID, **LEASE_FIELDS), params)
        experiment_id = params["id"]
        experiment = self.experiment(experiment_id)
        if experiment_id not in self.state()["pending"]:
            return self.observations(experiment_id)[-1]
        self.active()
        # Persist authorization before calling the native system, outside this transaction.
        return self.emit(
            "DSP-" + experiment_id,
            "dispatch_intent",
            actor,
            {"experiment_id": experiment_id, "stable_key": experiment["payload"]["stable_key"]},
            (experiment_id,),
        )

    def handle_decision(self, params, actor):
        check(obj(id=ID, rationale=TEXT, next_action=TEXT, **LEASE_FIELDS), params)
        require(params["id"].startswith("DEC-"), "DECISION_ID_NAMESPACE")
        evidence_ids = self.state()["evidence_ids"]
        require(evidence_ids, "NO_EVIDENCE")
        payload = {key: params[key] for key in ("rationale", "next_action")}
        return self.emit(params["id"], "decision", actor, payload, tuple(evidence_ids))


def txn(path, contract, now, adapter, command, params, execute, create=False):
    require(path.exists() or create, "NOT_APPROVED")
    with contextlib.closing(sqlite3.connect(path, timeout=10, isolation_level=None)) as connection:
        if create:
            connection.executescript(DDL)
        connection.execute("BEGIN IMMEDIATE" if execute else "BEGIN")
        try:
            ledger = Ledger(connection, contract, now, adapter)
            result = ledger.action(command, params)
            connection.execute("COMMIT" if execute else "ROLLBACK")
            return result
        except BaseException:
            connection.execute("ROLLBACK")
            raise


def snapshot(path, contract, now, adapter):
    require(path.exists(), "NOT_APPROVED")
    with contextlib.closing(sqlite3.connect(path, timeout=10, isolation_level=None)) as connection:
        connection.execute("BEGIN")
        ledger = Ledger(connection, contract, now, adapter)
        connection.execute("COMMIT")
        return ledger


def exports(root, path, contract, now, adapter, full=False):
    # Single-host export lock; no SQLite writer lock during filesystem fsync.
    with (root / ".export.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ledger = snapshot(path, contract, now, adapter)
        rows = ledger.rows
        trace_path = root / "trace.jsonl"
        checkpoint_path = root / "export-checkpoint.json"
        try:
            checkpoint = json.loads(checkpoint_path.read_text())
            exported_count = checkpoint["count"]
            checkpoint_valid = (
                0 <= exported_count <= len(rows)
                and trace_path.stat().st_size == checkpoint["bytes"]
                and checkpoint["last_id"]
                == (rows[exported_count - 1]["record_id"] if exported_count else None)
            )
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            checkpoint_valid = False
            exported_count = 0
        if full or not checkpoint_valid:
            exported_count = 0
        for record in rows[exported_count:]:
            atomic_write(
                root / "records" / (record["record_id"] + ".json"), canonical(record) + "\n"
            )
        tail = "".join(canonical(record) + "\n" for record in rows[exported_count:])
        if exported_count == 0:
            atomic_write(trace_path, tail)
        elif exported_count < len(rows):
            with trace_path.open("a", encoding="utf-8") as file:
                file.write(tail)
                file.flush()
                os.fsync(file.fileno())
        atomic_write(root / "state.json", canonical(ledger.state()) + "\n")
        if ledger.approval and (exported_count == 0 or not (root / "approvals.json").exists()):
            atomic_write(root / "approvals.json", canonical(ledger.approval) + "\n")
            atomic_write(root / "effective-contract.json", canonical(ledger.contract) + "\n")
        atomic_write(
            checkpoint_path,
            canonical({
                "count": len(rows),
                "bytes": trace_path.stat().st_size,
                "last_id": rows[-1]["record_id"] if rows else None,
            }) + "\n",
        )


def observe_safe(adapter, stable_key, prepared, contract):
    try:
        observation = adapter.lookup(stable_key, prepared, contract)
        require(observation.get("status") in NATIVE_STATES, "BAD_NATIVE_STATUS")
        return observation
    except (OSError, TimeoutError, sqlite3.Error):
        return {"status": "UNKNOWN", "reason": "LOOKUP_UNAVAILABLE"}


def guard_native_identity(ledger, experiment_id, observation):
    if observation["status"] == "NOT_FOUND" and ledger.native_refs(experiment_id):
        return {"status": "UNKNOWN", "reason": "NATIVE_IDENTITY_LOST"}
    return observation


def reconcile(path, contract, now, adapter, params, execute):
    check(obj(), params)
    ledger = snapshot(path, contract, now, adapter)
    require(ledger.approval, "NOT_APPROVED")
    results = []
    for experiment_id in ledger.state()["pending"]:
        if "DSP-" + experiment_id not in ledger.by_id:
            continue  # never start an unlaunched proposal
        payload = ledger.experiment(experiment_id)["payload"]
        observation = observe_safe(adapter, payload["stable_key"], payload["prepared"], contract)
        observation = guard_native_identity(ledger, experiment_id, observation)
        results.append(
            txn(
                path, contract, now, adapter, "observe",
                {"id": experiment_id, "observation": observation}, execute,
            )
        )
    return results


def dispatch(path, contract, now, adapter, params, execute):
    # Commit permission before native calls; do not hold the local writer lock.
    result = txn(path, contract, now, adapter, "dispatch", params, execute)
    if not execute or result["record_type"] != "dispatch_intent":
        return result
    ledger = snapshot(path, contract, now, adapter)
    experiment_id = params["id"]
    payload = ledger.experiment(experiment_id)["payload"]
    stable_key = payload["stable_key"]
    prepared = payload["prepared"]
    if experiment_id not in ledger.state()["pending"]:
        observation = ledger.observations(experiment_id)[-1]["payload"]["observation"]
    else:
        observation = observe_safe(adapter, stable_key, prepared, contract)
    observation = guard_native_identity(ledger, experiment_id, observation)
    if observation["status"] == "NOT_FOUND":
        # Authoritative absence and stable-key native submission are required.
        try:
            observation = adapter.submit(stable_key, prepared, contract)
        except (OSError, TimeoutError, sqlite3.Error):
            observation = {"status": "UNKNOWN", "reason": "SUBMIT_UNCERTAIN"}
    return txn(
        path, contract, now, adapter, "observe",
        {"id": experiment_id, "observation": observation}, True,
    )


def run(root, command, p=None, execute=False, now=None, adapters=None):
    root = Path(root)
    params = {} if p is None else p
    now = time.time() if now is None else now
    adapters = registry(root) if adapters is None else adapters
    if command == "init":
        return init(root, execute, adapters)
    if command == "schemas":
        return {
            "global": schema("global.schema.json"),
            "record": schema("record.schema.json"),
            "domains": {
                name: adapter.describe()["domain_schema"] for name, adapter in adapters.items()
            },
        }
    require(command != "observe", "INTERNAL_ACTION")
    contract, adapter = configs(root, adapters)
    if command == "validate":
        return contract
    path = root / "ledger.sqlite"
    if command == "approve" and not execute and not path.exists():
        check(obj(), params)
        return {"valid": True, "dry_run": True}
    if command == "reconcile":
        result = reconcile(path, contract, now, adapter, params, execute)
    elif command == "dispatch":
        result = dispatch(path, contract, now, adapter, params, execute)
    else:
        result = txn(
            path, contract, now, adapter, command, params, execute,
            create=command == "approve" and execute,
        )
    if command == "status":
        try:
            result = {**result, "domain_budget": adapter.budget(contract)}
        except (OSError, TimeoutError, sqlite3.Error):
            result = {**result, "domain_budget": {"status": "UNKNOWN"}}
    if execute and command != "status":
        exports(root, path, contract, now, adapter, full=command == "export")
    return {"dry_run": not execute, "result": result}


COMMANDS = [
    "init", "schemas", "validate", "approve", "claim", "renew", "submit", "dispatch",
    "reconcile", "hypothesis", "decision", "request-review", "review", "pause", "resume",
    "block", "abort", "close", "status", "export",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--params", default="{}")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.workspace, args.command, json.loads(args.params), args.execute)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error, yaml.YAMLError) as error:
        print(json.dumps({"status": "REFUSED", "reason": str(error)}, ensure_ascii=False))
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
