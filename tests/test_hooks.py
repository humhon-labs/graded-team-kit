"""Tests for the team hooks and the PR body check. Standard library only.

    python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, "team", "hooks")
PR_CHECK = os.path.join(ROOT, "team", "skills", "write-pr", "check_pr_body.py")
sys.path.insert(0, HOOKS)
import team_hook_lib as L  # noqa: E402


def sh(cwd, *args):
    r = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{args}: {r.stderr}")
    return r.stdout.strip()


def make_repo(path):
    os.makedirs(path, exist_ok=True)
    sh(path, "git", "init", "-q", "-b", "main")
    sh(path, "git", "config", "user.email", "t@example.com")
    sh(path, "git", "config", "user.name", "t")
    sh(path, "git", "config", "commit.gpgsign", "false")


def run_hook(name, payload, env_dir):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=env_dir)
    r = subprocess.run([sys.executable, os.path.join(HOOKS, name)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else {}


GOOD_BODY = """## Purpose
Fix the total.

## Expected grade
1. Reason: nothing persists, nobody else needs to know
- Persists after rollback: no — no storage change
- Service-wide impact: no — one handler
- Who else must know: no — internal only

## Key decisions
none

## Contracts changed and impact
none

## Verification evidence
unit tests pass

## Temporary assumptions
none

## Open uncertainties and known limits
none

## How to roll back
revert the commit
"""


class LibTest(unittest.TestCase):
    def test_is_none(self):
        for s in ("none", "None", "none (no contracts/)", "None. nothing here", "n/a", "-", "`none`"):
            self.assertTrue(L.is_none(s), s)
        for s in ("nonexistent/path", "src/none.py", "billing"):
            self.assertFalse(L.is_none(s), s)

    def test_overlap(self):
        self.assertTrue(L.overlap("api/**", "api/external/**"))
        self.assertTrue(L.overlap("src/billing/calc.py", "src/billing/**"))
        self.assertFalse(L.overlap("src/orders/**", "src/billing/**"))

    def test_norm_path(self):
        self.assertEqual(L.norm_path("`src/billing/**` (billing amount)", "/nonexistent"), "src/billing/**")
        self.assertEqual(L.norm_path("./src/a.py", "/nonexistent"), "src/a.py")
        self.assertEqual(L.norm_path("src/", "/nonexistent"), "src/**")

    def test_default_pattern(self):
        self.assertEqual(L.load_config("/nonexistent")["task_id_pattern"], r"[A-Z][A-Z0-9]+-\d+")


class PlanCheckTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        make_repo(self.d)
        os.makedirs(os.path.join(self.d, ".team"))
        os.makedirs(os.path.join(self.d, ".plan"))
        with open(os.path.join(self.d, ".team", "risk-areas.yml"), "w") as f:
            f.write('areas:\n  - id: billing\n    name: Billing rules\n    kind: business\n'
                    '    paths: ["src/billing/**"]\n    why: charged amounts need re-settlement\n'
                    'shared:\n  - id: ui-kit\n    name: Shared UI kit\n    paths: ["web/shared/**"]\n')

    def tearDown(self):
        shutil.rmtree(self.d)

    def plan(self, body):
        p = os.path.join(self.d, ".plan", "PROJ-7.md")
        with open(p, "w") as f:
            f.write(body)
        return run_hook("team_plan_check.py", {"cwd": self.d, "tool_input": {"file_path": p}}, self.d)

    def ctx(self, out):
        return out["hookSpecificOutput"]["additionalContext"]

    def test_business_area_is_grade_3_with_stop_point(self):
        out = self.plan("# PROJ-7 x\n## Change paths\n- src/billing/** (amount)\n"
                        "## Contracts touched\n- none\n## Temporary assumptions\n- none\n")
        self.assertIn("expected grade 3", self.ctx(out))
        self.assertIn("Stop point: billing", self.ctx(out))
        self.assertIn("first run", out["systemMessage"])

    def test_shared_area_is_grade_2_and_growth_is_reported(self):
        self.plan("## Change paths\n- docs/readme.md\n## Contracts touched\n- none (no contracts/)\n"
                  "## Temporary assumptions\n- none\n")
        out = self.plan("## Change paths\n- docs/readme.md\n- web/shared/** (button)\n"
                        "## Contracts touched\n- none\n## Temporary assumptions\n- none\n")
        self.assertIn("expected grade 2", self.ctx(out))
        self.assertIn("grade 1 -> 2", out["systemMessage"])

    def test_missing_sections_and_lowercase_heading(self):
        out = self.plan("## change paths\n- docs/a.md\n")
        c = self.ctx(out)
        self.assertIn("expected grade 1", c)
        self.assertIn("## Contracts touched", c)
        self.assertNotIn("## Change paths,", c)

    def test_not_a_plan_file_is_ignored(self):
        p = os.path.join(self.d, "README.md")
        open(p, "w").write("## Change paths\n- src/billing/**\n")
        self.assertEqual(run_hook("team_plan_check.py", {"cwd": self.d, "tool_input": {"file_path": p}}, self.d), {})


class CommitCheckTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        make_repo(self.d)

    def tearDown(self):
        shutil.rmtree(self.d)

    def commit(self, msg):
        open(os.path.join(self.d, "f.txt"), "a").write("x\n")
        sh(self.d, "git", "add", "f.txt")
        sh(self.d, "git", "commit", "-q", "-m", msg)
        return run_hook("team_commit_check.py",
                        {"cwd": self.d, "tool_input": {"command": f'git commit -m "{msg}"'}}, self.d)

    def test_blocks_without_issue_key(self):
        out = self.commit("fix: total rounding")
        self.assertEqual(out.get("decision"), "block")

    def test_passes_with_issue_key(self):
        self.assertEqual(self.commit("fix: total rounding (PROJ-12)"), {})

    def test_custom_pattern(self):
        os.makedirs(os.path.join(self.d, ".team"))
        open(os.path.join(self.d, ".team", "config.yml"), "w").write("task_id_pattern: '#\\d+'\n")
        self.assertEqual(self.commit("fix: total rounding (#42)"), {})


class PrBodyCheckTest(unittest.TestCase):
    def run_check(self, body, *args):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write(body)
        try:
            r = subprocess.run([sys.executable, PR_CHECK, f.name, *args, "--repo", "/nonexistent"],
                               capture_output=True, text=True)
        finally:
            os.unlink(f.name)
        return r.returncode, r.stdout

    def test_good_body(self):
        self.assertEqual(self.run_check(GOOD_BODY, "--title", "fix: total (PROJ-3)")[0], 0)

    def test_missing_and_empty_sections(self):
        body = GOOD_BODY.replace("## How to roll back\nrevert the commit\n", "").replace("## Key decisions\nnone\n",
                                                                                         "## Key decisions\n\n")
        code, out = self.run_check(body)
        self.assertEqual(code, 1)
        self.assertIn("missing sections: ## How to roll back", out)
        self.assertIn("empty sections: ## Key decisions", out)

    def test_grade_questions_required(self):
        code, out = self.run_check(GOOD_BODY.replace("- Who else must know: no — internal only\n", ""))
        self.assertEqual(code, 1)
        self.assertIn("Who else must know", out)

    def test_title_without_key_asks(self):
        self.assertEqual(self.run_check(GOOD_BODY, "--title", "fix: total")[0], 2)


class WorktreeCleanTest(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.origin = os.path.join(self.base, "origin.git")
        sh(self.base, "git", "init", "-q", "--bare", "-b", "main", self.origin)
        self.main = os.path.join(self.base, "repo")
        make_repo(self.main)
        open(os.path.join(self.main, "a.txt"), "w").write("a\n")
        sh(self.main, "git", "add", "a.txt")
        sh(self.main, "git", "commit", "-q", "-m", "init")
        sh(self.main, "git", "remote", "add", "origin", self.origin)
        sh(self.main, "git", "push", "-q", "-u", "origin", "main")

    def tearDown(self):
        shutil.rmtree(self.base)

    def worktree(self, br):
        name = br.replace("/", "-")
        path = os.path.join(self.base, "wt-" + name)
        sh(self.main, "git", "worktree", "add", "-q", "-b", br, path, "origin/main")
        open(os.path.join(path, name + ".txt"), "w").write("x\n")
        sh(path, "git", "add", ".")
        sh(path, "git", "commit", "-q", "-m", f"feat: x ({br.split('/')[-1]})")
        sh(path, "git", "push", "-q", "-u", "origin", br)
        return path

    def session(self):
        return run_hook("team_worktree_clean.py", {"cwd": self.main}, self.main)

    def delete_remote(self, br):
        sh(self.base, "git", "--git-dir", self.origin, "branch", "-D", br)

    def test_removes_finished_keeps_open_unpushed_dirty_and_unknown(self):
        done = self.worktree("feature/PROJ-1")
        open_ = self.worktree("feature/PROJ-2")
        unpushed = self.worktree("feature/PROJ-3")
        dirty = self.worktree("feature/PROJ-4")
        no_key = self.worktree("feature/misc")
        self.assertEqual(self.session(), {})  # first session: everything still open, tips remembered
        open(os.path.join(unpushed, "more.txt"), "w").write("y\n")
        sh(unpushed, "git", "add", ".")
        sh(unpushed, "git", "commit", "-q", "-m", "feat: more (PROJ-3)")
        open(os.path.join(dirty, "a.txt"), "w").write("changed\n")
        for br in ("feature/PROJ-1", "feature/PROJ-3", "feature/PROJ-4", "feature/misc"):
            self.delete_remote(br)
        out = self.session()
        msg = out.get("systemMessage", "")
        self.assertFalse(os.path.exists(done))
        for p in (open_, unpushed, dirty, no_key):
            self.assertTrue(os.path.exists(p), p)
        self.assertIn("wt-feature", msg)
        self.assertIn("never pushed", msg)
        self.assertIn("modified or new files", msg)
        self.assertIn("local branch feature/PROJ-1 kept", msg)  # squash-style: git does not see it merged

    def test_unknown_last_tip_is_kept(self):
        path = self.worktree("feature/PROJ-9")
        self.delete_remote("feature/PROJ-9")
        sh(self.main, "git", "fetch", "-q", "--prune", "origin")  # pruned before the hook ever saw the tip
        out = self.session()
        self.assertTrue(os.path.exists(path))
        self.assertIn("never saw its last pushed commit", out.get("systemMessage", ""))


if __name__ == "__main__":
    unittest.main()
