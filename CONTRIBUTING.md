# Contributing

Start with the [user setup](README.md#set-up-from-source) and the
[glossary](GLOSSARY.md). A clone with Git lets you develop changes and
exercise both distribution forms; the extracted source can run its own tests
without Git. No credentials, service access or hooks are needed.

## Prepare and run the checks

From the source directory:

```text
uv run --locked --exact poe prepare
uv run --offline --locked poe static
uv run --offline --locked poe test
```

Unlike the end-user setup, `prepare` syncs the locked development environment
and builds a wheel in `dist/` through the pinned `uv_build` backend. This
network-enabled step prepares both the package and the registry metadata
needed for isolated offline builds. `uv sync --locked` alone installs the
tools but doesn't necessarily cache that metadata. To verify the backend
offline, run `uv build --offline --wheel --force-pep517`; without the last
flag, uv can use its bundled build shortcut instead.

The acceptance tests run the documented commands from a different directory
with a separate environment, no service credentials, and uv offline. In a
checkout they also create and extract a ZIP from the current contents of
tracked files. Stage new source files before testing the ZIP case. When
running inside an already extracted source ZIP, the tests use that tree as-is.
Only the two Git hook scenarios require a checkout. They run against disposable
repositories, not your actual hooks. The suite runs serially: at bootstrap it
takes seconds, so there is no separate fast tier or fixed worker count.

`static` runs Ruff lint and format checks, strict mypy with additional
diagnostics, blocking ty (including warnings), basedpyright in `all` mode,
typos, rumdl, `validate-pyproject` and strict yamllint. A failure stops the
command and leaves the tool's diagnostic visible. The exact commands and
rules are in `pyproject.toml`. Ruff selects `ALL` with preview off. The
formatter owns trailing commas (`COM812`); we choose `D211` and `D212` over
the conflicting `D203` and `D213`. Only `tests/**` permits pytest assertions
(`S101`). Each approved `S603` exception explains the executable and arguments
at that call site. New subprocess calls still require review.

The rumdl gate checks all rules outside `changes/`, then checks
`changes/*.feature.md` with every rule except MD041. A feature fragment is a
single capability sentence; Towncrier renders it as a list item, so requiring
a heading would create an awkward nested heading in the changelog. Keep this
exception limited to that fragment pattern.

The dependency cutoff is **2026-12-10 00:00:00 UTC**, fixed four days before
the 2026-12-14 selection date. `pyproject.toml` records the cutoff, explicit
lower bounds for direct dependencies, and the build backend constraint;
`uv.lock` records the resolution from public PyPI. Don't advance the cutoff or
refresh the lock as a side effect of unrelated work. For a deliberate
dependency change, use uv, review the resolution and verify both source forms.

### Deliberate dependency and rule upgrades

Choose a selection date deliberately; the workflow never reads the current
date or changes the cutoff for you. Ask it to calculate the fixed four-day
cutoff and verify that `pyproject.toml` already contains that exact value.
After editing the cutoff, use `--frozen` so uv skips its pre-command lock check
and reaches the deliberate resolution step:

```text
uv run --frozen --exact poe upgrade-resolve --date 2026-12-14
```

The example selects `2026-12-10T00:00:00Z`, the cutoff already in this
checkout. If your chosen date produces a different value, the command prints
the exact `exclude-newer` line and exits before running uv. Review the date,
edit that one value in `pyproject.toml` yourself, and rerun the command. Only
after it verifies the cutoff does the next step run `uv lock --upgrade`, which
updates the lock to the newest eligible versions. The check itself never edits
files; the following, explicit uv resolution changes `uv.lock`. Inspect
`pyproject.toml` and `uv.lock` together; retain the explicit
direct-dependency lower bounds and the pinned build backend.

Review the resolved tool versions and their release notes/configuration
references, including new, changed, deprecated, removed and optional
rules/settings. For each relevant change, record its tool/version and source,
whether it applies to this Project's Python, tests, Markdown, YAML or TOML
artifacts, and the result of exercising it on those artifacts. Do not copy
an older ignore list or rely on release notes alone:

* Ruff selects stable `ALL` rules with preview disabled. Inspect a candidate
  rule with `uv run --offline --locked ruff rule CODE`; evaluate the current set
  with `uv run --offline --locked ruff check --statistics .`.
* Review the selected type-checker and rule settings in `pyproject.toml`
  against the installed versions. Exercise them with the blocking `mypy`,
  `ty`, and `basedpyright` checks in `uv run --offline --locked poe static`.
* Evaluate spelling, Markdown, metadata and YAML rules on their actual
  project files with `uv run --offline --locked typos .`,
  `uv run --offline --locked rumdl check .`,
  `uv run --offline --locked validate-pyproject pyproject.toml`, and
  `uv run --offline --locked yamllint --strict .`.
  Record an explicit no-finding result where a rule is applicable but clean.
* Mark a file format or setting not applicable only when the current
  artifacts demonstrate that; revisit it when the Project adds such files.

Propose any rule or configuration change with its diagnostic, reproducer,
affected artifact and trade-off. Wait for explicit maintainer approval before
editing policy. The helpers do not apply suppressions, exclusions, baselines
or weaker checking modes. After the resolution and review, the command below
runs lock consistency, the adopted static checks, behavior tests and the
dependency audit in order. It stops at the first failed external step and
does not report completion while policy approval is pending:

```text
uv run --locked poe upgrade-review
uv run --locked poe upgrade-review --approval-reference "https://github.com/Vankog/langdock-model-configs/issues/6#issuecomment-<id>"
```

Use the second form only after the referenced public issue comment records
maintainer approval. The audit consults public vulnerability data and needs
network access. A missing or invalid approval reference leaves the workflow
pending even when every check passes.

When `uv.lock` changes, also run:

```text
uv run --offline --locked poe audit
```

uv exports the locked public dependencies for **all** platforms and dependency
groups to `.audit/pylock.toml`. Keep `.audit/` for the generated audit input
only. `pip-audit --strict --locked` consults public vulnerability data for
those versions, including development tools and the pinned build backend.
This step needs network access: `--offline` is for uv, not `pip-audit`. No
Langdock account is involved. Fix or report findings; do not ignore them.

## Track feedback time

During development, focus a rerun with `uv run --offline --locked pytest -q
tests/test_cli.py -k version`. For handoff, run both full gates above in
sequence after preparation. Time each separately, for example in PowerShell:

```powershell
foreach ($gate in 'static', 'test') {
    $elapsed = Measure-Command {
        uv run --offline --locked poe $gate | Out-Host
    }
    if ($LASTEXITCODE -ne 0) {
        throw "poe $gate failed with exit code $LASTEXITCODE after $elapsed"
    }
    "poe $gate passed in $elapsed"
}
```

For each revision, implementers report before/after wall times, counts and
outcomes for both commands. Note the revisions, platform and cache state;
compare like runs. Coordinators carry these results into the handoff and
compare CI step durations with prior comparable runs when available, excluding
queue time. Reviewers check the comparison and ask for investigation of
sustained regressions.

Repeat noisy measurements serially. To identify slow test setup, calls and
teardown, run `uv run --offline --locked pytest -q --durations=0`.
Share read-only setup across a session and give tests private writable
copies when they need to mutate it. Never
trade coverage for speed, assert timing in tests or cache a passing verdict.

## Opt in to Git hooks

From a clone, first run `git config --show-origin --get core.hooksPath` and
inspect the existing hooks (`git rev-parse --git-path hooks`). If you already
use hooks, agree how to preserve them instead of replacing their setting.
Otherwise opt in explicitly:

```text
git config --local core.hooksPath .githooks
```

This setting affects linked worktrees of the clone. The hooks use Git's
POSIX shell (included with Git for Windows) and uv. To run the checkout's
hook tests locally or in CI, use **Git 2.40.0 or newer** for
[`git hook run --to-stdin`](https://git-scm.com/docs/git-hook/2.40.0).
Normal setup, ZIPs and the product CLI do not need hooks.
If you added this setting over the default, restore the
default with `git config --local --unset core.hooksPath`.

Before commit, the hook checks the staged tree, not your unstaged edits.
Before push, it checks each proposed non-deletion ref's actual tip. Both
materialize a fresh disposable checkout, sync the lock, and run `poe static`
and `poe test`. They run `poe audit` when the lock differs from the previous
tree, including the first commit or an unknown remote base. A failure blocks
the operation. No hook stashes files or trusts an earlier green result.

## Continuous integration

The `Verify` workflow uses standard GitHub-hosted runners. It runs static
checks once on Linux and the offline test command on Windows, macOS and
Linux. Dependency preparation may access public PyPI. The static job also
runs the audit for a changed lock or an unknown comparison base. The jobs
need no repository secrets, private configuration, or live service.

Local success is not a hosted check result. Keep existing protections.
Only after reviewing successful hosted runs should the owner register
`Static checks and dependency audit` and the three `Offline tests (…)`
job names as required checks.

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

## Release-note decisions at ticket handoff

Make one release-note decision when completing a ticket, not on each commit.
From the repository root, run the guided command and include the ticket number
in the handoff file:

```text
uv run --locked python tools/notes.py guide HANDOFF.md --ticket 7
```

Replace `7` with the current public issue number.
The command previews the unreleased notes and guides you to add a capability
fragment, update one existing fragment, or record a justified no-note reason.
Through the first `1.0.0` release, include only main user-facing capabilities.
For related tickets, update the leading feature's existing note instead of
adding another entry. Infrastructure, fixes, tooling, refactoring and
maintenance take the no-note path; the reason belongs in the ticket handoff,
not the public changelog. Do not create a `misc` fragment.
Reviewers should challenge the choice through the normal review; escalate
only genuinely unclear or disputed cases to the maintainer.

Feature fragments are UTF-8 Markdown files named
`changes/<public-issue-number>.feature.md`, for example:

```text
changes/2.feature.md
```

Write a short capability-focused sentence, without a release date or version.
Towncrier renders the configured clickable
[Vankog/langdock-model-configs#2](https://github.com/Vankog/langdock-model-configs/issues/2)
link for the example fragment. The helper refuses a second fragment for the
same issue and updates the selected file in place. It does not make
ticketless/orphan fragments.

Before handing off, run the noninteractive evidence check:

```text
uv run --offline --locked python tools/notes.py check HANDOFF.md --ticket 7
```

It verifies the chosen action, public issue references and fragment evidence,
and exits with instructions if the decision is missing. It never prompts,
requires a fragment for every commit, edits the released changelog or changes
the package version. Towncrier and the helper are development-only; users of a
source ZIP can still install and run the tool with `--no-dev`.

After `1.0.0`, follow the normal user-impact release-note policy. Add or edit
only unreleased fragments; release dates and versions are supplied during
release assembly.

## Work on an issue

Follow the [ticket lifecycle](docs/issue-tracker.md) to triage an issue,
check its blockers, claim it on the public GitHub Project and hand it back
for review. It also explains how to repair a missing project membership.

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
