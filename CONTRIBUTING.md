# Contributing

Start with the [user setup](README.md#set-up-from-source) and the
[glossary](GLOSSARY.md). A clone with Git lets you develop changes and
exercise both distribution forms; the extracted source can run its own tests
without Git. No credentials, service access or hooks are needed.

## Prepare and test

From the source directory:

```text
uv sync --locked
uv run --offline --frozen pytest -q
```

Unlike the end-user setup, this installs the locked development dependencies.
The acceptance tests run the documented commands from a different directory
with a separate environment, no service credentials, and uv offline. In a
checkout they also create and extract a ZIP from the current contents of
tracked files. Stage new source files before testing the ZIP case. When
running inside an already extracted source ZIP, the tests use that tree as-is.

The dependency cutoff is **2026-12-10 00:00:00 UTC**, fixed four days before
the 2026-12-14 selection date. `pyproject.toml` records the cutoff, explicit
lower bounds for direct dependencies, and the build backend constraint;
`uv.lock` records the resolution from public PyPI. Don't advance the cutoff or
refresh the lock as a side effect of unrelated work. For a deliberate
dependency change, use uv, review the resolution and verify both source forms.

## Develop and review a change

1. Agree on the observable behavior and the seam where a user exercises it.
   Here the seam is the documented command. Use the same language in code,
   tests, help and documentation.
2. Write one pytest scenario for that behavior. Run it before implementing the
   change and check **why** it fails. An import error in the test itself is not
   evidence that a command misbehaves. Then implement the smallest complete
   behavior, run the test again, and repeat for the next scenario. Assert on
   results, exit status and diagnostics, not private calls or source layout.
3. Write readable, type-safe code in cohesive modules; choose names and
   interfaces a contributor can understand without tracing every caller.
   Preserve useful failures and failing exit codes. Report environmental and
   pre-existing failures for maintainer guidance rather than hiding them.
4. Review each ticket on its own. Address each finding or explain the
   decision, send every change and decision back to the reviewer, and repeat
   until the reviewer agrees on the latest revision. Hand off the commands
   actually run, red and green results, remaining risks and any deviations.
5. At handoff, propose any unsuitable lint rule with its diagnostic, a
   reproducer and the trade-off; report **none** if there were no findings.
   Policy changes require maintainer approval. Don't disable or weaken checks,
   add suppressions, exclusions or baselines, or turn failures into warnings.
   Through the first 1.0 release, release notes describe main capabilities,
   not bootstrap or tooling churn. Record the add, update or no-note decision
   and its reason; a ticket is not a request to bump the version or release.

**Interim board note:** The public GitHub Project currently uses **Todo / In
Progress / Done**. [Vankog/langdock-model-configs#4](https://github.com/Vankog/langdock-model-configs/issues/4)
owns the board and workflow guidance that will replace this note.

## Keep private material local

Use synthetic examples in tests and reports. Keep raw authenticated responses,
saved catalogs, generated configurations, backups and credentials outside the
repository or under the ignored `private/` directory. At the repository root,
`catalog.json` and `models.json` are also ignored. Don't assume an
arbitrarily named file is ignored. Before committing, inspect the staged
paths and diff; a Git ignore rule cannot protect a file already tracked or
force-added. Don't publish local configuration, logs or credentials. Respect
the checkout's existing remotes and local author/signing settings; don't
change global Git settings or overwrite unrelated files.
