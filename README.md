# aiDocs

A **documentation framework** for AI-assisted development.

For developers using AI coding assistants. Works with any language, platform, or AI tool.

- **Information minimalism** — Document what a seasoned developer or AI agent needs to rebuild the project, and nothing they already know
- **Just-in-time information** — Read indexes upfront, load details only when needed
- **3 documentation levels**
  - **Code** — Intent, rationale, edge cases (docstrings, inline "why" comments)
  - **/docs** — Developer operations (build, test, run, release)
  - **Wiki** — How the software works (features, architecture, domain concepts)
- **Skills** — Lightweight auto-triggered and slash-command actions for Claude Code (job runners, documentation rules)
- **Sub-agents** — Specialized instruction sets for issue writing and documentation validation
- **Tracker setup** — One rerunnable script creates or completes the issue tracker, as a Projects v2 board or plain issues. Tracker and CI setup support GitHub only
- **Jobs registry** — The standard's jobs and the project's own, each with a trigger for when to run it
- **Bring your own method** — aiDocs documents the project and prescribes no development workflow. Task organisation, review, testing discipline and PR shape belong to a method stack; [pstack](https://github.com/michael-denyer/pstack-claude) is the recommended one, never a dependency. The single gate aiDocs adds is the pre-PR documentation contract in [AGENTS.md](docs/AGENTS.md)
- **AI-tool independent** — One entry point for Claude, Copilot, Cursor, and Codex via a single [AGENTS.md](docs/AGENTS.md)


## Quick Start

### Install

Works in fresh and existing projects — installs are **additive**, nothing that already exists gets overwritten.

1. Copy the `docs/` folder into your project
2. Copy the `.claude/` content into your project's `.claude/` (only add files that don't exist yet)
3. Run `/setup` — it walks through the rest in interview form: project info, template instantiation, method stack, and the version stamp (`docs/.aidocs-version`)

Without Claude Code, do step 3 manually: configure `docs/README.md`, create `development.md` / `installation.md` etc. from the templates, rename `.template` files, keep UPPERCASE files as-is.

### Update

Run `/update-aidocs` — it takes the newest release (`/update-aidocs v1.0.0` pins one, `/update-aidocs main` takes the unreleased head), diffs upstream against your version stamp and applies only upstream-owned changes: UPPERCASE standard files and `*.template.md` get updated, your filled copies and project files are never touched, and anything you modified is shown as a conflict before it's touched.

**For AI Assistants:** Start at [docs/AGENTS.md](docs/AGENTS.md)

**For you:** [MANUAL.md](MANUAL.md) — the one-page guide to daily use

**Full Navigation:** See [docs/INDEX.md](docs/INDEX.md)


## Features

### Skills (Claude Code)

Lightweight instructions in `.claude/skills/` that extend Claude Code with project-specific capabilities:

- **Job skills** — Slash commands (`/setup`, `/update-aidocs`, `/validate-docs`, `/maintain`) that run tools with one command
- **Convention skills** — Auto-triggered or invokable rules for documentation (`/documentation`)

Skills coexist with agents: skills handle lightweight auto-triggered actions, agents handle heavy isolated computation. See [CREATING_AGENTS.md](docs/CREATING_AGENTS.md) for the distinction.

### Just-in-Time Documentation

Read indexes upfront, read content only when you reach that situation. Documentation is organized by situation, not by hierarchy — `AGENTS.md` routes you to the right file at the right time.

### Agents and the Pre-PR Contract

- **Pre-PR documentation contract** — Three outcomes that must hold before any PR opens, whatever workflow produced it: discoveries captured on the wiki, docs updated, `/maintain change` clean. See [AGENTS.md](docs/AGENTS.md).
- **Reply style** — Agents pick the lightest medium the content needs (sentences, list, table, Mermaid, throwaway HTML) and write ASD-STE100 sentences. See [AGENTS.md](docs/AGENTS.md#replying-to-the-user).
- **Agents** — Specialized instruction sets for complex domain-specific tasks. Instead of one general-purpose AI handling everything, agents provide focused expertise (issue writing, validation). Full instructions live in `.claude/agents/`; the standard's own are listed in [AGENTS.md](docs/AGENTS.md), the project's own in the registry [skills-and-agents](docs/skills-and-agents.template.md), which routes every AI tool there.

### Documentation Levels

| Level     | Contains                                              | Examples                          |
|-----------|-------------------------------------------------------|-----------------------------------|
| **Code**  | Intent, rationale, edge cases                         | Docstrings, inline "why" comments |
| **/docs** | Developer operations, platform guides                 | Build, test, run, release         |
| **Wiki**  | How software functions, architecture, domain concepts | Features, behavior, system design |

- **Information Minimalism** — Before documenting, pass the 3-question test: Would a skilled developer or AI agent need this? Would the reader get it wrong without this text? Does it duplicate existing content? If it fails any question, don't write it. See [INFORMATION_MINIMALISM.md](docs/INFORMATION_MINIMALISM.md).
- **Behavior vs. Platform** — Documentation separates what the software does (cross-platform requirement) from how it's built on a specific platform. Platform-specific quirks are marked with `// PLATFORM:` — everything else is implicitly a requirement for any implementation. See [DOCUMENTATION_GUIDELINES.md](docs/DOCUMENTATION_GUIDELINES.md).

### Jobs Registry

A central registry of runnable tasks — validation, documentation checks, evals — with a trigger class per job (**per-change** or **cycle-end**). The `/maintain` skill dispatches from the registry: `change` runs diff-scoped checks before each PR, `full` runs the judgment/eval battery at the project's cycle-end event (Focus close, milestone close, or pre-release), incrementally scoped to what changed since the last run. The standard's jobs live in the fixed [tools/STANDARD_JOBS.md](docs/tools/STANDARD_JOBS.md), so an update corrects them; the project's own jobs and its cycle-end binding live in [tools/jobs.md](docs/tools/jobs.template.md). LLMs check both to discover what's available.

### Validation

Mechanical checks run as a script, judgment stays with agents:

- `tools/check-docs.py` — Structural checks (run in CI once the [shipped workflow](.claude/skills/setup/SKILL.md#step-2--apply) is installed): link resolution (case-sensitive), orphan pages, index consistency, template hygiene, standard-set references (every template reachable from `INDEX.md` and `/setup`, every shipped file listed in `tools/standard-set.json`), one name per feature (warnings)
- `validation-docs` — Judgment checks: duplicated knowledge, stale content, wiki structure
- `validation-llm` — Effectiveness test: can a fresh LLM navigate the docs and correctly understand the project? Its triage eval mode scores the answers of the fresh readers that `/maintain full` starts on bug-report-phrased questions (`tools/evals.md`). Its rebuild modes write questions from the code and score what a reader can answer from the wiki alone


## Project Structure

```
.claude/
├── agents/                             # Full agent instructions (auto-discovered by Claude Code,
│   ├── agent-name.md.template          #   readable by any AI tool via the registry)
│   ├── issue-writer.md
│   ├── validation-docs.md
│   └── validation-llm.md
└── skills/                             # Claude Code skills (auto-triggered + slash commands)
    ├── setup/SKILL.md                  # /setup — initial project setup (interview form)
    ├── maintain/SKILL.md               # /maintain — dispatch maintenance jobs (change | full)
    ├── update-aidocs/SKILL.md          # /update-aidocs — pull upstream standard updates
    ├── validate-docs/SKILL.md          # /validate-docs — validate doc structure (forked)
    └── documentation/SKILL.md          # /documentation — documentation writing rules

docs/
├── AGENTS.md                       # LLM entry point, router, pre-PR contract (fixed)
├── INDEX.md                        # Navigation map (fixed)
├── README.md                       # Human entry point: orientation routing (fixed)
├── DOCUMENTATION_GUIDELINES.md     # What/where/how much to document
├── INFORMATION_MINIMALISM.md       # 3-question test
├── architecture-rules.template.md  # Enforceable design principles
├── development.template.md         # Tech stack, patterns, commands
├── feature-map.template.md         # Feature → code routing for triage
├── issue-tracker.template.md       # Issue tracker conventions
├── wiki.template.md                # Wiki setup and configuration
├── changelog.template.md           # Release history template
├── skills-and-agents.template.md   # The project's own skills and agents, routing every AI tool to .claude/
├── CREATING_AGENTS.md              # How to create and register skills and agents
└── tools/
    ├── check-docs.py               # Mechanical structural checks
    ├── docs-lint.yml               # CI workflow for check-docs.py (copied to .github/workflows/ by /setup)
    ├── tracker.py                  # Board state and hygiene (status, check, roadmap, move)
    ├── tracker-setup.py            # Create or complete the tracker setup (GitHub only)
    ├── tracker-in-progress.yml     # CI workflow moving issues to In Progress and Review
    ├── check-issues.py             # Issue hierarchy checks (types, labels, parents, epics, prose order)
    ├── issue-graph.py              # Work graph of an epic (Mermaid, from blocked-by links)
    ├── update-aidocs.py            # Plan and apply an upstream update (used by /update-aidocs)
    ├── standard-set.json           # The shipped files, by class (read by check-docs.py)
    ├── .gitignore                  # Keeps the tools' __pycache__ folders out of the project's commits
    ├── STANDARD_JOBS.md            # The standard's own jobs (fixed)
    ├── tests/                      # Offline tests of the tool scripts (CI)
    ├── evals.template.md           # Triage eval cases (run by /maintain full)
    └── jobs.template.md            # The project's own jobs and cycle-end binding

AGENTS.md.template,                         # Root wrappers pointing each AI tool at
CLAUDE.md.template, .cursorrules.template,  # docs/AGENTS.md — rename to activate.
.github/copilot-instructions.md.template    # AGENTS.md (agents.md spec) covers Codex, Cursor & co.
```

UPPERCASE = framework files (keep as-is) / lowercase = your project content / `*.template.md` = copy and fill, dropping the `.template` suffix


## License

MIT
