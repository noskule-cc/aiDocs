#!/usr/bin/env python3
"""Structural documentation checks for aiDocs-based projects (issue #33).

Single entry point, stdlib only. Exit 1 on errors, 0 otherwise (warnings
don't fail the build). Runs identically in a consuming project and in the
aiDocs standard repo: standardized per-project filenames that only exist
after /setup are reported as warnings, never errors.

Usage: python docs/tools/check-docs.py [--root <repo-root>]
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

MANIFEST = "docs/tools/standard-set.json"
STAMP = "docs/.aidocs-version"
STANDARD_JOBS = "docs/tools/STANDARD_JOBS.md"

# Entry points and registries are never orphans.
NON_ORPHANS = {"INDEX.md", "AGENTS.md", "README.md", "project-index.md",
               "skills-and-agents.md"}

SKIP_DIRS = {".venv", "venv", "__pycache__", "node_modules", "site-packages"}

# Feature-map entry points are verified against these source files.
SOURCE_EXT = {".kt", ".kts", ".java", ".swift", ".ts", ".tsx", ".js",
              ".jsx", ".py", ".cs", ".go", ".rs", ".cpp", ".cc", ".c",
              ".h", ".m", ".mm", ".dart", ".rb", ".php", ".vue"}
SOURCE_SKIP = SKIP_DIRS | {".git", "build", "dist", "out", "target",
                           ".gradle", ".idea", "docs"}


def md_files(base: Path):
    for md in base.rglob("*.md"):
        if not SKIP_DIRS & set(md.parts):
            yield md

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
HEADING_RE = re.compile(r"^ {0,3}#{1,6}\s+(.*?)\s*$")

errors, warnings = [], []


def error(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def find_cased(root: Path, parts):
    """Walk parts down from root, matching each name case-insensitively.
    Returns (path on disk or None, True if every part matched exactly).
    Works the same on every file system, so a miscased link is a casing
    error on Linux too."""
    cur, exact = root, True
    for part in parts:
        try:
            names = os.listdir(cur)
        except OSError:
            return None, exact
        if part in names:
            cur = cur / part
            continue
        hits = [n for n in names if n.lower() == part.lower()]
        if not hits:
            return None, exact
        cur, exact = cur / hits[0], False
    return cur, exact


def rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def load_manifest(root: Path):
    """The standard set, or None after reporting why it cannot be read."""
    path = root / MANIFEST
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        fixed, templates, per_project = (
            manifest["fixed"], manifest["templates"], manifest["per_project"])
        if not (isinstance(fixed, list) and isinstance(templates, dict)
                and isinstance(per_project, list)):
            raise ValueError("expected fixed: list, templates: object, "
                             "per_project: list")
    except (OSError, ValueError, KeyError) as exc:
        error(f"{MANIFEST}: cannot read the standard set ({exc!r})")
        return None
    return manifest


def per_project_paths(manifest) -> set:
    """Repo-relative paths /setup creates: instantiated templates plus the
    files it creates without one."""
    return set(manifest["templates"].values()) | set(manifest["per_project"])


def per_project_names(manifest) -> set:
    """The per-project paths under docs/, relative to docs/."""
    return {n.removeprefix("docs/") for n in per_project_paths(manifest)
            if n.startswith("docs/")}


def load_declines(root: Path, manifest) -> dict:
    """Files this project declined: path -> reason, from the `declined:` lines
    of the stamp (issue #45). A line is `declined: <path> | <reason>`. The path
    is one the standard knows. Every bad line is reported and left out. Without
    a stamp (the standard repo) nothing is declined."""
    try:
        text = (root / STAMP).read_text(encoding="utf-8")
    except OSError:
        return {}
    known = set(manifest["fixed"]) | per_project_paths(manifest)
    declines = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.startswith("declined:"):
            continue
        where = f"{STAMP}:{lineno}"
        path, _, reason = line.removeprefix("declined:").partition("|")
        path, reason = path.strip(), reason.strip()
        if not path or not reason:
            error(f"{where}: declined line needs a path and a reason, as "
                  f"'declined: <path> | <reason>'")
        elif path in manifest["templates"]:
            error(f"{where}: declined path '{path}' is a template - decline "
                  f"its filled path '{manifest['templates'][path]}'")
        elif path not in known:
            error(f"{where}: declined path '{path}' is not in the standard "
                  f"set ({MANIFEST})")
        else:
            declines[path] = reason
    return declines


def link_sources(root: Path, manifest):
    """(file, directory it sits in after /setup) for every file whose links
    are checked: docs/, .claude/, the root files and the wrapper templates."""
    sources = [(md, md.parent) for md in md_files(root / "docs")]
    claude = root / ".claude"
    if claude.is_dir():
        for p in sorted(claude.rglob("*")):
            parts = p.relative_to(root).parts
            if (p.is_file() and p.name.endswith((".md", ".md.template"))
                    and not SKIP_DIRS & set(parts) and parts[1] != "worktrees"):
                sources.append((p, p.parent))
    for name in ("README.md", "MANUAL.md"):
        if (root / name).is_file():
            sources.append((root / name, root))
    for tpl, filled in manifest["templates"].items():
        if tpl.startswith("docs/"):
            continue
        for name in (tpl, filled):  # the template upstream, its copy after /setup
            if (root / name).is_file():
                sources.append((root / name, (root / filled).parent))
    return sources


def slug(heading: str) -> str:
    """GitHub's anchor for a heading: lowercase, link text kept, tags and
    punctuation dropped (hyphens and underscores stay), spaces to hyphens."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"<[^>]+>", "", re.sub(r"\s+#+$", "", text)).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors_of(path: Path) -> set:
    """Anchors a link into path can use: heading slugs (a repeated heading
    gets -1, -2, ...) and explicit id or name attributes."""
    text = path.read_text(encoding="utf-8", errors="replace")
    seen, found, in_fence = {}, set(re.findall(r'(?:id|name)="([^"]+)"', text)), False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        match = None if in_fence else HEADING_RE.match(line)
        if match:
            base = slug(match.group(1))
            count = seen.get(base, 0)
            seen[base] = count + 1
            found.add(base if count == 0 else f"{base}-{count}")
    return found


def check_links(root: Path, manifest, declines):
    """Every relative link resolves, with exact casing. Returns the docs
    pages that something links to."""
    docs = root / "docs"
    per_project = per_project_paths(manifest)
    linked, anchors = set(), {}
    for md, base in link_sources(root, manifest):
        in_fence = False
        for lineno, line in enumerate(
                md.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
            if in_fence:
                continue
            for target in LINK_RE.findall(line):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                target, _, anchor = target.partition("#")
                where = f"{rel(root, md)}:{lineno}"
                if not target:
                    dest = md
                else:
                    dest = Path(os.path.normpath(base / target))
                if not dest.is_relative_to(root):
                    continue  # outside the repo (e.g. ../../wiki GitHub URL)
                found, exact = find_cased(root, dest.relative_to(root).parts)
                if found:
                    if not exact:
                        error(f"{where}: link '{target}' differs in casing "
                              f"from the file on disk")
                    if found.is_relative_to(docs):
                        linked.add(rel(docs, found))
                    if (anchor and found.is_file()
                            and found.name.endswith((".md", ".md.template"))):
                        if found not in anchors:
                            anchors[found] = anchors_of(found)
                        if unquote(anchor).lower() not in anchors[found]:
                            error(f"{where}: anchor '#{anchor}' not found in "
                                  f"{rel(root, found)}")
                elif rel(root, dest) in declines:
                    pass  # the project chose not to have this file
                elif rel(root, dest) in per_project:
                    warn(f"{where}: '{target}' not created yet "
                         f"(standardized per-project file - run /setup)")
                else:
                    error(f"{where}: broken link '{target}'")
    return linked


def check_orphans(docs: Path, linked: set):
    """Every docs page is reachable from some other page."""
    for md in md_files(docs):
        r = md.relative_to(docs).as_posix()
        if r in NON_ORPHANS or r in linked or ".template." in md.name:
            continue
        if r.startswith(("features/", "project/", "testing/")):
            continue  # collections, reached via their own conventions
        warn(f"docs/{r}: orphan - not linked from any other doc")


def standard_names(manifest):
    """(skills, agents) the standard ships: the ones its manifest lists as fixed."""
    skills, agents = set(), set()
    for path in manifest["fixed"]:
        skill = re.fullmatch(r"\.claude/skills/([^/]+)/SKILL\.md(?:\.template)?", path)
        agent = re.fullmatch(r"\.claude/agents/([^/]+)\.md", path)
        if skill:
            skills.add(skill[1])
        if agent:
            agents.add(agent[1])
    return skills, agents


def check_registration(root: Path, docs: Path, manifest):
    """Every agent and active skill is registered. A standard one (the manifest
    lists it as fixed) is named in docs/AGENTS.md, which upstream owns. Any
    other is named in the project registry docs/skills-and-agents.md; the
    standard repo only carries the template, which serves as fallback."""
    standard_skills, standard_agents = standard_names(manifest)
    upstream = docs / "AGENTS.md"
    upstream_text = (upstream.read_text(encoding="utf-8", errors="replace")
                     if upstream.is_file() else None)
    registry = docs / "skills-and-agents.md"
    if not registry.exists():
        registry = docs / "skills-and-agents.template.md"
    if not registry.exists():
        error("docs/skills-and-agents.md missing (and no template)")
        return
    text = registry.read_text(encoding="utf-8", errors="replace")
    reg_name = rel(root, registry)

    def unregistered(name, standard, filename=None):
        """Where the name is missing from, or None."""
        if standard:
            if upstream_text is None or name in upstream_text:
                return None  # a missing AGENTS.md is reported by the standard-set rule
            return "docs/AGENTS.md"
        in_text = name in text or (filename and filename in text)
        return None if in_text else reg_name

    agents_dir = root / ".claude" / "agents"
    if agents_dir.is_dir():
        for agent in agents_dir.glob("*.md"):
            if ".template" in agent.name:
                continue
            where = unregistered(agent.stem, agent.stem in standard_agents, agent.name)
            if where:
                error(f".claude/agents/{agent.name}: not listed in {where}")
    skills_dir = root / ".claude" / "skills"
    if skills_dir.is_dir():
        for pattern, kind in (("*/SKILL.md", "active skill"),
                              ("*/SKILL.md.template", "template skill")):
            for skill in skills_dir.glob(pattern):
                name = skill.parent.name
                where = unregistered(name, name in standard_skills)
                if where:
                    error(f".claude/skills/{name}: {kind} not listed in {where}")


def table_names(text: str):
    """(line number, names) of each table row: the names its first cell gives
    as backticked words (with or without a leading slash) or as the path of a
    linked skill or agent file."""
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cell = line.strip().strip("|").split("|")[0]
        names = set(re.findall(r"`/?([\w-]+)`", cell))
        names |= set(re.findall(r"\.claude/(?:skills|agents)/([\w-]+)", cell))
        yield lineno, names


def standard_job_names(root: Path):
    """The jobs STANDARD_JOBS.md lists, by the text of their first cell."""
    path = root / STANDARD_JOBS
    if not path.is_file():
        return set()
    names = set()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.lstrip().startswith("|"):
            names.add(job_name(line))
    return names - {"", "job"} - {n for n in names if set(n) <= set("-: ")}


def job_name(row: str) -> str:
    """The job a table row names: its first cell without the link, lower case."""
    cell = row.strip().strip("|").split("|")[0]
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell).strip().lower()


def check_standard_rows_in_project_files(root: Path, docs: Path, manifest):
    """A project with the stamp still lists a standard job, skill or agent in
    its own registry: the row now lives upstream (issue #84). Warning only."""
    if not (root / STAMP).exists():
        return
    skills, agents = standard_names(manifest)
    registry = docs / "skills-and-agents.md"
    if registry.is_file():
        for lineno, names in table_names(registry.read_text(encoding="utf-8", errors="replace")):
            for name in sorted(names & (skills | agents)):
                warn(f"docs/skills-and-agents.md:{lineno}: '{name}' is a standard "
                     f"{'skill' if name in skills else 'agent'}; its row now lives in "
                     f"docs/AGENTS.md and can be removed here")
    jobs = docs / "tools" / "jobs.md"
    standard_jobs = standard_job_names(root)
    if jobs.is_file() and standard_jobs:
        for lineno, line in enumerate(
                jobs.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.lstrip().startswith("|") and job_name(line) in standard_jobs:
                warn(f"docs/tools/jobs.md:{lineno}: '{job_name(line)}' is a standard job; "
                     f"its row and Job Details now live in {STANDARD_JOBS} and can be "
                     f"removed here")


def check_feature_map(root: Path, docs: Path):
    """Entry points named in feature-map.md still resolve in the source tree
    (issue #35): a stale anchor becomes a CI failure, not a quarterly
    discovery. Backticked names in the 'Entry point' column are split on
    dots and each segment must appear in some source file."""
    fmap = docs / "feature-map.md"
    if not fmap.exists():
        return
    wanted = {}  # identifier segment -> [(lineno, raw entry point)]
    for lineno, line in enumerate(
            fmap.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or set(cells[1]) <= set("-: "):
            continue  # separator row or malformed
        for ident in re.findall(r"`([^`]+)`", cells[1]):
            if "[" in ident:
                continue  # unfilled placeholder
            base = re.split(r"[(<]", ident)[0]
            for seg in re.split(r"[.:#/]", base):
                if seg.strip():
                    wanted.setdefault(seg.strip(), []).append((lineno, ident))
    unresolved = set(wanted)
    for src in root.rglob("*"):
        if not unresolved:
            break
        if src.suffix not in SOURCE_EXT or SOURCE_SKIP & set(src.parts):
            continue
        try:
            text = src.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        unresolved = {n for n in unresolved if n not in text}
    for name in sorted(unresolved):
        for lineno, ident in wanted[name]:
            error(f"docs/feature-map.md:{lineno}: entry point '{ident}' - "
                  f"'{name}' not found in any source file (stale anchor?)")


# Where each artifact names a feature; `{name}` is the name itself.
FEATURE_SOURCES = {
    "wiki": "wiki page features-{name}",
    "labels": "docs/issue-tracker.md",
    "feature map": "docs/feature-map.md",
    "verify": ".claude/skills/verify/features/{name}.md",
}


def table_cells(line: str):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def wiki_folder(root: Path, pointer: str):
    """The first folder docs/wiki.md names that holds feature pages, or None."""
    for token in re.findall(r"(?:\.{1,2}/|[\w.-]+/)[\w./-]*", pointer):
        folder = root / token
        try:
            if folder.is_dir() and any(folder.glob("features-*.md")):
                return folder
        except OSError:
            continue
    return None


def label_feature_names(tracker: str) -> set:
    """Labels of the `## Labels` table whose Wiki pages cell names a feature
    page. A cross-cutting label has no such page, a `<name>` is unfilled."""
    section = re.search(r"(?ms)^## Labels[ \t]*$(.*?)(?=^## |\Z)", tracker)
    names, header = set(), None
    for line in (section[1] if section else "").splitlines():
        if not line.startswith("|"):
            header = None
            continue
        cells = table_cells(line)
        if header is None:
            header = cells
            continue
        row = dict(zip((h.lower() for h in header), cells))
        pages = next((cell for name, cell in row.items() if name.startswith("wiki page")), "")
        if "features-" in pages:
            label = row.get("label", "")
            names.update(n for n in re.findall(r"`([^`]+)`", label) or [label]
                         if n and not n.startswith("<"))
    return names


def map_feature_names(fmap: str) -> set:
    """Every features-<name> a feature map row links, read from the Behavior
    column when the table has one."""
    names, column = set(), None
    for line in fmap.splitlines():
        if not line.lstrip().startswith("|"):
            column = None
            continue
        cells = table_cells(line)
        if column is None:
            column = cells.index("Behavior") if "Behavior" in cells else slice(None)
            continue
        linked = cells[column] if isinstance(column, slice) else cells[column:column + 1]
        names.update(name.rstrip(".-").removesuffix(".md")
                     for name in re.findall(r"(?<![\w-])features-([\w.-]+)", " ".join(linked)))
    return names


def feature_names(root: Path, docs: Path) -> dict:
    """Artifact -> the feature names it uses. An artifact the project does not
    have, or a wiki that is not readable here, gives an empty set."""
    def read(path):
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    wiki = wiki_folder(root, read(docs / "wiki.md"))
    return {
        "wiki": {p.stem.removeprefix("features-") for p in wiki.glob("features-*.md")}
                if wiki else set(),
        "labels": label_feature_names(read(docs / "issue-tracker.md")),
        "feature map": map_feature_names(read(docs / "feature-map.md")),
        "verify": {p.stem for p in (root / ".claude/skills").glob("verify*/features/*.md")
                   if p.stem.lower() not in ("readme", "index") and not p.stem.startswith("_")},
    }


def check_feature_names(root: Path, docs: Path):
    """One name per feature (issue #117). The wiki page name is the anchor,
    the label name when the wiki is not readable. Warnings only: a project
    with older names must not fail CI on an update."""
    names = feature_names(root, docs)
    anchor = next((a for a in ("wiki", "labels") if names[a]), None)
    if anchor is None:
        if names["feature map"] or names["verify"]:
            warn("feature names are not checked: no wiki page 'features-*' is readable and the Labels "
                 "table of docs/issue-tracker.md names none (DOCUMENTATION_GUIDELINES.md, Feature names)")
        return
    known = {n.lower() for n in names[anchor]}
    for artifact, found in names.items():
        for name in sorted(found):
            if name.lower() in known:
                continue
            missing = (f"wiki page 'features-{name}'" if anchor == "wiki"
                       else f"feature label '{name}' in docs/issue-tracker.md")
            warn(f"{FEATURE_SOURCES[artifact].format(name=name)}: feature '{name}' has no "
                 f"{missing} (one name per feature: DOCUMENTATION_GUIDELINES.md, Feature names)")


def check_standard_references(root: Path, manifest):
    """Every shipped docs template is referenced from INDEX.md and the setup
    skill, so a new standard file cannot be orphaned inside the standard
    itself (issue #38). Runs only in the standard repo, where a missing
    INDEX.md or setup skill is an error. Consuming projects delete the
    templates on instantiation."""
    if (root / STAMP).exists():
        return
    sources = {}
    for name in ("docs/INDEX.md", ".claude/skills/setup/SKILL.md"):
        path = root / name
        if path.is_file():
            sources[name] = path.read_text(encoding="utf-8", errors="replace")
        else:
            error(f"{name}: missing - cannot check that the templates are "
                  f"referenced")
    index_text = sources.get("docs/INDEX.md")
    setup_text = sources.get(".claude/skills/setup/SKILL.md")
    for tpl, filled_path in manifest["templates"].items():
        if not tpl.startswith("docs/"):
            continue
        filled = Path(filled_path).name
        stem = filled.rsplit(".", 1)[0]
        if index_text is not None and filled not in index_text:
            error(f"{tpl}: filled name '{filled}' not referenced "
                  f"in docs/INDEX.md")
        if setup_text is not None and stem not in setup_text:
            error(f"{tpl}: '{stem}' not referenced in the setup skill")


def check_situational_table(root: Path, docs: Path, manifest, declines):
    """A backticked .md path in the docs/AGENTS.md situational table names a
    file that exists or one /setup creates. Only that table is checked."""
    agents = docs / "AGENTS.md"
    if not agents.is_file():
        return
    names = per_project_names(manifest) | {
        n.removeprefix("docs/") for n in declines if n.startswith("docs/")}
    in_section = False
    for lineno, line in enumerate(
            agents.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if line.startswith("#"):
            in_section = line.lstrip("# ").strip() == "Situational References"
        if not (in_section and line.lstrip().startswith("|")):
            continue
        for token in re.findall(r"`([^`\s]+\.md)`", line):
            if (token not in names and not (docs / token).is_file()
                    and not (root / token).is_file()):
                error(f"docs/AGENTS.md:{lineno}: '{token}' names no file "
                      f"and is not a per-project file")


def check_template_copies(root: Path, docs: Path):
    """Templates are instantiate-and-delete: never next to their filled copy."""
    for area in (docs, root / ".claude"):
        if not area.is_dir():
            continue
        for tpl in area.rglob("*.template*"):
            filled = tpl.with_name(tpl.name.replace(".template", ""))
            if filled.exists():
                error(f"{rel(root, tpl)}: template coexists with its filled "
                      f"copy {filled.name} - delete the template "
                      f"(instantiate-and-delete)")


def shipped_files(root: Path) -> set:
    """Repo-relative paths of the files that ship: tracked files under docs/
    and .claude/, plus root and .github/ *.template files."""
    paths = None
    if (root / ".git").exists():
        try:
            paths = set(subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z"],
                capture_output=True, text=True, check=True,
            ).stdout.split("\0")) - {""}
        except (OSError, subprocess.CalledProcessError):
            pass  # no usable git: walk the tree instead
    if paths is None:
        paths = {rel(root, p) for p in root.rglob("*")
                 if p.is_file() and not SKIP_DIRS & set(p.parts)}
    return {p for p in paths
            if p.startswith(("docs/", ".claude/"))
            or (p.endswith(".template") and p.count("/") == 0)
            or (p.endswith(".template") and p.startswith(".github/")
                and p.count("/") == 1)}


# A script and the scripts that import it: declining the first breaks the rest.
IMPORTED_BY = {
    "docs/tools/tracker.py": ("docs/tools/check-issues.py", "docs/tools/issue-graph.py",
                              "docs/tools/tracker-setup.py"),
}


def check_standard_set(root: Path, manifest, declines):
    """The manifest and the tree list the same files (issue #81). In the
    standard repo any difference is an error. A consuming project (it has the
    stamp) keeps the shipped files out of sync on purpose: a missing file is a
    warning unless the project declined it (issue #45), and a declined file
    that exists is an error."""
    if not (root / STAMP).exists():
        listed = set(manifest["fixed"]) | set(manifest["templates"])
        for path in sorted(listed):
            if not (root / path).is_file():
                error(f"{MANIFEST}: '{path}' is listed but missing from the tree")
        for path in sorted(shipped_files(root) - listed):
            error(f"{path}: shipped file not listed in {MANIFEST}")
        return
    for path, reason in sorted(declines.items()):
        if (root / path).exists():
            error(f"{STAMP}: '{path}' is declined ({reason}) but exists - "
                  f"delete the file or remove the decline")
    for path, users in IMPORTED_BY.items():
        kept = [u for u in users if u not in declines]
        if path in declines and kept:
            error(f"{STAMP}: '{path}' is declined but {', '.join(kept)} import "
                  f"it - remove the decline, or decline them too")
    for path in manifest["fixed"]:
        if not (root / path).is_file() and path not in declines:
            warn(f"{path}: standard file missing - run /update-aidocs, or "
                 f"record the decline in {STAMP}")
    for tpl, filled in manifest["templates"].items():
        if not any((root / p).is_file() for p in (tpl, filled)) \
                and filled not in declines:
            warn(f"{filled}: not created from {tpl} - run /setup, or "
                 f"record the decline in {STAMP}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".", help="repo root (default: cwd)")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    docs = root / "docs"
    if not docs.is_dir():
        print(f"error: no docs/ under {root}", file=sys.stderr)
        return 1

    manifest = load_manifest(root)
    if manifest is None:
        print(f"ERROR {errors[0]}")
        return 1

    declines = load_declines(root, manifest)
    linked = check_links(root, manifest, declines)
    check_orphans(docs, linked)
    check_registration(root, docs, manifest)
    check_standard_rows_in_project_files(root, docs, manifest)
    check_feature_map(root, docs)
    check_feature_names(root, docs)
    check_standard_references(root, manifest)
    check_situational_table(root, docs, manifest, declines)
    check_template_copies(root, docs)
    check_standard_set(root, manifest, declines)

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"\ncheck-docs: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
