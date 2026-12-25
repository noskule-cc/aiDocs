---
name: update-aidocs
description: Update this project's aiDocs standard files from the upstream aiDocs repository. Use when the user asks to update aiDocs or pull the latest standard.
argument-hint: "[git ref, default: upstream main HEAD]"
---

Pull upstream changes of the aiDocs standard into this project without touching anything the project owns.

## Ownership Contract

Only shipped paths participate at all: `docs/`, `.claude/`, and the root wrapper templates (`AGENTS.md.template`, `CLAUDE.md.template`, `.cursorrules.template`, `.github/copilot-instructions.md.template`). Everything else in the upstream repo is repo-only (its own `README.md`, `AGENTS.md`, CI config, lint config) — never copy it.

Every shipped file classifies into exactly one of:

| Class | Files | On update |
|-------|-------|-----------|
| **Upstream-owned** | UPPERCASE `.md` in `docs/` (incl. `README.md`), `*.template.md` / `*.template`, upstream-shipped files under `.claude/`, tool scripts and `docs/tools/standard-set.json` | apply changes |
| **Project-owned** | Filled template copies (`issue-tracker.md`, `wiki.md`, `skills-and-agents.md`, `tools/jobs.md`, ...), `docs/project-index.md`, project's own docs/skills/agents, `docs/.aidocs-version` | never touch |

**Workflow copies.** `docs/tools/tracker-in-progress.yml` and `docs/tools/docs-lint.yml` are upstream-owned, but the copies under `.github/workflows/` are project-owned. Never touch them. When either upstream file changed, say so in the report so the user can re-copy it.

**Shipped-active skills** (e.g. `documentation`, `validate-docs`) are upstream-owned, but projects may customize them (platform wording, extra rules). That's allowed — the 3-way check below turns upstream changes to a customized skill into a conflict for manual merge instead of an overwrite. When the upstream change is a self-contained addition that the customization doesn't touch, merge it in by hand, keep every local line, and flag it in the report.

## Procedure

1. **Read the stamp** — `docs/.aidocs-version` holds the adopted upstream commit and source URL:

   ```text
   commit: <full sha>
   source: https://github.com/noskule-cc/aiDocs
   updated: YYYY-MM-DD
   ```

   The stamp also holds a `declined:` line for each file the project chose not to have. The format is in the [setup skill](../setup/SKILL.md). Read these lines now: step 6 needs them.

2. **No stamp? Reconstruct the baseline with the blob-history probe.** For each shipped file in the project, hash it EOL-normalized and search upstream history for that exact content:

   ```bash
   h=$(sed 's/\r$//' <file> | git hash-object --stdin)
   git log --all --find-object=$h --format="%h %ad" --date=short   # run in the upstream clone
   ```

   A match ⇒ the file is an unmodified old upstream version (safe to auto-update). No match ⇒ locally modified or project-own. This replaces guessing; after the run, write the stamp so the fallback is never needed again.

3. **Fetch upstream** — clone the source into a temp dir (full history, needed for diffs and the probe). Old ref = stamp commit; new ref = `$ARGUMENTS` or upstream main HEAD.

4. **Apply the migration map first.** These upstream renames and retirements must be treated as lineage, not as a plain delete+add:

   | Legacy name in project | Becomes |
   |------------------------|---------|
   | `docs/CODING_GUIDELINES.md`, `docs/coding-guidelines.md`, the `coding-workflow` / `architecture-rules` / `test-runner` / `test-recommender` skills | retired 2026-09 — see [Method-layer retirement](#method-layer-retirement) below |
   | `docs/SUBAGENTS.md` | replaced by `docs/CREATING_AGENTS.md` |
   | `docs/subagents/VALIDATION.md` + `.claude/agents/validation.md` | split into `.claude/agents/validation-docs.md` + `validation-llm.md` (full-bodied) |
   | `docs/tools/JOBS.md` | rename to `docs/tools/jobs.md` — filled copy; template added alongside |
   | `docs/issue-tracker.md`, `docs/wiki.md` (pre-template era) | already the filled copies — keep as-is; templates added alongside |
   | `docs/subagents/<name>.md` + thin `.claude/agents/<name>.md` wrapper | merge into one full-bodied `.claude/agents/<name>.md` (wrapper frontmatter + doc body) — applies to the project's own agents too |
   | `docs/subagents/index.md` | becomes the filled `docs/skills-and-agents.md` (project-owned registry; links point into `.claude/`) |
   | `docs/subagents/README.md` | replaced by `docs/CREATING_AGENTS.md` |
   | `docs/tools/code-index/` + `.claude/agents/code-analysis.md` | removed 2026-12: the tool imported modules that were never shipped, so it could not run. Delete both, plus the `code-analysis` row in the filled `skills-and-agents.md` and any generated `docs/code-index/` output. A project that repaired the tool for itself keeps its copy as project-owned |
   | filled `.github/copilot-instructions.md` that links `docs/AGENTS.md` | change the link target to `../docs/AGENTS.md`: the old target resolved to `.github/docs/AGENTS.md`, and `check-docs.py` now reports it as a broken link |
   | decline notes kept as prose in `docs/project-index.md` (e.g. a "Standard Docs Not Instantiated" table) | one `declined: <path> \| <reason>` line per file in the stamp, using the path of the standard file. The prose table can then go: propose it, confirm with user. A note that names a file the standard no longer ships (e.g. `design-sync.md`) is not a decline: leave it |
   | root `CODEX.md` | superseded by root `AGENTS.md` (agents.md spec — read natively by Codex, Cursor and others) |
   | `docs/tools/jobs.md` without trigger classes (pre-2026-08 format) | rebuild in the trigger-class format from `docs/tools/jobs.template.md` (per-change / cycle-end column, Cycle-End Binding), preserving the project's own jobs — confirm with user. Not a mere drift notice: `/maintain` cannot dispatch without this format |
   | `.claude/agents/agent-name.template.md` | rename to `.claude/agents/agent-name.md.template` — the `.md` ending made Claude Code load the blueprint as a live agent |
   | filled `docs/issue-tracker.md` with a sprint workflow (Sprint iteration, Sprint Status, estimates; pre-2026-11) | port to the Focus board model of `docs/issue-tracker.template.md`: Focus = milestone, built-in Status with the standard columns, Human action, "blocked by" links, `tracker.py`. The board itself changes too (fields, values, views) — propose the migration, confirm with user. Back up every item's values first: new Status options get new IDs, which clears every Status value and switches off the workflows that pointed at the old ones (re-enable them by hand) |
   | filled `docs/issue-tracker.md` with `Waiting on owner` / `Owner action` (2026-11) | rename the column to `Needs decision` and the field to `Human action`: the field through the API or UI, the Status option **in the board's UI only** (the API gives every option a new ID). Change the Owner view's filter to `has:human-action`, add the `tracker-in-progress` workflow, enable Auto-close issue — propose, confirm with user |
   | filled `docs/README.md` (project-identity page) | replaced by the fixed standard `README.md` (generic orientation routing) — identity lives in the root README, wiki location in `wiki.md`; port anything unique to those homes first, confirm with user |

5. **Compute the delta** — `git diff --name-status <old>..<new>` in the clone. Classify each path by the ownership contract.

6. **Apply, with 3-way safety** — for each upstream-owned change, compare the project copy against the OLD upstream version **ignoring line endings and trailing whitespace** (`diff --strip-trailing-cr -Z`); formatting-only drift is not a conflict:
   - Project copy matches old upstream → apply silently (copy new file / delete removed file)
   - Project copy genuinely differs → **conflict**: show both diffs (their local change, the upstream change), ask before touching
   - File doesn't exist locally → add it, **except**: never add a `*.template.md` / `*.template` whose filled equivalent exists or is declined (templates are instantiate-and-delete; drift is diffed from the upstream clone), and never re-add a file the stamp declines. A stamp without `declined:` lines is the old format: fall back to the project's git history when a missing file may have been deleted on purpose. When the user declines a newly added file, write its `declined:` line, with the reason, to the stamp
   - **`.claude/` is strictly additive**: never overwrite an existing file that differs — always confirm first

7. **Notify on template drift** — when a `*.template.md` changed upstream and the project has a filled copy, don't touch the copy; report the template's upstream old→new diff (from the clone — the template is not present in the project) so the user can port relevant changes manually.

8. **Verify** — run `python docs/tools/check-docs.py`; fix errors the update introduced before proceeding.

9. **Stamp and report** — write the new commit to `docs/.aidocs-version` and keep its `declined:` lines, then summarize: updated / added / deleted / skipped (project-owned) / conflicts / template-drift notices. Recommend `/maintain full` — it surfaces the judgment-level drift (stale filled copies, unported template changes) that the update deliberately cannot touch.

## Method-layer retirement

aiDocs no longer ships a development workflow; method belongs to the project's method stack (see the Method Stack table in `skills-and-agents.md`). The filled `coding-guidelines.md` and activated skills are project-owned and usually customized, so this is a **port, then delete** — never a plain delete.

1. **Find the project-only lines** — diff the filled copy against the template at the stamp commit (`git show <old>:docs/coding-guidelines.template.md | diff --strip-trailing-cr -Z - docs/coding-guidelines.md`). Same for each activated skill against its `SKILL.md.template`. Then read the **template-origin** lines too: a real repo policy that arrived unchanged from the template ("never commit directly to `main`") is invisible in that diff and would vanish with the file — keep it as a rule.
2. **Keep rules, drop steps.** A project fact moves to its home: branching and PR targets → `release.md` / `development.md`; test tiers, commands, path→category mapping → `testing.md`; constraints, ask-the-owner-first areas, done-checks, anti-patterns → `architecture-rules.md`; commands and procedures run against the system → `development.md`. Step sequences, step tracking, stop-and-wait choreography, generic ask-the-user lists and the PR template are method: drop them. No `release.md` → branching goes to `development.md`. Already documented elsewhere → link, don't restate. A rule that was seen on every task only because it lived in the always-read workflow file (e.g. a security-review trigger) keeps its home but gets a pointer row in `architecture-rules.md`, so it doesn't drop out of sight.
3. **Ops repos: order can be the safety property.** Where a sequence protects a live system (snapshot *before* change, verify *before* capture), express it as a precondition rule in `architecture-rules.md`; a numbered command procedure in `development.md` may stay. When unsure whether a line is a safety fact or method, keep it as a rule.
4. **No invented content.** `testing.md` declined and the test skills hold only placeholders → drop them. An unmodified `SKILL.md.template` left in the project is upstream-owned: delete silently.
5. **Forced edits in project-owned files.** The retirement leaves dead references that only the project's files carry, so this migration is the one exception to "never modify project-owned files" — limited to: the Companion-skill line and the "skill auto-reads this file" intro sentence in the filled `architecture-rules.md` (if present); "coding workflow step 8.5" in the filled `tools/jobs.md` (now: pre-PR contract in `AGENTS.md`); the retired rows in `skills-and-agents.md`, any section they leave empty and any "declined" note about them, plus the new Method Stack section from the template; the stamp's `source:` line if it still names the pre-move repo URL. Then sweep the **whole repo** — docs, `.claude/`, root wrappers, code, CI workflows, git hooks, wiki — case-insensitively for `coding-guidelines`, `CODING_GUIDELINES`, `coding-workflow`, `skills/architecture-rules`, `test-runner`, `test-recommender`, `step 8.5`, `10-step`, `10 steps`, and "Step N" references to the old numbering; fix or report each hit. Typical finds: `/test-runner` inside `jobs.md` job details, agent→skill links, a `PER_PROJECT` mirror in a project script. Historical changelog entries stay.
6. **Mirrors and line endings.** Skills mirrored for other tools (`.agents/skills/`, `.codex/`) are usually generated: remove the retired names from the generator's list and regenerate — hand-deleted mirror folders come back on the next sync. Scripted edits must be EOL-aware; exact-match replaces miss on CRLF working trees, so make every replace assert that it matched.
7. **Record the port** — a table, one row per project-only line or tight group: source → new home, or "dropped: method". In a dispatched rollout (agent without a live user) the PR carrying this table is the confirmation the deletions require; the owner merges.

## Rules

- Never modify project-owned files, ever — not even formatting (sole exception: the forced edits named in a migration section)
- Deletions are proposals, not actions: confirm each one
- If the ownership class of a file is ambiguous, treat it as project-owned and report it
