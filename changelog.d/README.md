# changelog.d

Each change's entry in [the changelog](../CHANGELOG.md) is a file of its own here, so two pull requests
never meet in `CHANGELOG.md`. A release writes them in under its version and removes them
(`make changelog v=X.Y.Z`, `tools/release.py`).

A fragment is `<name>.<section>.md`: the name is the branch's (lower case, digits, `-` and `_`; a second
fragment of one change in the same section takes `<name>-2`), the section one of

| Section | What it holds |
|---|---|
| `summary` | the version's prose above its sections: what moves for a corpus, and why — a paragraph |
| `sync` | what changed in the rules a corpus and a Verso server sync by ([the sync reference](../docs/records-json.md#the-sync-reference)): a paragraph that begins «Sync rules changed: ». A version with none says «Sync rules: unchanged.» |
| `added`, `changed`, `deprecated`, `removed`, `fixed`, `security`, `notes` | that section's items — a Markdown list, each line `- …` |

No heading in a fragment: the release writes them. A fragment is checked as the changelog is — no phase
label, no PR number (`tests/repo/test_public_texts.py`); `python tools/release.py check` says what is
wrong with one.

```text
changelog.d/mother-surname.summary.md
changelog.d/mother-surname.changed.md
changelog.d/village-db-page.added.md
```
