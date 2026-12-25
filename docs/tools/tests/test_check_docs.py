import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from loader import TOOLS, load

MANIFEST_PATH = "docs/tools/standard-set.json"
REAL_MANIFEST = json.loads((TOOLS / "standard-set.json").read_text(encoding="utf-8"))
KNOWN_PER_PROJECT = {
    "installation.md", "development.md", "testing.md", "release.md",
    "changelog.md", "architecture-rules.md", "issue-tracker.md", "wiki.md",
    "project-index.md", "skills-and-agents.md", "tools/jobs.md",
    "feature-map.md", "tools/evals.md",
}
MANIFEST = {"fixed": ["docs/AGENTS.md", MANIFEST_PATH],
            "templates": {"docs/wiki.template.md": "docs/wiki.md"},
            "per_project": ["docs/testing.md"]}


def build(root, extra=()):
    """Write the manifest and every file it lists, plus extra files."""
    for path in [*MANIFEST["fixed"], *MANIFEST["templates"], *extra]:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("x\n", encoding="utf-8")
    (root / MANIFEST_PATH).write_text(json.dumps(MANIFEST), encoding="utf-8")


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def run_rule(root):
    """Errors the standard-set rule reports for root, from a fresh module."""
    cd = load("check-docs.py")
    cd.check_standard_set(root, cd.load_manifest(root))
    return cd.errors


def run_main(root):
    cd = load("check-docs.py")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cd.main(["--root", str(root)])
    return cd, code, out.getvalue()


class StandardSetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_per_project_set_from_real_manifest(self):
        cd = load("check-docs.py")
        self.assertEqual(cd.per_project_names(REAL_MANIFEST), KNOWN_PER_PROJECT)

    def test_manifest_path_missing_from_tree_is_an_error(self):
        build(self.root)
        (self.root / "docs/AGENTS.md").unlink()
        errors = run_rule(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("docs/AGENTS.md", errors[0])
        self.assertIn("missing from the tree", errors[0])

    def test_template_key_missing_from_tree_is_an_error(self):
        build(self.root)
        (self.root / "docs/wiki.template.md").unlink()
        self.assertIn("docs/wiki.template.md", run_rule(self.root)[0])

    def test_unlisted_shipped_file_is_an_error_without_git(self):
        extra = ["docs/NEW_DOC.md", ".claude/skills/x/SKILL.md", "ROOT.md.template",
                 ".github/x.md.template"]
        build(self.root, extra=extra)
        errors = run_rule(self.root)
        for path in extra:
            self.assertTrue(any(path in e for e in errors), path)

    def test_repo_only_files_are_not_shipped(self):
        build(self.root, extra=["README.md", "MANUAL.md", ".github/workflows/ci.yml", "notes.txt"])
        self.assertEqual(run_rule(self.root), [])

    def test_no_git_walk_skips_cache_dirs(self):
        build(self.root, extra=["docs/tools/__pycache__/x.pyc"])
        self.assertEqual(run_rule(self.root), [])

    def test_unlisted_shipped_file_is_an_error_with_git(self):
        build(self.root, extra=["docs/NEW_DOC.md"])
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        errors = run_rule(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("docs/NEW_DOC.md", errors[0])

    def test_untracked_file_in_git_repo_is_not_an_error(self):
        build(self.root)
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        (self.root / "docs/local-notes.md").write_text("x\n", encoding="utf-8")
        (self.root / "docs/__pycache__").mkdir()
        (self.root / "docs/__pycache__/x.pyc").write_text("x", encoding="utf-8")
        self.assertEqual(run_rule(self.root), [])

    def test_stamp_file_skips_the_rule(self):
        build(self.root, extra=["docs/NEW_DOC.md"])
        (self.root / "docs/AGENTS.md").unlink()
        (self.root / "docs/.aidocs-version").write_text("commit: abc\n", encoding="utf-8")
        self.assertEqual(run_rule(self.root), [])

    def test_missing_manifest_is_one_error_not_a_traceback(self):
        (self.root / "docs").mkdir()
        cd, code, out = run_main(self.root)
        self.assertEqual(code, 1)
        self.assertEqual(cd.errors, [e for e in cd.errors if "standard-set.json" in e])
        self.assertEqual(len(cd.errors), 1)
        self.assertIn("standard-set.json", out)

    def test_unparsable_manifest_is_one_error(self):
        (self.root / "docs/tools").mkdir(parents=True)
        (self.root / MANIFEST_PATH).write_text("{not json", encoding="utf-8")
        cd, code, _ = run_main(self.root)
        self.assertEqual(code, 1)
        self.assertEqual(len(cd.errors), 1)


if __name__ == "__main__":
    unittest.main()
