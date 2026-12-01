"""Which notes folder do the house vaults use: private/notes/ or private/claude/notes/?
(2026-12-01, for the scaffold finding from the notepad-search create.)
Read-only. Counts files (not .gitkeep) in each, for every C:/code/*/private and
C:/code/*/*/private that holds a claude/ folder. Known-answer: git-repokit's
own vault has files in claude/notes/.
"""
from pathlib import Path

ROOT = Path("C:/code")


def files_in(p: Path) -> int:
    if not p.is_dir():
        return -1  # absent
    return sum(1 for f in p.rglob("*") if f.is_file() and f.name != ".gitkeep")


rows = []
for priv in list(ROOT.glob("*/private")) + list(ROOT.glob("*/*/private")):
    if not (priv / "claude").is_dir():
        continue
    rows.append((str(priv.relative_to(ROOT)), files_in(priv / "notes"), files_in(priv / "claude" / "notes")))

def kind(top, nested):
    t = "absent" if top < 0 else ("empty" if top == 0 else "used")
    n = "absent" if nested < 0 else ("empty" if nested == 0 else "used")
    return t, n

from collections import Counter
c = Counter(kind(t, n) for _, t, n in rows)
print(f"vaults with a claude/ folder: {len(rows)}")
print("  (private/notes, private/claude/notes) -> count")
for k, v in sorted(c.items()):
    print(f"  {k}: {v}")
print(f"  sum: {sum(c.values())}")
print("known-answer git-repokit:", [r for r in rows if r[0].replace('\\', '/') == 'git-repokit/private'])
print("vaults that use top-level private/notes:")
for name, t, n in rows:
    if t > 0:
        print(f"  {name}: private/notes {t} files, claude/notes {n if n >= 0 else 'absent'}")
