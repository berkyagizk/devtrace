# DevTrace

**Remember why software decisions were made.**

DevTrace is a developer workspace for preserving engineering decisions, their
reasoning, alternatives, current status, and associated GitHub commit evidence.
Git records what changed; DevTrace helps preserve why it changed.

This is the first public, MIT-licensed release of **DevTrace Core**, extracted and
adapted from the decision-management and AI-context components of the existing
DevTrace web and mobile project. It provides a usable offline Python library and
command-line interface, not the complete hosted application.

## What is included

- Persistent, local SQLite storage for engineering decision records.
- Five supported decision statuses: proposed, accepted, rejected, deprecated, superseded.
- GitHub commit URL validation and persistent evidence linking.
- Local workspace namespaces and owner-scoped records.
- Provider-neutral AI context preparation and validation of returned decision citation IDs.
- Automated tests for persistence, validation, workspace separation, and citations.

No API key, hosted account, or external service is required. Local namespaces are
not authentication; this release is intended for trusted local use.

## Quick start

Requires Python 3.10+ and no third-party dependencies.

From the repository root:

```sh
python -m devtrace_core create --title "Use SQLite" --reasoning "Local persistence" --alternatives "JSON file; PostgreSQL" --status accepted
python -m devtrace_core list
python -m devtrace_core show 1
python -m devtrace_core context "Why did we choose SQLite?"
```

The default database is `.devtrace.sqlite3` in the working directory. Use
`--db path/to/database.sqlite3` or `--owner workspace-name` before the subcommand
to select a database or local workspace. Use a complete GitHub commit URL to
attach evidence:

```sh
python -m devtrace_core link 1 https://github.com/octocat/Hello-World/commit/7638417db6d59f3c431d3e1f261cc637155684cd
```

DevTrace validates the shape of the URL; it does not fetch or verify the commit.

## Python usage

```python
from devtrace_core import DecisionStore, build_context, resolve_answer

store = DecisionStore("decisions.sqlite3")
decision_id = store.create(
    "demo",
    title="Use SQLite",
    reasoning="Local persistence without operating a database server.",
    alternatives="JSON file or PostgreSQL",
    status="accepted",
)

context = build_context(store, "demo", "Why did we choose SQLite?")
# The caller may submit context to a provider of their choice with appropriate consent.
answer = resolve_answer(context, {
    "answer": "To support local persistence without a separate database server.",
    "source_ids": [decision_id],
})
print(answer)
```

The context and returned source IDs are validated locally. Valid citation IDs
do not prove that every AI-generated claim is correct. Review the cited records
and obtain appropriate consent before sending any private decision content to
an external AI service.

## Tests

```sh
python -m unittest discover -s tests -v
```

## Project status

DevTrace originally began as a university software engineering project and has
grown into a functioning web and iOS application. The public repository starts
with a standalone, reusable subset of that work. The full production app and
its course-specific authentication, academic materials, deployment configuration,
and user data are not included.

- [DevTrace on the App Store](https://apps.apple.com/tr/app/devtrace/id6839074509)
- [DevTrace Web](https://devtrace-api-u0yx.onrender.com/web/login.html)

This is an early open-source release. Feedback and contributions are welcome,
especially around the decision model, documentation, source-grounding quality,
and tests. Please open an issue to discuss significant changes before submitting
a pull request.

## License

MIT. See [LICENSE](LICENSE).

Developed by Berk Yağız Kalafat.
