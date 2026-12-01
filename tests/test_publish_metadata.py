"""0.10.5: a publish sends what the published project says about itself.

`repokit publish` used to take the repository's description from the config of
the directory it was run in, so a project published from its parent folder got
the placeholder "A new project repository" on GitHub (DazzleTools/wtf-perf,
2026-11-18). Now publish and adopt read the published project's own
.repokit.json (description, project_name, topics, archetype); a placeholder is
never sent; the homepage is --homepage, else the PyPI page for a preset that
publishes there; a repository already on GitHub changes its description or
homepage only when one is named.

Safety: no test reaches GitHub. The REST creation is patched to record its
arguments and fail, so nothing is added, pushed or created; the update-path
test uses the gh stub from test_github_setup with a local bare push URL.
Design: 2026-11-19__01-04-36__dev-workflow-process__publish-sends-the-projects-own-metadata.md
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from repokit import cli
from repokit.config import real_description
from repokit.github_setup import default_homepage
from .test_github_setup import STUB
from .test_utils import RepoKitTestCase


# --- the helpers --------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("A new project repository", ""), ("A new project", ""), ("  ", ""), (None, ""),
    ("Why is my PC busy?", "Why is my PC busy?"),
])
def test_real_description_drops_the_placeholders(text, expected):
    assert real_description(text) == expected


def test_default_homepage_is_pypi_only_for_the_pypi_preset():
    assert default_homepage("python/pypi", "wtf-perf") == "https://pypi.org/project/wtf-perf/"
    assert default_homepage("python/script", "x") == ""
    assert default_homepage(None, "x") == ""
    assert default_homepage("python/pypi", "") == ""


def _record(path, **fields):
    path.mkdir(parents=True, exist_ok=True)
    (path / ".repokit.json").write_text(json.dumps(fields), encoding="utf-8")


class _Args:
    def __init__(self, **kw):
        self.description = kw.get("description")
        self.topics = kw.get("topics")
        self.homepage = kw.get("homepage")


def test_metadata_comes_from_the_projects_record(tmp_path):
    _record(tmp_path / "p", project_name="mod-project", description="A wedding mod",
            topics=["ck3", "mod"], archetype="paradox/ck3")
    meta = cli._project_metadata(_Args(), str(tmp_path / "p"))
    assert meta == {"description": "A wedding mod", "project_name": "mod-project",
                    "topics": ["ck3", "mod"], "archetype": "paradox/ck3", "extras": [], "homepage": ""}


def test_flags_win_and_a_placeholder_is_none(tmp_path):
    _record(tmp_path / "p", project_name="x", description="A new project repository", topics=["old"])
    assert cli._project_metadata(_Args(), str(tmp_path / "p"))["description"] == ""
    meta = cli._project_metadata(_Args(description="Mine", topics="a, b,a", homepage="https://e.org"),
                                 str(tmp_path / "p"))
    assert (meta["description"], meta["topics"], meta["homepage"]) == ("Mine", ["a", "b"], "https://e.org")


def test_no_record_means_nothing_from_it(tmp_path):
    (tmp_path / "bare").mkdir()
    meta = cli._project_metadata(_Args(), str(tmp_path / "bare"))
    assert meta == {"description": "", "project_name": "", "topics": [], "archetype": None, "extras": [],
                    "homepage": ""}


# --- the REST creation reads the project's values, never the cwd's -------------------------

def _publish_in_process(monkeypatch, capfd, tmp_path, project, *extra):
    """`repokit publish <project>` run from an UNRELATED folder whose own
    .repokit.json says something else; the REST creation is recorded and fails."""
    home = tmp_path / "home"
    (home / ".repokit").mkdir(parents=True)
    (home / ".repokit" / "config.json").write_text(json.dumps({"license": "mit"}), encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    _record(elsewhere, project_name="wrong-project", description="WRONG description", topics=["wrong"],
            archetype="python/pypi", extras=["funding"])
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(elsewhere)
    calls = []

    def record(self, repo_name, description="", private=False, organization=None, token_command=None, homepage=""):
        calls.append({"name": repo_name, "description": description, "homepage": homepage})
        return False, "recorded, not created"

    monkeypatch.setattr("repokit.remote_integration.RemoteIntegration.create_github_repository", record)
    monkeypatch.setattr(sys, "argv", ["repokit", "publish", str(project), "--publish-to", "github",
                                      "--no-github-setup", *extra])
    code = cli.main()
    capfd.readouterr()
    return code, calls


def test_publish_from_another_folder_sends_the_projects_description_and_name(monkeypatch, capfd, tmp_path):
    project = tmp_path / "mod-folder"
    _record(project, project_name="mod-project", description="A wedding mod", archetype="paradox/ck3")
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    code, calls = _publish_in_process(monkeypatch, capfd, tmp_path, project)
    assert code == 1                      # the creation was recorded and refused, by design
    assert calls == [{"name": "mod-project", "description": "A wedding mod", "homepage": ""}]


def test_the_cwds_archetype_does_not_leak_into_the_homepage(monkeypatch, capfd, tmp_path):
    """The folder publish runs in is a python/pypi project; the published one
    has no archetype: no PyPI homepage (advisor row 1, 2026-11-19)."""
    project = tmp_path / "plain"
    _record(project, project_name="plain", description="Plain words")
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    code, calls = _publish_in_process(monkeypatch, capfd, tmp_path, project)
    assert calls == [{"name": "plain", "description": "Plain words", "homepage": ""}]


def test_a_placeholder_record_sends_no_description_and_pypi_gets_its_homepage(monkeypatch, capfd, tmp_path):
    project = tmp_path / "wtf-perf"
    _record(project, project_name="wtf-perf", description="A new project repository", archetype="python/pypi")
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    code, calls = _publish_in_process(monkeypatch, capfd, tmp_path, project)
    assert calls == [{"name": "wtf-perf", "description": "", "homepage": "https://pypi.org/project/wtf-perf/"}]


def test_flags_override_the_record_on_creation(monkeypatch, capfd, tmp_path):
    project = tmp_path / "p"
    _record(project, project_name="p", description="From the record", archetype="python/pypi")
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    code, calls = _publish_in_process(monkeypatch, capfd, tmp_path, project,
                                      "--description", "From the flag", "--homepage", "https://e.org",
                                      "--repo-name", "renamed")
    assert calls == [{"name": "renamed", "description": "From the flag", "homepage": "https://e.org"}]


# --- the gh route adds the homepage and drops the placeholder -------------------------------

def test_create_on_github_sends_homepage_and_no_placeholder(tmp_path):
    from repokit import github_create
    seen = []

    def run(cmd, cwd):
        seen.append(cmd)
        return (1, "stop after repo create") if cmd[1:3] == ["repo", "create"] else (0, "")

    with mock.patch.object(github_create, "gh_ready", return_value=(["gh"], "me", None)), \
            mock.patch.object(github_create, "_run", side_effect=run):
        problem = github_create.create_on_github(
            str(tmp_path), "wtf-perf", {"description": "A new project repository", "archetype": "python/pypi"}, None)
    assert problem.startswith("gh repo create failed")
    create = next(c for c in seen if c[1:3] == ["repo", "create"])
    assert "--description" not in create
    assert create[create.index("--homepage") + 1] == "https://pypi.org/project/wtf-perf/"


# --- the update path edits only when told --------------------------------------------------

def _git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                    *args], cwd=cwd, check=True, capture_output=True)


@pytest.mark.integration
class TestUpdatePathEdits(RepoKitTestCase):

    def setUp(self):
        super().setUp()
        d = Path(self.test_dir, "_gh")
        (d / "remotes").mkdir(parents=True)
        (d / "gh_stub.py").write_text(STUB, encoding="utf-8")
        self.log = d / "log.jsonl"
        bare = d / "remotes" / "demo.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        (d / "state.json").write_text(json.dumps({"labels": [], "issues": [], "remote": str(bare)}), encoding="utf-8")
        home = Path(self.test_dir, "home")
        (home / ".repokit").mkdir(parents=True)
        (home / ".repokit" / "config.json").write_text(json.dumps({"github": {"username": "stub-user"}}),
                                                       encoding="utf-8")
        self.repo = Path(self.test_dir, "demo")
        self.repo.mkdir()
        (self.repo / ".repokit.json").write_text(json.dumps({"project_name": "demo", "description": "Old",
                                                             "branch_strategy": "main-only"}), encoding="utf-8")
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "add", ".repokit.json")
        _git(self.repo, "commit", "-q", "-m", "init")
        _git(self.repo, "remote", "add", "origin", "https://github.com/stub-user/demo.git")
        _git(self.repo, "remote", "set-url", "--push", "origin", str(bare))   # never the network
        self.env = mock.patch.dict(os.environ, {
            "REPOKIT_GH": str(d / "gh_stub.py"), "GH_STUB_LOG": str(self.log),
            "GH_STUB_REMOTES": str(d / "remotes"), "GH_STUB_STATE": str(d / "state.json"),
            "HOME": str(home), "USERPROFILE": str(home), "GIT_CEILING_DIRECTORIES": self.test_dir,
            "REPOKIT_INTERACTIVE": "0"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        super().tearDown()

    def _edits(self):
        if not self.log.exists():
            return []
        return [json.loads(l)["args"] for l in self.log.read_text(encoding="utf-8").splitlines()
                if json.loads(l)["args"][:2] == ["repo", "edit"]]

    def test_no_flags_no_edit(self):
        code, out, err = self.run_repokit(["publish", str(self.repo), "--publish-to", "github", "--no-push",
                                           "--no-github-setup"])
        self.assertEqual(code, 0, out[-2000:] + err[-2000:])
        self.assertEqual(self._edits(), [])
        self.assertNotIn("GitHub:", out)   # no edit attempted, so nothing said about one

    def test_description_flag_edits_the_existing_repository(self):
        code, out, err = self.run_repokit(["publish", str(self.repo), "--publish-to", "github", "--no-push",
                                           "--no-github-setup", "--description", "New words", "--homepage",
                                           "https://e.org"])
        self.assertEqual(code, 0, out[-2000:] + err[-2000:])
        edits = self._edits()
        self.assertEqual(len(edits), 1, edits)
        self.assertEqual(edits[0][edits[0].index("--description") + 1], "New words")
        self.assertEqual(edits[0][edits[0].index("--homepage") + 1], "https://e.org")
        self.assertIn("GitHub: description/homepage updated", out)

    def test_a_placeholder_description_is_never_sent(self):
        """--description "A new project repository" would clear GitHub's
        description if sent as "": nothing is edited (advisor row 6)."""
        code, out, err = self.run_repokit(["publish", str(self.repo), "--publish-to", "github", "--no-push",
                                           "--no-github-setup", "--description", "A new project repository"])
        self.assertEqual(code, 0, out[-2000:] + err[-2000:])
        self.assertEqual(self._edits(), [])
        self.assertIn("nothing updated: the description named is the placeholder", out)

    def test_a_create_without_description_records_none(self):
        code, out, err = self.run_repokit(["create", "nodesc", "--language", "generic", "--license", "mit"])
        self.assertEqual(code, 0, out[-2000:] + err[-2000:])
        record = json.loads(Path(self.test_dir, "nodesc", ".repokit.json").read_text(encoding="utf-8"))
        self.assertNotIn("description", record)
