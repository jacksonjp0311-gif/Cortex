"""DRAFT agent-surfaces contract: absent/fixture/pulse/read-only checks."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from cortex.agent_surfaces import (
    ACTIVE_WINDOW_S,
    CLAIM_LABELS,
    EXACT,
    OBSERVED,
    OPEN,
    collect_agent_surfaces,
)
from cortex.connect_pass import gather_connect_metrics
from cortex.organism import build_organism

NOW = 1_800_000_000.0


def _touch(path: Path, mtime: float, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.utime(path, (mtime, mtime))


def _fixture(root: Path) -> None:
    # alpha: fresh transcript (running), 2 in-flight reviews
    _touch(root / "alpha" / "transcripts" / "t1.jsonl", NOW - 5000)
    _touch(root / "alpha" / "transcripts" / "t2.jsonl", NOW - 60)
    _touch(root / "alpha" / "receipts" / "in_flight" / "r1.json", NOW - 10)
    _touch(root / "alpha" / "receipts" / "in_flight" / "r2.json", NOW - 20)
    # beta: older transcript (idle but active within an hour), empty in_flight dir
    _touch(root / "beta" / "transcripts" / "t1.jsonl", NOW - 1800)
    (root / "beta" / "receipts" / "in_flight").mkdir(parents=True)
    # gamma: no transcripts, no receipts dir
    (root / "gamma").mkdir()
    # stray file at the root is not a bot
    _touch(root / "README.txt", NOW)


def _snapshot(root: Path) -> dict[str, tuple[float, int]]:
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            p = Path(dirpath) / name
            st = p.stat()
            out[str(p)] = (st.st_mtime, st.st_size)
    return out


def _all_metrics(report: dict) -> list[dict]:
    found = list(report["metrics"].values())
    for bot in report["bots"]:
        found += [bot["last_turn_at"], bot["status"], bot["in_flight_reviews"]]
    return found


class AbsentSourceTests(unittest.TestCase):
    def _assert_all_open(self, report: dict) -> None:
        self.assertTrue(report["draft"])
        self.assertEqual(report["authority"], "recommend_only")
        self.assertTrue(report["read_only"])
        self.assertTrue(report["claim_boundary"])
        self.assertEqual(report["bots"], [])
        for name, metric in report["metrics"].items():
            self.assertIsNone(metric["value"], name)
            self.assertEqual(metric["claim_label"], OPEN, name)
            self.assertTrue(metric["claim_boundary"], name)

    def test_unconfigured_is_all_open(self) -> None:
        report = collect_agent_surfaces(None)
        self.assertEqual(report["source"]["state"], "unconfigured")
        self._assert_all_open(report)

    def test_missing_dir_is_all_open(self) -> None:
        missing = Path(tempfile.mkdtemp(prefix="as-")) / "nope"
        report = collect_agent_surfaces(missing)
        self.assertEqual(report["source"]["state"], "absent")
        self._assert_all_open(report)
        self.assertFalse(missing.exists())  # not created by reading

    def test_empty_dir_is_all_open(self) -> None:
        report = collect_agent_surfaces(tempfile.mkdtemp(prefix="as-"))
        self.assertEqual(report["source"]["state"], "empty")
        self._assert_all_open(report)

    def test_file_instead_of_dir_is_all_open(self) -> None:
        f = Path(tempfile.mkdtemp(prefix="as-")) / "file"
        f.write_text("x", encoding="utf-8")
        report = collect_agent_surfaces(f)
        self.assertEqual(report["source"]["state"], "unreadable")
        self._assert_all_open(report)

    def test_gather_without_source_is_open_and_does_not_crash(self) -> None:
        metrics = gather_connect_metrics(
            repo="r", task="t", session_id=None, surface="test", context={}
        )
        self._assert_all_open(metrics["agent_surfaces"])


class FixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="as-fixture-"))
        _fixture(self.root)

    def test_labels_and_values(self) -> None:
        r = collect_agent_surfaces(self.root, now=NOW)
        self.assertEqual(r["source"]["state"], "ok")
        m = r["metrics"]
        self.assertEqual((m["bot_count"]["value"], m["bot_count"]["claim_label"]), (3, EXACT))
        self.assertEqual(
            (m["in_flight_reviews"]["value"], m["in_flight_reviews"]["claim_label"]),
            (2, EXACT),
        )
        self.assertEqual(m["last_turn_at"]["value"], NOW - 60)
        self.assertEqual(m["last_turn_at"]["claim_label"], OBSERVED)
        self.assertEqual(m["running_bots"]["value"], 1)
        self.assertEqual(m["idle_bots"]["value"], 1)
        self.assertEqual(m["active_bots"]["value"], 2)
        for key in ("running_bots", "idle_bots", "active_bots"):
            self.assertEqual(m[key]["claim_label"], OBSERVED)

    def test_per_bot(self) -> None:
        r = collect_agent_surfaces(self.root, now=NOW)
        bots = {b["name"]: b for b in r["bots"]}
        self.assertEqual(sorted(bots), ["alpha", "beta", "gamma"])
        self.assertEqual(bots["alpha"]["status"]["value"], "running")
        self.assertEqual(bots["beta"]["status"]["value"], "idle")
        self.assertEqual(bots["beta"]["in_flight_reviews"]["value"], 0)
        self.assertEqual(bots["beta"]["in_flight_reviews"]["claim_label"], EXACT)
        self.assertIsNone(bots["gamma"]["status"]["value"])
        self.assertEqual(bots["gamma"]["status"]["claim_label"], OPEN)
        self.assertIsNone(bots["gamma"]["last_turn_at"]["value"])
        self.assertEqual(bots["gamma"]["last_turn_at"]["claim_label"], OPEN)
        self.assertIsNone(bots["gamma"]["in_flight_reviews"]["value"])
        self.assertEqual(bots["gamma"]["in_flight_reviews"]["claim_label"], OPEN)

    def test_every_metric_has_valid_label_and_boundary(self) -> None:
        r = collect_agent_surfaces(self.root, now=NOW)
        for metric in _all_metrics(r):
            self.assertIn(metric["claim_label"], CLAIM_LABELS)
            self.assertTrue(metric["claim_boundary"])
            if metric["value"] is None:
                self.assertEqual(metric["claim_label"], OPEN)

    def test_exact_only_for_directory_listing_counts(self) -> None:
        r = collect_agent_surfaces(self.root, now=NOW)
        exact = {k for k, v in r["metrics"].items() if v["claim_label"] == EXACT}
        self.assertEqual(exact, {"bot_count", "in_flight_reviews"})

    def test_only_transcript_dir_without_receipts_is_open_for_reviews(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="as-"))
        _touch(root / "solo" / "transcripts" / "t.jsonl", NOW - 1)
        m = collect_agent_surfaces(root, now=NOW)["metrics"]
        self.assertIsNone(m["in_flight_reviews"]["value"])
        self.assertEqual(m["in_flight_reviews"]["claim_label"], OPEN)
        self.assertEqual(m["running_bots"]["value"], 1)

    def test_active_window_boundary(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="as-"))
        _touch(root / "old" / "transcripts" / "t.jsonl", NOW - ACTIVE_WINDOW_S - 1)
        m = collect_agent_surfaces(root, now=NOW)["metrics"]
        self.assertEqual(m["active_bots"]["value"], 0)
        self.assertEqual(m["idle_bots"]["value"], 1)

    def test_symlinks_not_followed(self) -> None:
        outside = Path(tempfile.mkdtemp(prefix="as-outside-"))
        _touch(outside / "transcripts" / "t.jsonl", NOW)
        root = Path(tempfile.mkdtemp(prefix="as-"))
        try:
            os.symlink(outside, root / "linked", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        r = collect_agent_surfaces(root, now=NOW)
        self.assertEqual(r["source"]["state"], "empty")


class WiringTests(unittest.TestCase):
    def _organism(self, context: dict) -> dict:
        return build_organism(
            repo="r",
            repository_id="rid",
            task="t",
            session=None,
            context=context,
        )

    def test_pulse_includes_block_open_by_default(self) -> None:
        org = self._organism({"governor": {}, "control_error": {}, "agent_protocol": {}})
        block = org["body"]["agent_surfaces"]
        self.assertTrue(block["draft"])
        for metric in block["metrics"].values():
            self.assertEqual(metric["claim_label"], OPEN)
            self.assertIsNone(metric["value"])
        # alongside the existing immune and surprise metrics
        self.assertIn("immune", org["body"])
        self.assertIn("surprise_ratio", org["body"]["metabolism"])

    def test_pulse_includes_block_from_configured_source(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="as-pulse-"))
        _fixture(root)
        org = self._organism(
            {
                "governor": {},
                "control_error": {},
                "agent_protocol": {},
                "agent_surfaces_source": str(root),
            }
        )
        m = org["body"]["agent_surfaces"]["metrics"]
        self.assertEqual(m["bot_count"]["value"], 3)
        self.assertEqual(m["bot_count"]["claim_label"], EXACT)

    def test_gather_reads_from_configured_source_and_reuses_organism_block(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="as-gather-"))
        _fixture(root)
        ctx = {"agent_surfaces_source": str(root)}
        metrics = gather_connect_metrics(
            repo="r", task="t", session_id=None, surface="test", context=ctx
        )
        self.assertEqual(metrics["agent_surfaces"]["metrics"]["bot_count"]["value"], 3)
        # explicit parameter wins over context
        other = Path(tempfile.mkdtemp(prefix="as-gather2-"))
        metrics = gather_connect_metrics(
            repo="r",
            task="t",
            session_id=None,
            surface="test",
            context=ctx,
            agent_surfaces_source=other,
        )
        self.assertEqual(metrics["agent_surfaces"]["source"]["state"], "empty")
        # organism block is reused rather than re-read
        org = self._organism(ctx)
        metrics = gather_connect_metrics(
            repo="r",
            task="t",
            session_id=None,
            surface="test",
            context={},
            organism=org,
        )
        self.assertIs(metrics["agent_surfaces"], org["body"]["agent_surfaces"])

    def test_gather_keeps_existing_immune_and_surprise(self) -> None:
        metrics = gather_connect_metrics(
            repo="r", task="t", session_id=None, surface="test", context={}
        )
        self.assertIn("immune", metrics)
        self.assertIn("surprise", metrics)
        self.assertIn("agent_surfaces", metrics)


class ReadOnlyTests(unittest.TestCase):
    def test_collection_and_pulse_never_write_to_source(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="as-ro-"))
        _fixture(root)
        before = _snapshot(root)
        collect_agent_surfaces(root, now=NOW)
        collect_agent_surfaces(root)
        gather_connect_metrics(
            repo="r",
            task="t",
            session_id=None,
            surface="test",
            context={"agent_surfaces_source": str(root)},
        )
        build_organism(
            repo="r",
            repository_id="rid",
            task="t",
            session=None,
            context={"agent_surfaces_source": str(root)},
        )
        self.assertEqual(_snapshot(root), before)

    def test_read_only_even_when_source_is_unwritable(self) -> None:
        if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
            self.skipTest("permission bits not enforced")
        root = Path(tempfile.mkdtemp(prefix="as-ro2-"))
        _fixture(root)
        before = _snapshot(root)
        os.chmod(root, 0o500)
        try:
            r = collect_agent_surfaces(root, now=NOW)
            self.assertEqual(r["metrics"]["bot_count"]["value"], 3)
        finally:
            os.chmod(root, 0o700)
        self.assertEqual(_snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
