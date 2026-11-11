"""Check which (c) macros match allowlist patterns."""
import re
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).parent.parent
df = pd.read_csv(ROOT / "results" / "orphans_classified.csv")
cat_c = df[df["category"] == "c"]["macro"].tolist()

patterns = []
with open(ROOT / "checks" / "orphan_allowlist.txt", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        pat = line.split(";")[0].strip()
        patterns.append(pat)

hits = []
for macro in cat_c:
    for pat in patterns:
        try:
            if re.match(pat + r"$", macro):
                hits.append((macro, pat))
                break
        except Exception:
            pass

print(f"Macros (c) que batem na allowlist: {len(hits)}")
for m, p in hits:
    print(f"  {m!r}  <- padrao: {p!r}")
print()
print(f"Total (c): {len(cat_c)}")
print(f"(c) sem match na allowlist (= FAILs esperados): {len(cat_c) - len(hits)}")
print()
print("Todos os (c):")
for m in sorted(cat_c):
    print(f"  {m}")
