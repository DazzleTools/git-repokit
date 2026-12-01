# Measure: the metadata publish sends to GitHub (2026-11-19)

**Question.** Which description, homepage and topics reach a new GitHub repository on each repokit route, and what do djdarcy's repositories and local records actually carry? **Decision:** what git-repokit 0.10.5's publish fix sends, and the homepage default.

**Method.** Q1 by reading the code (cited). Q2 and Q3 by `probe.py` (read-only: `gh repo list djdarcy|DazzleTools`, file reads under `C:/code`); the raw output names private repositories and local folders, so it is kept in the maintainer's private notes, not here. Known-answer checks, both passed: DazzleTools/wtf-perf is listed; git-repokit's own `.repokit.json` is found.

## Q1. Where the metadata comes from, per route (read)

| Route | Description sent | From | Homepage | Topics |
|---|---|---|---|---|
| `create --github` (gh) | `config["description"]` (`github_create.py:159-161`), only if set | the create's merged config: `--description`, else the cwd `.repokit.json`, else the default `"A new project repository"` (`config.py:68`) | none | `topics` step after the push (0.9.3), from `--topics` / config |
| `create --publish-to github` | `repo_manager.config.get("description", "")` (`remote_integration.py:563`) | same merged config | none | 0.10.4 setup step |
| `adopt --publish-to github` | same line | adopt's config (`--description` exists on adopt) | none | 0.10.4 setup step |
| `publish` | same line | **the config built from the current directory** (`ConfigManager._load_project_config` reads `./.repokit.json` of the cwd, `config.py:279-291`); publish has **no `--description` flag** and never reads the published path's record for the creation | none | 0.10.4 setup step (reads the project record for name/extras/archetype only) |

So `repokit publish C:\code\wtf-perf` run from anywhere but `C:\code\wtf-perf` sends the default "A new project repository"; run from inside it, the project's description. **No route ever sends a homepage.** pyproject `keywords` are filled from the create's `--topics` (`template_engine.py:61`, `RK_KEYWORDS`); topics given only at publish never reach them.

## Q2. djdarcy's and DazzleTools' repositories (measured, 84 listed)

| | count |
|---|---|
| listed | 84 = 59 non-fork + 25 forks (forks excluded below) |
| description real / empty / default | 54 / 4 / 1 (sum 59); the default one was a throwaway test repository (since deleted) |
| homepage none / PyPI / other | 54 / 2 / 3 (sum 59); PyPI: wtf-restarted, wtf-perf (both set by hand); other: two Chrome Web Store links, one Medium article; **Pages `/stats`: 0** |
| topics 0 / 1-4 / 5+ | 33 / 0 / 26 (sum 59) |

## Q3. Local repokit records (measured, 138 `.repokit.json`, depth <= 4, excluding private/tests/build)

| | count |
|---|---|
| with a description | 138 of 138 (none empty, none unreadable) |
| of those, a default (`"A new project repository"` / `"A new project"`) | 13: git-repokit's own 2025 record, backup copies, test projects, and a few old local projects |
| real descriptions | 125 |
| keywords vs topics (pyproject + a matching GitHub repo) | 18 rows: keywords are not a copy of topics (e.g. wtf-rdp 10 keywords, 16 topics, 9 shared; wtf-perf 0 keywords, 14 topics); 9 rows have keywords but no topics |

## Verdict

1. **The description bug is real and cwd-dependent** (Q1). The project's own record carries a real description in 125/138 cases (Q3), so publish should read the record of the path it publishes; when the record's description is a default, send none rather than the default (a blank About beats a wrong one).
2. **Homepage:** no repository uses a Pages `/stats` homepage; the two repokit-style Python projects that set one use their PyPI page (Q2). Default: the PyPI page for a project whose archetype publishes to PyPI (`python/pypi`), nothing otherwise; `--homepage URL` to choose.
3. **Keywords:** djdarcy's keywords are curated separately from topics (Q3), so do not overwrite existing keywords. Only an **empty** `keywords = []` at create time gets the topics, which is what `--topics` on create already does; publish should not edit pyproject.
4. **Topics:** 33/59 repositories have none, so the 0.10.4 `topics` step matters, but it needs topics from somewhere: publish's `--topics`, else the record's `topics` (0.10.4 writes them).

Not measured: GitLab (no setup there); organization-level defaults.
