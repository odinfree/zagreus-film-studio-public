from __future__ import annotations

import importlib.util
import json
import multiprocessing
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO / "scripts" / "transaction_state.py"


def load_module():
    spec = importlib.util.spec_from_file_location("transaction_state", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def append_events_in_process(log_path: str, worker: int, count: int, barrier) -> None:
    state = load_module()
    log = Path(log_path)
    for ordinal in range(count):
        barrier.wait(timeout=30)
        state.append_event(
            log,
            {
                "record_type": "concurrent-append-test",
                "worker": worker,
                "ordinal": ordinal,
            },
            logged_at="2026-08-25T20:00:00Z",
        )


class TransactionStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.state = load_module()

    def test_request_intent_without_prediction_id_is_indeterminate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            attempt = Path(temporary)
            self.state.create_request_intent(
                attempt,
                {
                    "schema_version": 2,
                    "record_type": "calibration-submit-request",
                    "created_at": "2026-08-25T20:00:00Z",
                },
            )
            self.assertEqual(self.state.classify_attempt(attempt), "indeterminate")
            with self.assertRaisesRegex(
                self.state.TransactionStateError, "must not be resubmitted"
            ):
                self.state.assert_can_submit(attempt)

    def test_current_and_exact_legacy_receipt_names_are_terminal(self) -> None:
        for receipt_name in ("transaction-receipt.json", "receipt.json"):
            with self.subTest(receipt_name=receipt_name):
                with tempfile.TemporaryDirectory() as temporary:
                    attempt = Path(temporary)
                    (attempt / receipt_name).write_text("{}\n", encoding="utf-8")
                    self.assertEqual(self.state.classify_attempt(attempt), "terminal")
                    with self.assertRaisesRegex(
                        self.state.TransactionStateError, "terminal receipt"
                    ):
                        self.state.assert_can_submit(attempt)

        with tempfile.TemporaryDirectory() as temporary:
            attempt = Path(temporary)
            (attempt / "receipt.json.backup").write_text("{}\n", encoding="utf-8")
            self.assertEqual(self.state.classify_attempt(attempt), "ready")

    def test_ambiguous_marker_always_blocks_submission(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            attempt = Path(temporary)
            self.state.atomic_write_json(
                attempt / "ambiguous-submit.json",
                {"state": "ambiguous-submit-do-not-retry"},
                create_only=True,
            )
            self.assertEqual(self.state.classify_attempt(attempt), "ambiguous")
            with self.assertRaises(self.state.TransactionStateError):
                self.state.assert_can_submit(attempt)

    def test_create_once_artifacts_cannot_be_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "receipt.json"
            self.state.atomic_write_json(target, {"value": 1}, create_only=True)
            with self.assertRaisesRegex(
                self.state.TransactionStateError, "already exists"
            ):
                self.state.atomic_write_json(target, {"value": 2}, create_only=True)
            self.assertEqual(json.loads(target.read_text()), {"value": 1})

    def test_concurrent_request_intents_have_exactly_one_winner(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            attempt = Path(temporary)

            def create(index: int) -> str:
                try:
                    self.state.create_request_intent(
                        attempt,
                        {"schema_version": 2, "requester": index},
                    )
                    return "created"
                except self.state.TransactionStateError:
                    return "blocked"

            with ThreadPoolExecutor(max_workers=8) as pool:
                outcomes = list(pool.map(create, range(8)))
            self.assertEqual(outcomes.count("created"), 1)
            self.assertEqual(outcomes.count("blocked"), 7)
            self.assertTrue((attempt / "submit-request-intent.json").is_file())

    def test_canonical_event_log_uses_entry_digest_chain(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "calibration-log-v2.jsonl"
            first = self.state.append_event(
                log,
                {
                    "record_type": "calibration-transaction",
                    "transaction_id": "CAL-001",
                },
                logged_at="2026-08-25T20:00:00Z",
            )
            second = self.state.append_event(
                log,
                {
                    "record_type": "calibration-review",
                    "transaction_id": "CAL-001",
                },
                logged_at="2026-08-25T20:01:00Z",
            )
            self.assertEqual(first["previous_entry_sha256"], None)
            self.assertEqual(second["previous_entry_sha256"], first["entry_sha256"])
            self.assertTrue(self.state.verify_event_log(log))

    def test_append_refuses_to_extend_a_tampered_chain(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "generation-log.jsonl"
            self.state.append_event(
                log,
                {
                    "record_type": "provider-transaction-receipt-index",
                    "transaction_id": "TX-001",
                },
                logged_at="2026-08-25T20:00:00Z",
            )
            record = json.loads(log.read_text(encoding="utf-8"))
            record["transaction_id"] = "TX-TAMPERED"
            tampered = json.dumps(record, sort_keys=True) + "\n"
            log.write_text(tampered, encoding="utf-8")

            with self.assertRaisesRegex(
                self.state.TransactionStateError, "invalid digest"
            ):
                self.state.append_event(
                    log,
                    {
                        "record_type": "provider-transaction-receipt-index",
                        "transaction_id": "TX-002",
                    },
                    logged_at="2026-08-25T20:01:00Z",
                )
            self.assertEqual(log.read_text(encoding="utf-8"), tampered)

    def test_multiprocess_appends_lose_no_events_and_preserve_digest_chain(self) -> None:
        worker_count = 6
        events_per_worker = 20
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            log = directory / "calibration-log-v2.jsonl"
            context = multiprocessing.get_context("spawn")
            barrier = context.Barrier(worker_count)
            processes = [
                context.Process(
                    target=append_events_in_process,
                    args=(str(log), worker, events_per_worker, barrier),
                )
                for worker in range(worker_count)
            ]
            try:
                for process in processes:
                    process.start()
                for process in processes:
                    process.join(timeout=30)
            finally:
                for process in processes:
                    if process.is_alive():
                        process.terminate()
                        process.join(timeout=5)

            self.assertEqual([process.exitcode for process in processes], [0] * worker_count)
            records = [
                json.loads(line)
                for line in log.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            expected_count = worker_count * events_per_worker
            self.assertEqual(len(records), expected_count)
            self.assertEqual(
                [record["sequence"] for record in records],
                list(range(1, expected_count + 1)),
            )
            self.assertEqual(
                {(record["worker"], record["ordinal"]) for record in records},
                {
                    (worker, ordinal)
                    for worker in range(worker_count)
                    for ordinal in range(events_per_worker)
                },
            )
            self.assertTrue(self.state.verify_event_log(log))
            self.assertEqual(
                sorted(path.name for path in directory.iterdir()),
                ["calibration-log-v2.jsonl"],
            )


if __name__ == "__main__":
    unittest.main()
