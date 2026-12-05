"""Tests for the two classifiers that make `apply_converge` terminate.

The loop itself shells out to terraform against live Geni; what decides whether it halts, retries or
mutates is the pair of classifiers — and, scripted, what it does after a document_sync.
"""

import json
import unittest

from verso.ru.consolidation.apply_converge import (
    AUTO_FIXABLE, classify_apply_output, gate_decision)

# Every error category verify_plan can emit. If a new one is added there and NOT
# added here, test_every_known_category_is_classified fails — which is the point:
# an unclassified category must never silently fall through to "keep applying".
ALL_KINDS = [
    "document_replace",
    "profile_delete",
    "profile_replace",
    "union_delete_with_children",
    "union_shared_id",
    "multi_parent_child",
]


def violation(kind: str, severity: str = "error") -> dict[str, object]:
    return {"severity": severity, "kind": kind, "address": "x", "detail": "y"}


class TestGateDecision(unittest.TestCase):

    def test_clean_plan_proceeds(self):
        self.assertEqual(gate_decision([])[0], "ok")

    def test_document_replace_is_the_only_auto_fix(self):
        decision, kinds = gate_decision([violation("document_replace")] * 3)
        self.assertEqual(decision, "sync")
        self.assertEqual(kinds, {"document_replace"})

    def test_destructive_categories_halt(self):
        for kind in ALL_KINDS:
            if kind in AUTO_FIXABLE:
                continue
            with self.subTest(kind=kind):
                self.assertEqual(gate_decision([violation(kind)])[0], "halt")

    def test_mixed_halts_even_though_most_are_auto_fixable(self):
        # 664 document replaces + a single profile delete must NOT be auto-synced
        # and applied: the delete would destroy a live profile.
        mixed = [violation("document_replace")] * 664 + [violation("profile_delete")]
        self.assertEqual(gate_decision(mixed)[0], "halt")

    def test_warnings_do_not_block(self):
        self.assertEqual(gate_decision([violation("whatever", "warning")])[0], "ok")

    def test_every_known_category_is_classified(self):
        for kind in ALL_KINDS:
            with self.subTest(kind=kind):
                self.assertIn(gate_decision([violation(kind)])[0], {"sync", "halt"})


class TestClassifyApplyOutput(unittest.TestCase):

    def test_clean_output(self):
        self.assertEqual(classify_apply_output("Apply complete! 11 changed."), (0, []))

    def test_transient_classes(self):
        # Verbatim provider lines observed 2026-08-02.
        out = (
            "│ #1: received 429 status, retry in 10 seconds\n"
            "│ #2: incapsula blocked request\n"
            "│ #1: received 500 status, retry in 1 seconds\n"
        )
        transient, permanent = classify_apply_output(out)
        self.assertEqual(transient, 3)
        self.assertEqual(permanent, [])

    def test_access_denied_is_permanent(self):
        transient, permanent = classify_apply_output("│ #1: access denied\n")
        self.assertEqual(transient, 0)
        self.assertEqual(len(permanent), 1)

    def test_permanent_wins_over_transient_on_the_same_line(self):
        # A line naming both must not be dismissed as retryable.
        _t, permanent = classify_apply_output("received 429 status then access denied")
        self.assertEqual(len(permanent), 1)

    def test_permanent_messages_are_deduplicated(self):
        out = "│ #1: access denied\n" * 27
        _t, permanent = classify_apply_output(out)
        self.assertEqual(len(permanent), 1)

    def test_mixed_run_reports_both(self):
        out = (
            "geni_profile.a: Modifications complete after 11s\n"
            "│ #1: received 429 status, retry in 10 seconds\n"
            "│ #1: access denied\n"
        )
        transient, permanent = classify_apply_output(out)
        self.assertEqual(transient, 1)
        self.assertEqual(len(permanent), 1)

    def test_case_insensitive(self):
        _t, permanent = classify_apply_output("│ #1: Access Denied")
        self.assertEqual(len(permanent), 1)




def _scripted(monkeypatch, tmp_path, sync_rc):
    """`converge` over a plan that only replaces a document, its `_stream` answering from a script."""
    from verso.ru.consolidation import apply_converge
    (tmp_path / "terraform" / "geni").mkdir(parents=True)
    ran: list[str] = []

    def stream(cmd, log):
        joined = " ".join(cmd)
        ran.append(joined)
        if " plan " in f" {joined} ":
            return 0, "Plan: 0 to add, 1 to change, 0 to destroy."
        if " show " in f" {joined} ":
            return 0, "{}"
        if "verso.ru.consolidation.verify_plan" in joined:
            return 0, json.dumps([violation("document_replace")])
        if "verso.ru.consolidation.document_sync" in joined:
            return sync_rc, ""
        return 0, ""
    monkeypatch.setattr(apply_converge, "_stream", stream)
    monkeypatch.setattr(apply_converge, "tool", str)
    return apply_converge, ran


def test_a_failed_document_sync_stops_the_loop(monkeypatch, tmp_path):
    """A document whose text did not reach Geni keeps its diff: the loop stops rather than sync it again."""
    apply_converge, ran = _scripted(monkeypatch, tmp_path, sync_rc=1)
    assert apply_converge.converge(str(tmp_path), max_rounds=3) == 1
    assert sum("verso.ru.consolidation.document_sync" in r for r in ran) == 1
    assert not any(" apply " in f" {r} " for r in ran)


def test_a_document_sync_that_succeeds_replans(monkeypatch, tmp_path):
    apply_converge, ran = _scripted(monkeypatch, tmp_path, sync_rc=0)
    assert apply_converge.converge(str(tmp_path), max_rounds=2) == 1        # the script's plan never converges
    assert sum("verso.ru.consolidation.document_sync" in r for r in ran) == 2


if __name__ == "__main__":
    unittest.main()
