# Issue Tracker

Project management using GitHub Issues and Projects v2.

## Conventions

Types, labels, and project fields are discoverable via the GitHub API. These rules aren't:

1. **Use issue types** for classification — not labels. Where the repository lacks a type, use the `type:<name>` labels of [Types without issue types](#types-without-issue-types)
2. **Use labels** for the feature area the issue touches ([Labels](#labels))
3. **Label the feature, not the data.** Most issues need one label
4. **Use the sub-issue feature** to link children to their parent; the [hierarchy](#hierarchy) says which type sits where
5. **Add every issue to the project**, when the project has a board
6. **Set Status** to Backlog on the board unless otherwise stated
7. **Link prerequisites** with GitHub's native "blocked by" relation, never in prose — "what's next", the roadmap and the epic's work graph are built from it
8. **Title format** — imperative verb + concise description. An epic's title names its area ("Backup & Restore"), with no "Epic:" prefix: the Epic type marks it
9. **Link PRs to issues** — `Closes #N` only when the PR leaves nothing owed; when a manual test is still owed it says `Part of #N`, so the issue stays open in Test until the test passes
10. **Branch name** — `<type>/<issue number>-<slug>`, e.g. `feat/123-csv-export`; the first push moves the issue to In Progress
11. **Update wiki** when closing issues that add significant functionality
12. **Sign as an agent** — if you are an AI agent, put your signature on the **first line** of every issue body, issue or PR comment and PR body you draft: `` — 🤖 <model name> (`<model ID>`) ``, with your actual model name and exact model ID. The posting account no longer tells who wrote it; humans never sign


## Hierarchy

Two structures meet in an issue. The **product** (what the system is: the wiki, never finished) is described by the wiki; the **work** (how and when it was built) is described by issues. Labels are the link: filtering by a label gives all work on one feature, without making features into epics.

| Level | Types | Is | Closes when |
|-------|-------|----|-------------|
| **Epic** | Epic | a deliverable increment (an MVP, "iOS port phase 1"); may span several features | its last sub-issue closes, and the owner agrees ("An epic is never a standing section") |
| **Feature** | Feature, Story | one user-visible change; names the wiki page it changes | the page is updated and its acceptance scenarios pass |
| **Task** | Task, Bug, Spike, Refactor, Documentation, Idea | one PR-sized unit | its PR merges |

Epics: yes

`check-issues.py` and `tracker.py check` read this line. A project that does not group its work into epics writes `Epics: no`. Then an issue needs no parent, and the parent parts of rule 2 are not checked. Type and feature label stay required. A project with five open issues rarely needs epics.

Rules, each one checked by `check-issues.py` ([Issue script](#issue-script)):

1. **At most three levels deep**: epic, feature, task, or epic, task, sub-task. GitHub allows deeper nesting; the standard does not
2. **An epic is top level.** With `Epics: yes`, every other issue belongs to an epic: its parent chain ends at one. A bug that fits no epic may stay parentless, but then nothing may sit under it. A feature then sits directly under an epic, never under a feature or a task
3. **Every issue has a type**: the native issue type, or a `type:` label where there are none
4. **Order only through native "blocked by"**, never in prose ("Depends on #5" cannot be read by any tool). Blockers outside the epic or repository are fine
5. **An epic is never a standing section.** It has acceptance criteria and can close; a standing epic (Maintenance) says so with a `Standing: yes` line in its body (the word "standing" elsewhere does not count). An agent proposes closing it, the owner closes it
6. **A feature names its wiki page** in a `Wiki: <page or link>` line. A spike ends in a decision that the affected wiki page links
7. **A feature label per issue**: one, two only when it spans two features equally (see [Labels](#labels))

No estimates: work is ordered by "blocked by" and grouped in a Focus, not sized. A project that does estimate puts them on tasks only and lets parents sum; `check-issues.py` does not check them.

### Types without issue types

Whether a repository has issue types depends on the owner and the repository: an organization defines its own, a user-owned repository may have GitHub's defaults (Task, Bug, Feature) or none, and none of them has an Epic type unless it was added. Check with `gh api graphql -f query='{repository(owner:"<owner>",name:"<name>"){issueTypes(first:20){nodes{name}}}}'`. For every type a repository lacks, fall back to labels, one per type, named like the type in lower case:

`type:epic` · `type:feature` · `type:story` · `type:task` · `type:bug` · `type:spike` · `type:refactor` · `type:documentation` · `type:idea`

`tracker-setup.py` creates the missing ones ([Setup script](#setup-script)); run it once per repository. Everything in this standard that says "type" reads either; an issue may carry the native type, the label, or both, and if it carries both they must agree. `check-issues.py` and `tracker.py` read both. A board view filters on `label:type:epic` instead of `type:Epic`. A project spanning several repositories needs the labels in each: pass `--repo <owner>/<name>` for each.

## Labels

Labels name the **feature** an issue touches, not an organizational concept (types classify). Keep one label set per project, and mirror the product: a label per product feature, so one filter gives all work on it. A feature label has the name of its wiki page `features-<label>` ([Feature names](DOCUMENTATION_GUIDELINES.md#feature-names)). Cross-cutting labels (`SYSTEM` for tooling and CI, `security`) are allowed. They have no page: write `-`.

`[Fill in at setup: the area labels and the wiki pages each covers]`

| Label | Wiki pages |
|-------|------------|
| `<name>` | `features-<name>` |

A feature is not an epic: an epic is a deliverable increment that closes, a label stays. `check-issues.py` takes every label except `type:` labels and GitHub's nine defaults (`bug`, `documentation`, `duplicate`, `enhancement`, `good first issue`, `help wanted`, `invalid`, `question`, `wontfix`) as a feature label; pass `--exempt-label` for others that are not features.


## Board

Built for one developer working with AI agents: no time-boxed sprints, no estimates. Work is grouped by scope (a **Focus**), ordered by dependencies, and the board tells an agent what it may pick up next.

### Fields

| Field     | Type          | Options / purpose |
|-----------|---------------|-------------------|
| Status    | Single select | The built-in field, so GitHub's "Item closed" workflow sets Done. Columns below |
| Priority  | Single select | High, Medium, Low |
| Human action | Single select | What a human has to do, by the time it costs: **Decide** (answer questions, minutes, anywhere), `[Device check]` (a quick manual test), `[Real-world event]` (a test that needs an outing, e.g. a workout — collect several, then organise one); name the test options for the project |

Enable the project workflows **Item closed** (→ Done), **Pull request merged** (→ Done), **Pull request linked to issue** (→ Review), **Item added to project** (→ Backlog), **Auto-close issue** (Done → close) and **Auto-add sub-issues to project**. Change Status options in the board's field settings or with `tracker-setup.py`. An API update (`updateProjectV2Field`) keeps an option's ID only when you send that option with its `id`. An option sent without one gets a new ID. An option left out is deleted.

### Status columns

| Column               | Means |
|----------------------|-------|
| **Backlog**          | Ideas, future work, unprioritized |
| **Refine**           | Needs refinement or a precondition before it is actionable |
| **Ready**            | Refined; actionable once nothing blocks it |
| **In Progress**      | Being worked on; set by the first push of the issue's branch |
| **Needs decision**   | Stopped on a decision only a human can make; Human action is Decide and the issue holds the questions as a numbered list |
| **Review**           | PR open |
| **Test**             | Merged; a manual test is still owed (see [Manual test](#manual-test)) |
| **Done**             | Nothing owed |

Who moves an issue:

| Move | By |
|------|----|
| → In Progress | the `tracker-in-progress` workflow, on the first push of `<type>/<N>-<slug>` |
| → Review | the `tracker-in-progress` workflow when the PR opens (GitHub's "Pull request linked to issue" needs `Closes #N`) |
| → Done | merge of a PR that says `Closes #N` (closes the issue, Item closed sets Done) |
| → Test | the agent, `tracker.py set <N> Test --action <kind>`, with `Part of #N` in the PR |
| Test → Done | the human, by dragging the card; Auto-close closes the issue |
| → Needs decision | the agent, `tracker.py set <N> "Needs decision"`, with the questions in a comment |

Closed always means Done: a closed issue never sits in Test. A card dragged by hand keeps its Human action; `tracker.py check --fix` clears it.

### Work waiting for a human

An issue that needs a human is in **Needs decision** (Human action Decide) or in **Test** (Human action names the kind of test). Human action is cleared when the item leaves those columns. An agent that moves an issue to Needs decision @-mentions the owner in the comment with the numbered questions, so the owner is notified; it does not assign the issue. The Human view groups everything by Human action: decisions first, real-world events last, so the owner sees when enough have gathered to organise one.

### Focus

A Focus is a scope-bounded batch of work: the epics' issues to finish next, plus everything that turns up while doing them. It has no fixed duration. It is a GitHub **milestone**.

- **One Focus open at a time.** The open milestone is the current Focus
- **Name** — `<short goal>`, e.g. "Ramp test rework, round 2"; the description states the goal and is kept current, so the next session (human or agent) starts from it
- **Plan** — pick issues (not epics) whose blockers are done or in the same Focus; set their milestone and move them to Ready
- **Capture** — a bug, task or follow-up found while working gets the Focus milestone when it must be solved for the goal; otherwise Backlog, outside the Focus
- **Close** — when every issue in it is closed and its manual tests are done (or moved, with a note, to the next Focus). Closing a Focus is the cycle-end event that runs `/maintain full`

### Roadmap

Prerequisite order comes from "blocked by" links between issues; an epic is blocked through its sub-issues. Ready + no open blocker = can be picked up. GitHub's Roadmap layout needs dates and draws no dependencies, so `tracker.py roadmap` prints the graph instead: open epics and every linked issue as Mermaid, to paste where it is needed (issues render Mermaid). The wiki describes the product, not its project management.

### Manual test

An issue in **Test** carries a `## Manual test` section, in its body or a comment:

- The PRs it covers and why no automated test or emulator covers it
- **Human action** set on the board, so tests needing a real-world event are batched into one
- The device and setup
- Numbered steps, each with its **Expected:** result

### Views

`tracker-setup.py` creates these views with their layout, filter, grouping and sorting. No API changes the grouping or sorting of a view that exists: set them by hand. Add the Sub-issues progress column to the Epics view by hand.

| View    | Layout | Filter | Purpose |
|---------|--------|--------|---------|
| Backlog | Table  | `-status:Done` | Everything open |
| Refine  | Table  | `status:Refine`, grouped by Parent issue | Where questions and uncertainty are; each card ends with its open question |
| Epics   | Table  | `type:Epic -status:Done`, with Sub-issues progress | The big picture |
| Bugs    | Table  | `type:Bug -status:Done`, sorted by Priority | Rank all bugs |
| Ready   | Table  | `status:Ready no:milestone`, sorted by Priority | The pool the next Focus is picked from |
| Focus   | Board  | `has:milestone -status:Done` | What is being done now; a closed Focus leaves nothing open behind, so the filter never needs updating |
| Human   | Table  | `has:human-action`, grouped by Human action | Work waiting for a human |

### Board script

`python docs/tools/tracker.py <command>`. The board is `--project <owner>/<number>`, else `$TRACKER_PROJECT`, else the repository variable `TRACKER_PROJECT`; the repository is `--repo`, else `$GITHUB_REPOSITORY`, else the clone's own. Columns and fields are found by name, so no IDs are needed:

| Command   | Shows |
|-----------|-------|
| `status`  | Work waiting for a human by Human action, the current Focus by column, Ready-and-unblocked issues outside it — run at the start of a session |
| `check`   | Rule violations: closed but not Done, open but off the board, Test without a Manual test section, Human action missing or left set, more than one open Focus, Ready but blocked, and with `Epics: yes` issues without an epic. `--fix` clears a Human action left set |
| `roadmap` | Mermaid dependency graph; `--out <file>` writes it |
| `set <N> <column> [--action <kind>]` | Moves an issue and sets or clears Human action to match; adds it to the board if missing |
| `start <N>` / `review <N>` | Moves an issue to In Progress / Review unless it is already further along |

`docs/tools/tracker-in-progress.yml` runs `start` on every new branch and `review` when its PR opens. It needs its copy in `.github/workflows/`, the repository variable `TRACKER_PROJECT` (`<owner>/<number>`) and the secret `PROJECT_TOKEN`, a token that can write the board. `tracker-setup.py` makes the copy and sets the variable. Store the secret by hand. The built-in `GITHUB_TOKEN` reaches only the repository, and an organization's board is not part of it. A fine-grained token: resource owner = the board's owner, the repository only, Issues read, organization permission Projects read and write.

## Setup script

`python docs/tools/tracker-setup.py` creates, completes or repairs the tracker setup. Rerun it at any time. It supports GitHub only.

The plan run compares GitHub with this document and changes nothing. `--apply` adds what is missing and prints the result.

It sets up a board when `--project`, `$TRACKER_PROJECT` or the repository variable `TRACKER_PROJECT` names one, or with `--create-board`. Without a board it creates only the `type:` and feature labels. Feature labels come from the [Labels](#labels) table. A board needs the `gh` scope `project` (`gh auth refresh -s project`). GitHub links a board only to repositories of the board's owner, so a board of another owner stays unlinked. Priority and Human action must be fields of the board: `tracker.py` does not read an organization's issue field of the same name.

| Flag | Effect |
|------|--------|
| `--apply` | Adds what is missing |
| `--repo <owner>/<name>` | The repository; default as for `tracker.py`. The workflow file and the Labels table are always this clone's |
| `--project <owner>/<number>` | The board |
| `--create-board "<title>"` | Creates a board under the repository's owner and links it, when none is named. When `TRACKER_PROJECT` names a board with another title, the board is `differs` and nothing on it changes |
| `--test-kind <name>` | A Human action option for a kind of manual test; repeatable |
| `--reset-views` | With `--apply`, rewrites a view whose filter or layout differs |

| State | Means |
|-------|-------|
| `ok` | As this document says |
| `missing` | `--apply` adds it |
| `differs` | Present but not as this document says; change it by hand. `--reset-views` rewrites a view |
| `manual` | No API can set it, or the script cannot know the value; do it by hand |

`--apply` never deletes or renames what you made, with two exceptions that keep the ID. The Status option "Todo" becomes "Backlog". An unfiltered "View 1" becomes the Backlog view when there is none. Extra Status options and views stay, each option behind the one it followed.

No API shows a workflow's target column. Confirm by hand that **Pull request linked to issue** sets Review and **Item added to project** sets Backlog.

Exit 0: every item is `ok`. Exit 1: something is left, `manual` items included. Exit 2: GitHub could not be read, or the repository is not on GitHub.

## Issue script

`python docs/tools/check-issues.py [--repo <owner>/<name> ...]` reads the issues over the API (no board needed; repeat `--repo` for a project spanning repositories) and exits 2 when it could not read the issues (an unreadable API, a repository not found, a `--repo` that is not `<owner>/<name>`) and exits 1 on:

- an issue without a type, with an unknown or conflicting one, or without a feature label (an epic without one only warns; more than two labels warns)
- an epic with a parent, nesting deeper than three levels
- unless the document says `Epics: no` ([Hierarchy](#hierarchy)): a non-bug without a parent, a feature under anything but an epic, an issue whose parent chain does not end at an epic
- an epic without acceptance criteria (and without a `Standing: yes` line; code and comments do not count for either); a closed epic with open sub-issues at any depth; it warns when every sub-issue of an open epic, at any depth, is closed, or when it has none, and when an issue's parent is in a repository that was not read
- "Depends on #n" / "Blocked by #n" / "Blocks #n" in prose with no native link (code and comments are ignored)
- a Feature naming no wiki page: a warning, an error with `--require-wiki`

Issue state is not in any diff, so it is not a `/maintain change` job: the `issue-writer` agent runs it after creating issues, and `/maintain full` runs it at cycle end.

`python docs/tools/issue-graph.py <epic> [--repo <owner>/<name>] [--write]` renders the epic's sub-issues and their blocked-by links as a Mermaid flowchart (feature groups its tasks; arrow: blocker to blocked). `--write` puts it into the epic's body between two marker lines, the HTML comments work-graph:start and work-graph:end, replacing the previous graph; never draw it by hand. `--write` changes nothing outside the markers. It does not parse Markdown, so it refuses whenever a full marker comment occurs anywhere else in the body, code included. In a body without a real section, a whole section quoted at column 0 is taken for the real one. To write about the markers in an issue, name them without the comment brackets, as `work-graph:start`. Rerun it after the links change. It exits 2, like `check-issues.py`, when it could not finish (GitHub unreadable, epic not found, `--write` refused).
