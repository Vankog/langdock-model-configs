# Ticket lifecycle

File product work in [Vankog/langdock-model-configs][repo]. Each issue
belongs to exactly one GitHub Project: [langdock-model-configs][board],
project 1 owned by Vankog. In handoffs, roadmaps and cross-references,
link the fully qualified issue, e.g. [Vankog/langdock-model-configs#1][spec].

The examples use GitHub CLI 2.106.1. Replace uppercase placeholders with
issue numbers, full issue URLs or filenames as indicated. Use an account
with repository write and project write access for edits. If the project
is missing from CLI results, check project read access before assuming
the issue has no membership. Report missing permissions; don't switch
accounts or change access grants. Multiline commands below use POSIX shell
continuations. In PowerShell, join their lines with spaces and omit the
trailing backslashes.

## Triage and connect work

Choose a native issue type: **Bug** for broken behavior, **Feature** for
a new capability or improvement, **Task** for other work. Use one readiness
label: `needs-triage` for a decision, `needs-info` for a question the reporter
must answer, `ready-for-agent` for work an agent can take, or `ready-for-human`
for work that requires a person. Replace the old readiness label when this
changes. Labels describe readiness, not board Status or completion.

Use the `spec` label for a specification. Attach its tickets as native
sub-issues. Record a blocker on the issue that **must wait**, not on the
prerequisite. For example, with a description in `BODY.md`:

```sh
gh issue create --repo Vankog/langdock-model-configs --parent PARENT \
  --type Task --label needs-triage --title "Issue title" --body-file BODY.md
gh issue edit CHILD --repo Vankog/langdock-model-configs \
  --add-blocked-by PREREQUISITE
```

For an existing child:

```text
gh issue edit PARENT --repo Vankog/langdock-model-configs --add-sub-issue CHILD
```

A parent relationship groups work; it doesn't mean every sibling blocks the
next. Maintain the parent's roadmap when adding, closing or reopening a
child: one node per direct child, solid arrows for native blockers, dashed
arrows for suggested order. Mark completed nodes as done and dropped nodes
as dropped; remove those marks when work resumes. Keep native relationships
authoritative and inspect open children before closing a parent.

## Check and repair membership

An independent issue needs adding to the board. A new sub-issue should join
its parent's board automatically. Check the parent's membership first and
give the workflow time to run before repairing the child.

```sh
gh issue view NUMBER --repo Vankog/langdock-model-configs \
  --json url,parent,blockedBy,subIssues,state,labels,projectItems
gh project view 1 --owner Vankog --format json --jq .url
```

Expect one project entry. In the issue's **Projects** panel, follow the link:
it must open the URL printed by `gh project view`, not just a board with a
matching title. Check for the issue on that board, including archived items.
If archived, restore it instead of creating another. If membership is missing,
add the issue by its full URL, then repeat the issue and board checks:

```text
gh project item-add 1 --owner Vankog --url ISSUE_URL
```

If a different project also appears, confirm the intended membership with
the maintainer before removing anything. For recurring misses, inspect
**Auto-add sub-issues to project** under the board's **Workflows** menu.
Don't recreate the board or refile the issue.

## Claim, review and complete a ticket

| Status | When to use it |
| --- | --- |
| Backlog | An item has just joined the board. |
| Ready | A maintainer has selected work that's ready to start. |
| In progress | A worker has claimed the work. |
| In review | Implementation and evidence are ready for review. |
| Done | The issue is closed. Moving an open issue here is a close action. |

1. Read the ticket, comments, blockers and parent chain. Choose open,
   unclaimed work with the appropriate readiness label. Don't take an
   issue with an open blocker, an open sub-issue or a blocked ancestor.

2. Before implementation, set the ticket's Status to **In progress**.
   Walk its native `parent` links to the root. Set each ancestor's board
   Status to **In progress** too, skipping any already there. Change only
   the ancestor's Status: never reopen a closed ancestor or change its
   labels or other children's cards. Verify each change on the board.

   ```sh
   gh project item-edit 1 --owner Vankog --url ISSUE_URL \
     --field Status --value "In progress"
   ```

3. Use the same command with `--value "In review"` for the ticket when
   ready. Follow the [per-ticket review and handoff][review]. Record which
   acceptance criteria passed, what remains, and links to the evidence.

4. After acceptance, close the issue as completed; the board should move
   it to **Done**. If dropping the issue, record why and close as not
   planned instead. Verify both issue state and card Status, then update
   its parent's roadmap. Don't close an ancestor just because a child closed.

   ```text
   gh issue close NUMBER --repo Vankog/langdock-model-configs --reason completed
   ```

5. Reopening an issue should **not** reset its Status automatically. Check
   the old Status first. To resume work, reopen only the intended issue,
   check that its Status stayed unchanged, clear obsolete resolution labels
   such as `wontfix` or `duplicate`, then claim it as in step 2.

   ```text
   gh issue reopen NUMBER --repo Vankog/langdock-model-configs
   ```

## Verify the board workflows

In the board menu, open **Workflows**. **Item added to project** should set
Status to **Backlog**; **Item closed** should set it to **Done**.
**Item reopened** should be off. **Auto-close issue** should close the
issue when its card moves to **Done**. **Auto-add sub-issues to project**
should be on. Check each trigger and target, not just the enabled count;
leave unrelated workflows alone.

To check the whole cycle without disrupting product work, use a clearly
marked, maintainer-approved verification issue as a new sub-issue of a
parent already on the board. Allow workflows to settle between steps.
Before manually adding anything, verify that the child appears exactly once,
in **Backlog**. Close it and verify **Done**;
reopen it and verify it stays **Done**. Move it to **In progress**, then
**Done**, and verify the issue itself closes without a separate close
command. If it doesn't, close the verification issue explicitly. Remove
the test relationship and card, and record what actually happened.

[repo]: https://github.com/Vankog/langdock-model-configs
[board]: https://github.com/users/Vankog/projects/1
[spec]: https://github.com/Vankog/langdock-model-configs/issues/1
[review]: ../CONTRIBUTING.md#develop-and-review-a-change
