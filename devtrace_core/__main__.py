"""Offline command-line interface for DevTrace's core."""

import argparse
import json
import sqlite3

from .decisions import DecisionStore, VALID_STATUSES
from .grounding import build_context


def main() -> int:
    parser = argparse.ArgumentParser(description="Record why software decisions were made.")
    parser.add_argument("--db", default=".devtrace.sqlite3", help="SQLite file path")
    parser.add_argument("--owner", default="local", help="Local workspace namespace")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Create a decision")
    create.add_argument("--title", required=True)
    create.add_argument("--reasoning", required=True)
    create.add_argument("--alternatives", required=True)
    create.add_argument("--status", choices=sorted(VALID_STATUSES), default="proposed")
    commands.add_parser("list", help="List workspace decisions")
    show = commands.add_parser("show", help="Show one decision")
    show.add_argument("decision_id", type=int)
    link = commands.add_parser("link", help="Attach a GitHub commit URL")
    link.add_argument("decision_id", type=int)
    link.add_argument("url")
    context = commands.add_parser("context", help="Print local AI context JSON")
    context.add_argument("question")
    delete = commands.add_parser("delete-workspace", help="Delete workspace decisions")
    delete.add_argument("--yes", action="store_true", required=True)
    args = parser.parse_args()
    try:
        store = DecisionStore(args.db)
        if args.command == "create":
            result = {
                "decision_id": store.create(
                    args.owner,
                    title=args.title,
                    reasoning=args.reasoning,
                    alternatives=args.alternatives,
                    status=args.status,
                )
            }
        elif args.command == "list":
            result = store.list(args.owner)
        elif args.command == "show":
            result = store.get(args.owner, args.decision_id)
        elif args.command == "link":
            result = store.link_commit(args.owner, args.decision_id, args.url)
        elif args.command == "context":
            result = build_context(store, args.owner, args.question)
        else:
            result = {"deleted": store.delete_workspace(args.owner)}
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, KeyError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"devtrace: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
