import io
import itertools
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from loader import load

ig = load("issue-graph.py")


def graph(text):
    return f"```mermaid\n{text}\n```"


def node(number, state="OPEN", blocked_by=(), children=None, title=None, repo="acme/app", more_blockers=False,
         more_children=False):
    """blocked_by: (number, state) or (number, state, repo)."""
    blockers = [{"number": b[0], "title": f"Outer {b[0]}", "state": b[1],
                 "repository": {"nameWithOwner": b[2] if len(b) > 2 else "acme/app"}} for b in blocked_by]
    result = {"number": number, "title": title or f"Issue {number}", "state": state,
              "repository": {"nameWithOwner": repo},
              "blockedBy": {"pageInfo": {"hasNextPage": more_blockers}, "nodes": blockers}}
    if children is not None:
        result["subIssues"] = {"pageInfo": {"hasNextPage": more_children}, "nodes": children}
    return result


def epic(*children, body="Intro", more_children=False):
    return {**node(1, children=list(children), more_children=more_children), "body": body}


class Render(unittest.TestCase):
    def block(self, *children):
        return ig.render(ig.tree(epic(*children)))

    def test_features_group_their_tasks_and_blocked_by_draws_an_arrow(self):
        text = self.block(node(2, children=[node(3), node(4, blocked_by=[(3, "OPEN")])]),
                          node(5, blocked_by=[(2, "OPEN")]))
        self.assertIn('subgraph i2["#2 Issue 2"]', text)
        self.assertIn('i3["#3 Issue 3"]', text)
        self.assertIn("i3 --> i4", text)
        self.assertIn("i2 --> i5", text)

    def test_blocker_outside_the_epic_is_shown_dashed_and_closed_ones_green(self):
        text = self.block(node(2, state="CLOSED", blocked_by=[(90, "OPEN")]))
        self.assertIn('i90["#90 Outer 90<br>outside this epic"]', text)
        self.assertIn("class i90 outside", text)
        self.assertIn("class i2 closed", text)

    def test_quotes_and_long_titles_are_made_safe(self):
        text = self.block(node(2, title='Say "hi" ' + "x" * 80))
        self.assertIn("Say 'hi'", text)
        self.assertIn("…", text)


class CrossRepository(unittest.TestCase):
    def block(self, *children):
        return ig.render(ig.tree(epic(*children)))

    def test_blocker_from_another_repo_is_not_the_local_issue_of_the_same_number(self):
        text = self.block(node(5, title="local five"), node(7, blocked_by=[(5, "CLOSED", "acme/other")]))
        self.assertIn('i5["#5 local five"]', text)
        self.assertIn('i5_acme_other["acme/other#5 Outer 5<br>outside this epic"]', text)
        self.assertIn("i5_acme_other --> i7", text)
        self.assertNotIn("i5 --> i7", text)
        self.assertIn("class i5_acme_other outside", text)
        self.assertIn("class i5_acme_other closed", text)

    def test_sub_issue_from_another_repo_keeps_its_own_node(self):
        text = self.block(node(5, title="local five"), node(5, repo="acme/other", title="their five"),
                          node(7, blocked_by=[(5, "OPEN", "acme/other")]))
        self.assertIn('i5_acme_other["acme/other#5 their five"]', text)
        self.assertIn("i5_acme_other --> i7", text)
        self.assertNotIn("outside this epic", text)


class Splice(unittest.TestCase):
    def test_appends_then_replaces_in_place_and_a_rerun_changes_nothing(self):
        first = ig.splice("Intro\n", graph("1"))
        self.assertEqual(first, f"Intro\n\n{ig.START}\n{graph('1')}\n{ig.END}\n")
        second = ig.splice(first + "\nTail\n", graph("2"))
        self.assertEqual(second, f"Intro\n\n{ig.START}\n{graph('2')}\n{ig.END}\n\nTail\n")
        self.assertEqual(ig.splice(second, graph("2")), second)

    def test_start_without_end_is_refused_so_notes_after_it_survive(self):
        body = f"Intro\n{ig.START}\nold graph\n\nMy notes\n"
        with self.assertRaisesRegex(ValueError, "1 start and 0 end"):
            ig.splice(body, graph("G"))

    def test_end_without_start_and_reversed_markers_are_refused(self):
        for body in (f"a\n{ig.END}\n", f"a\n{ig.END}\nmiddle\n{ig.START}\n"):
            with self.assertRaises(ValueError):
                ig.splice(body, graph("G"))

    def test_two_pairs_with_text_between_are_refused(self):
        body = f"{ig.START}\nA\n{ig.END}\nMy notes\n{ig.START}\nB\n{ig.END}\n"
        with self.assertRaisesRegex(ValueError, "2 start and 2 end"):
            ig.splice(body, graph("G"))

    def test_markers_quoted_inline_are_not_the_real_pair(self):
        quoted = f"Write `{ig.START}` and ``{ig.END}`` around the graph.\n"
        first = ig.splice(quoted, graph("G1"))
        self.assertEqual(first, quoted + f"\n{ig.START}\n{graph('G1')}\n{ig.END}\n")
        self.assertEqual(ig.splice(first, graph("G2")), quoted + f"\n{ig.START}\n{graph('G2')}\n{ig.END}\n")

    def test_a_real_pair_after_quoted_markers_is_replaced_and_the_quote_survives(self):
        quoted = f"Use ``{ig.START}`` as the start.\n"
        body = quoted + f"{ig.START}\n{graph('old')}\n{ig.END}\nTail\n"
        self.assertEqual(ig.splice(body, graph("G")), quoted + f"{ig.START}\n{graph('G')}\n{ig.END}\nTail\n")

    def test_a_marker_line_inside_a_fence_is_refused(self):
        for opener, not_closer in (("```", "~~~"), ("~~~", "```"), ("````", "```")):
            quoted = f"{opener}\n{not_closer}\n{ig.START}\n{ig.END}\n{opener}\n"
            for body in (quoted, f"Intro\n{ig.START}\n{graph('old')}\n{ig.END}\n\nHow it works:\n{quoted}"):
                with self.assertRaisesRegex(ValueError, "inside a code block", msg=body):
                    ig.splice(body, graph("G"))

    def test_an_unclosed_fence_is_refused(self):
        generated = f"{ig.START}\n```mermaid\nold\n```\n\nnote\n{ig.END}"
        for body in (f"Intro\n~~~\nnotes\n{generated}\nTail\n", f"Intro\n{generated}\nTail\n```\n"):
            with self.assertRaisesRegex(ValueError, "never closes", msg=body):
                ig.splice(body, graph("G"))

    def test_quoted_start_and_a_stray_fence_hiding_the_real_start_are_refused(self):
        # Re-review of e49f102, body 1: the splice from the quoted start deleted "notes".
        body = (f"Write ``{ig.START}`` first.\n```\nnotes\n"
                f"{ig.START}\n```mermaid\nold\n```\n{ig.END}\nTail\n")
        with self.assertRaises(ValueError):
            ig.splice(body, graph("G"))

    def test_a_stray_fence_shifting_example_fences_is_refused(self):
        # Re-review of e49f102, body 2: the quoted pair in the second example was rewritten.
        body = (f"```\nstray\n````\nexample\n````\n{ig.START}\n```mermaid\nold\n```\n{ig.END}\n"
                f"````\n{ig.START}\n{ig.END}\n````\n")
        with self.assertRaises(ValueError):
            ig.splice(body, graph("G"))

    def test_a_pair_that_holds_no_generated_graph_is_refused(self):
        # Two stray fences pair up, so the example's pair is not masked.
        for body in (f"notes\n```\n```\n{ig.START}\n{ig.END}\n```\n```\n", f"{ig.START}\nmy own notes\n{ig.END}\n"):
            with self.assertRaisesRegex(ValueError, "not a generated graph", msg=body):
                ig.splice(body, graph("G"))

    def test_a_pair_quoted_in_double_backticks_or_indented_is_not_the_real_pair(self):
        # Re-review of e49f102, body 3: with no real pair, the quoted pair was taken as real.
        for quoted in (f"Write ``{ig.START}`` and ``{ig.END}``.\n", f"Example:\n\n    {ig.START}\n    {ig.END}\n",
                       f"> {ig.START}\n> {ig.END}\n"):
            self.assertEqual(ig.splice(quoted, graph("G")), quoted + f"\n{ig.START}\n{graph('G')}\n{ig.END}\n", quoted)

    def test_a_fence_indented_four_spaces_is_indented_code_not_a_fence(self):
        # Re-review of e49f102, body 4.
        body = f"Intro\n    ```\n{ig.START}\n{graph('old')}\n{ig.END}\n    ```\n"
        self.assertEqual(ig.splice(body, graph("G")), f"Intro\n    ```\n{ig.START}\n{graph('G')}\n{ig.END}\n    ```\n")

    def test_a_marker_line_ending_in_a_carriage_return_is_a_marker(self):
        body = f"Intro\r\n{ig.START}\r\n```mermaid\r\nold\r\n```\r\n{ig.END}\r\nTail\r\n"
        self.assertEqual(ig.splice(body, graph("G")), f"Intro\r\n{ig.START}\n{graph('G')}\n{ig.END}\r\nTail\r\n")

    def test_any_body_is_refused_or_changed_only_between_the_real_markers(self):
        real = f"{ig.START}\n```mermaid\nold\n```\n{ig.END}"
        pieces = ["notes", "```", "~~~", "````", f"Write ``{ig.START}`` and `{ig.END}`.", "Use `` ` `` for code.",
                  f"    {ig.START}\n    {ig.END}", f"```\n{ig.START}\n{ig.END}\n```", f"````\n{ig.START}\n````",
                  f"~~~\n{ig.END}\n~~~", ig.START, ig.END]
        section = f"{ig.START}\n{graph('G')}\n{ig.END}"
        written = 0
        for before in itertools.product(pieces, repeat=2):
            for after in itertools.product(pieces, repeat=2):
                for parts in ((*before, *after), (*before, real, *after)):
                    if real not in parts and {ig.START, ig.END} & set(parts):
                        continue  # bare markers without the real section are a real pair or broken ones
                    body = "\n".join(parts) + "\n"
                    try:
                        result = ig.splice(body, graph("G"))
                    except ValueError:
                        continue
                    written += 1
                    if real in parts:
                        expected = "\n".join((*before, section, *after)) + "\n"
                    else:
                        expected = body.rstrip("\n") + "\n\n" + section + "\n"
                    self.assertEqual(result, expected, body)
        self.assertGreater(written, 1000)

    def test_text_after_the_end_marker_survives(self):
        body = f"Intro\n{ig.START}\n{graph('old')}\n{ig.END}\nMy notes\n"
        self.assertEqual(ig.splice(body, graph("G")), f"Intro\n{ig.START}\n{graph('G')}\n{ig.END}\nMy notes\n")


class Run(unittest.TestCase):
    def run_main(self, argv, issue, out=None):
        out = out or io.StringIO()
        with mock.patch.object(ig.tracker, "gh_graphql", return_value={"repository": {"issue": issue}}) as graphql, \
                mock.patch.object(ig.subprocess, "run") as run, \
                mock.patch("sys.argv", ["issue-graph.py", *argv]), redirect_stdout(out), \
                redirect_stderr(io.StringIO()) as err:
            run.return_value.returncode = 0
            try:
                code = ig.main()
            finally:
                self.run, self.graphql, self.err = run, graphql, err.getvalue()
        return code, getattr(out, "getvalue", str)(), run

    def test_default_prints_and_does_not_edit_the_issue(self):
        code, out, run = self.run_main(["1", "--repo", "acme/app"], epic(node(2)))
        self.assertEqual(code, 0)
        self.assertIn("flowchart LR", out)
        run.assert_not_called()

    def test_write_edits_the_body_once_and_skips_when_current(self):
        _, out, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2)))
        self.assertIn("written", out)
        body = run.call_args.kwargs["input"]
        self.assertTrue(body.startswith("Intro\n\n" + ig.START))
        _, out, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2), body=body))
        self.assertIn("already current", out)
        run.assert_not_called()

    def test_write_refuses_broken_markers_and_edits_nothing(self):
        body = f"Intro\n{ig.START}\nold\n\nMy notes\n"
        code, _, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2), body=body))
        self.assertEqual(code, 2)
        self.assertIn("1 start and 0 end", self.err)
        run.assert_not_called()

    def test_a_body_with_crlf_from_a_web_edit_is_not_edited_again(self):
        _, _, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2)))
        crlf = run.call_args.kwargs["input"].replace("\n", "\r\n")
        _, out, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2), body=crlf))
        self.assertIn("already current", out)
        run.assert_not_called()

    def test_a_read_failure_exits_2(self):
        with mock.patch.object(ig.tracker, "gh_graphql", side_effect=SystemExit("gh api graphql failed: HTTP 502")), \
                mock.patch("sys.argv", ["issue-graph.py", "1", "--repo", "acme/app"]), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = ig.main()
        self.assertEqual(code, 2)
        self.assertIn("HTTP 502", err.getvalue())

    def test_an_epic_that_does_not_exist_exits_2(self):
        code, _, _ = self.run_main(["9", "--repo", "acme/app"], None)
        self.assertEqual(code, 2)
        self.assertIn("acme/app#9 not found", self.err)

    def test_a_repo_without_an_owner_exits_2_before_gh_is_called(self):
        code, out, run = self.run_main(["1", "--repo", "app"], epic())
        self.assertEqual(code, 2)
        self.assertEqual(self.err.strip(), "--repo 'app' is not <owner>/<name>")
        self.assertEqual(out, "")
        run.assert_not_called()
        self.graphql.assert_not_called()

    def test_output_survives_a_cp1252_redirect(self):
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding="cp1252", errors="strict")
        self.run_main(["1", "--repo", "acme/app"], epic(node(2)), out=out)
        out.flush()
        self.assertIn("blocker → blocked".encode("utf-8"), raw.getvalue())

    def test_a_full_page_warns_and_write_refuses(self):
        cut_blockers = epic(node(2, more_blockers=True))
        code, _, run = self.run_main(["1", "--repo", "acme/app"], cut_blockers)
        self.assertEqual(code, 0)
        self.assertIn("acme/app#2", self.err)
        for issue in (cut_blockers, epic(node(2), more_children=True)):
            code, _, run = self.run_main(["1", "--repo", "acme/app", "--write"], issue)
            self.assertEqual(code, 2)
            self.assertIn("incomplete", self.err)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
