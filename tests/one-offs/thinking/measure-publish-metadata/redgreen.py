"""Red-green audit for 0.10.5 (publish sends the project's own metadata; the
-or-later LICENSE is verbatim). Each mutant reverts one behaviour, runs the
tests that should catch it, restores the file. Run from the repository root:
    python tests/one-offs/thinking/measure-publish-metadata/redgreen.py
The tests patch the REST creation and use a gh stub with a local push URL, so a
mutant cannot reach GitHub.
"""
import subprocess
import sys
from pathlib import Path

T = "tests/test_publish_metadata.py"
MUTANTS = [
    ("P1 the record's description ignored", "repokit/cli.py",
     '"description": real_description(getattr(args, "description", None) or record.get("description")),',
     '"description": real_description(getattr(args, "description", None)),',
     [f"{T}::test_publish_from_another_folder_sends_the_projects_description_and_name",
      f"{T}::test_metadata_comes_from_the_projects_record"]),
    ("P2 placeholders sent", "repokit/config.py",
     'return "" if text in DEFAULT_DESCRIPTIONS else text', "return text",
     [f"{T}::test_a_placeholder_record_sends_no_description_and_pypi_gets_its_homepage",
      f"{T}::test_create_on_github_sends_homepage_and_no_placeholder"]),
    ("P3 repository named after the folder", "repokit/cli.py",
     'repo_name = args.repo_name or meta["project_name"] or os.path.basename(repo_path)',
     'repo_name = args.repo_name or os.path.basename(repo_path)',
     [f"{T}::test_publish_from_another_folder_sends_the_projects_description_and_name"]),
    ("P4 REST homepage dropped", "repokit/remote_integration.py",
     "repo_name, description, private, organization, token_command, homepage",
     'repo_name, description, private, organization, token_command, ""',
     [f"{T}::test_a_placeholder_record_sends_no_description_and_pypi_gets_its_homepage",
      f"{T}::test_flags_override_the_record_on_creation"]),
    ("P5 gh route homepage dropped", "repokit/github_create.py",
     '        create += ["--homepage", homepage]\n', "        pass\n",
     [f"{T}::test_create_on_github_sends_homepage_and_no_placeholder"]),
    ("P6 existing repository edited without flags", "repokit/cli.py",
     'if remote_integration.updated_existing_url and (getattr(args, "description", None)',
     'if remote_integration.updated_existing_url or (getattr(args, "description", None)',
     [f"{T}::TestUpdatePathEdits::test_no_flags_no_edit"]),
    ("P7 the cwd's description kept", "repokit/cli.py",
     '    config["description"] = meta["description"]\n', "    pass\n",
     [f"{T}::test_publish_from_another_folder_sends_the_projects_description_and_name"]),
    ("P8 PyPI homepage for every preset", "repokit/github_setup.py",
     'if archetype in PUBLISHES_TO_PYPI and name else ""', 'if name else ""',
     [f"{T}::test_default_homepage_is_pypi_only_for_the_pypi_preset"]),
    ("P10 the cwd's archetype kept when the record has none", "repokit/cli.py",
     '    config["archetype"] = meta["archetype"]\n', '    if meta["archetype"]:\n        config["archetype"] = meta["archetype"]\n',
     [f"{T}::test_the_cwds_archetype_does_not_leak_into_the_homepage"]),
    ("P11 an emptied description edited anyway", "repokit/cli.py",
     "    if not description and not homepage:\n", "    if False:\n",
     [f"{T}::TestUpdatePathEdits::test_a_placeholder_description_is_never_sent"]),
    ("P12 the placeholder written into new records", "repokit/repo_manager.py",
     '        if real_description(self.config.get("description")):', '        if self.config.get("description"):',
     [f"{T}::TestUpdatePathEdits::test_a_create_without_description_records_none"]),
    ("P9 the -or-later notice back in front", "repokit/licenses/__init__.py",
     "        return body(VARIANTS[lid][0])",
     '        return "Copyright (c) notice\\n\\n" + body(VARIANTS[lid][0])',
     ["tests/test_licenses.py::test_the_or_later_variants_are_the_base_text_verbatim",
      "tests/test_license_cli.py::TestLicenseFlag::test_an_or_later_variant_carries_its_notice"]),
]


def run(tests):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
                          capture_output=True, text=True).returncode


def main():
    rows = []
    for name, path, old, new, tests in MUTANTS:
        p = Path(path)
        original = p.read_text(encoding="utf-8")
        if original.count(old) != 1:
            rows.append((name, f"ANCHOR x{original.count(old)}"))
            continue
        try:
            p.write_text(original.replace(old, new, 1), encoding="utf-8")
            red = run(tests) != 0
        finally:
            p.write_text(original, encoding="utf-8")
        green = run(tests) == 0
        rows.append((name, "RED->GREEN" if red and green else f"red={red} green={green}"))
    for name, verdict in rows:
        print(f"{verdict:12}  {name}")
    return 0 if all(v == "RED->GREEN" for _, v in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
