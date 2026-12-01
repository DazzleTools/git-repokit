"""Measure: what GitHub repository metadata do djdarcy's projects carry, and what do
their local records say? (2026-11-19, for git-repokit 0.10.5's publish fix.)

Decision it feeds: (Q2) whether the default "A new project repository" has leaked
elsewhere, and which homepage default fits (PyPI page, Pages /stats, docs site,
none); (Q3) whether .repokit.json usually carries a description, and whether
pyproject keywords track GitHub topics.

Read-only: `gh repo list` (no writes) and file reads under C:/code.
Known-answer check: DazzleTools/wtf-perf must show up, and git-repokit's own
.repokit.json must be found.
Run: python tests/one-offs/thinking/measure-publish-metadata/probe.py
"""
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

try:
    import tomllib
except ImportError:  # 3.10
    import tomli as tomllib

OWNERS = ["djdarcy", "DazzleTools"]
DEFAULT_DESC = "A new project repository"
ROOT = Path("C:/code")


def gh_repos(owner):
    out = subprocess.run(
        ["gh", "repo", "list", owner, "--limit", "400", "--json",
         "nameWithOwner,description,homepageUrl,repositoryTopics,isPrivate,isFork,isArchived"],
        capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        return None, out.stderr.strip()
    return json.loads(out.stdout), None


def homepage_kind(url):
    if not url:
        return "none"
    u = url.lower()
    if "pypi.org" in u:
        return "pypi"
    if "github.io" in u and "/stats" in u:
        return "pages-stats"
    if "github.io" in u:
        return "pages-other"
    return "other"


def main():
    repos, errors = [], []
    for owner in OWNERS:
        data, err = gh_repos(owner)
        if data is None:
            errors.append(f"{owner}: {err}")
            continue
        repos += data
    print(f"Q2: {len(repos)} repositories listed ({', '.join(OWNERS)}); errors: {errors or 'none'}")
    names = {r["nameWithOwner"] for r in repos}
    print(f"  known-answer: DazzleTools/wtf-perf present = {'DazzleTools/wtf-perf' in names}")

    own = [r for r in repos if not r["isFork"]]
    desc = Counter()
    homes = Counter()
    topics_count = Counter()
    default_named = []
    for r in own:
        d = (r.get("description") or "").strip()
        if not d:
            desc["empty"] += 1
        elif d == DEFAULT_DESC:
            desc["default"] += 1
            default_named.append(r["nameWithOwner"])
        else:
            desc["real"] += 1
        homes[homepage_kind(r.get("homepageUrl"))] += 1
        n = len(r.get("repositoryTopics") or [])
        topics_count["0" if n == 0 else "1-4" if n <= 4 else "5+"] += 1
    print(f"  non-fork: {len(own)} (forks excluded: {len(repos) - len(own)})")
    print(f"  description: {dict(desc)}  (sum {sum(desc.values())})")
    print(f"  default-described: {default_named}")
    print(f"  homepage: {dict(homes)}  (sum {sum(homes.values())})")
    print(f"  topics: {dict(topics_count)}  (sum {sum(topics_count.values())})")
    examples = [(r["nameWithOwner"], r["homepageUrl"]) for r in own if r.get("homepageUrl")][:12]
    print("  homepage examples:")
    for n, u in examples:
        print(f"    {n}: {u}")

    # Q3: local repokit records (depth 1-3 under C:/code; skip private/, node_modules, tests)
    by_name = {r["nameWithOwner"].split("/")[1].lower(): r for r in own}
    records = []
    for p in ROOT.glob("**/.repokit.json"):
        parts = {x.lower() for x in p.parts}
        if len(p.relative_to(ROOT).parts) > 4 or parts & {"private", "node_modules", "tests", "old_test_runs", "build", "dist"}:
            continue
        records.append(p)
    print(f"\nQ3: {len(records)} .repokit.json found (depth <= 4, excluding private/tests/build)")
    print(f"  known-answer: git-repokit's own record found = {any(str(p).replace(chr(92), '/').lower().endswith('git-repokit/.repokit.json') for p in records)}")
    has_desc = unreadable = 0
    kw_rows = []
    default_records = []
    for p in records:
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            unreadable += 1
            continue
        d = (rec.get("description") or "").strip()
        if d:
            has_desc += 1
            if d in (DEFAULT_DESC, "A new project"):
                default_records.append(str(p.parent.relative_to(ROOT)))
        pp = p.parent / "pyproject.toml"
        kws = None
        if pp.is_file():
            try:
                kws = tomllib.loads(pp.read_text(encoding="utf-8")).get("project", {}).get("keywords")
            except (OSError, ValueError):
                kws = "unreadable"
        gh = by_name.get(p.parent.name.lower()) or by_name.get(str(rec.get("project_name") or "").lower())
        if gh is not None and isinstance(kws, list):
            topics = {t["name"] for t in (gh.get("repositoryTopics") or [])}
            kw_rows.append((p.parent.name, len(kws), len(topics), len(set(k.lower() for k in kws) & topics)))
    print(f"  with a description: {has_desc}; without: {len(records) - has_desc - unreadable}; unreadable: {unreadable}  (sum {len(records)})")
    print(f"  of those, a default ('{DEFAULT_DESC}' / 'A new project'): {len(default_records)}; real: {has_desc - len(default_records)}")
    for d in default_records[:15]:
        print(f"    default: {d}")
    print(f"  keywords vs topics (repos with both a pyproject and a GitHub match): {len(kw_rows)}")
    for name, k, t, both in sorted(kw_rows):
        print(f"    {name}: keywords {k}, topics {t}, shared {both}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
