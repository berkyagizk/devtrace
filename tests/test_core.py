import tempfile
import unittest
from pathlib import Path

from devtrace_core import (
    DecisionStore,
    NO_DECISION,
    build_context,
    parse_commit_url,
    resolve_answer,
)

URL = "https://github.com/octocat/Hello-World/commit/" + "a" * 40


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "decisions.sqlite"
        self.store = DecisionStore(self.db)

    def create(self, owner="local", **overrides):
        fields = {
            "title": "Use SQLite",
            "reasoning": "Local persistence without a server.",
            "alternatives": "JSON file; PostgreSQL.",
            "status": "accepted",
        }
        fields.update(overrides)
        return self.store.create(owner, **fields)

    def test_persists_decision(self):
        item = self.create()
        record = DecisionStore(self.db).get("local", item)
        self.assertEqual(record["title"], "Use SQLite")
        self.assertEqual(record["status"], "accepted")

    def test_requires_fields(self):
        with self.assertRaises(ValueError):
            self.create(title="  ")
        self.assertEqual(self.store.list("local"), [])

    def test_requires_supported_status(self):
        with self.assertRaises(ValueError):
            self.create(status="banana")

    def test_workspace_isolation(self):
        own = self.create("local")
        other = self.create("other")
        self.assertEqual([x["decision_id"] for x in self.store.list("local")], [own])
        with self.assertRaises(KeyError):
            self.store.get("local", other)
        with self.assertRaises(KeyError):
            self.store.link_commit("local", other, URL)

    def test_commit_evidence_persists(self):
        item = self.create()
        linked = self.store.link_commit("local", item, URL)
        self.assertEqual(linked["sha"], "a" * 40)
        self.assertEqual(DecisionStore(self.db).get("local", item)["commits"], [linked])

    def test_invalid_commit_urls(self):
        for value in (
            "https://github.com/octocat/Hello-World",
            "https://github.com/octocat/Hello-World/commit/abcd",
            "https://example.com/octocat/repo/commit/" + "a" * 40,
            URL + "?extra=true",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_commit_url(value)

    def test_duplicate_commit_ignored(self):
        item = self.create()
        self.store.link_commit("local", item, URL)
        self.store.link_commit("local", item, URL + "/")
        self.assertEqual(len(self.store.get("local", item)["commits"]), 1)

    def test_workspace_deletion(self):
        self.create()
        other = self.create("other")
        self.assertEqual(self.store.delete_workspace("local"), 1)
        self.assertEqual(self.store.list("local"), [])
        self.assertEqual(self.store.get("other", other)["title"], "Use SQLite")

    def test_context_only_includes_selected_records(self):
        own = self.create()
        self.create("other", title="Not shared")
        context = build_context(self.store, "local", "Why SQLite?")
        self.assertEqual([x["decision_id"] for x in context["decisions"]], [own])
        self.assertNotIn("owner", context["decisions"][0])

    def test_blank_or_long_question(self):
        for question in ("  ", "a" * 1001):
            with self.assertRaises(ValueError):
                build_context(self.store, "local", question)

    def test_unknown_duplicate_and_boolean_ids_filtered(self):
        own = self.create()
        other = self.create("other")
        context = build_context(self.store, "local", "Why SQLite?")
        result = resolve_answer(
            context, {"answer": "For local persistence.", "source_ids": [True, other, own, own]}
        )
        self.assertEqual(result["sources"], [{"decision_id": own, "title": "Use SQLite"}])

    def test_unsupported_answer_returns_no_decision(self):
        context = build_context(self.store, "local", "Why SQLite?")
        self.assertEqual(
            resolve_answer(context, {"answer": "Speculation.", "source_ids": [42]}),
            {"answer": NO_DECISION, "sources": []},
        )

    def test_invalid_provider_result(self):
        context = build_context(self.store, "local", "Why SQLite?")
        with self.assertRaises(ValueError):
            resolve_answer(context, {"answer": "Speculation.", "source_ids": "1"})

    def test_empty_answer_with_valid_source_rejected(self):
        own = self.create()
        context = build_context(self.store, "local", "Why SQLite?")
        with self.assertRaises(ValueError):
            resolve_answer(context, {"answer": " ", "source_ids": [own]})


if __name__ == "__main__":
    unittest.main()
