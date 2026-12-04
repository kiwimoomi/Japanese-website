#!/usr/bin/env python3
"""Lists the Japanese + English product names in explore-products.js that still need a vocabulary breakdown,
into names-to-annotate.txt (one line each: Japanese <TAB> English <TAB> category). Run it in the folder with explore-products.js."""
import json, re
raw = open("explore-products.js", encoding="utf-8").read()
items = json.loads(raw[raw.index("=") + 1:].strip().rstrip(";"))
try: done = set(re.findall(r'^\s*"([^"]+)"\s*:', open("explore-vocab.js", encoding="utf-8").read(), re.M))
except OSError: done = set()
seen, lines = set(), []
for it in items:
    jp = it["jp"]
    if jp in seen or jp in done: continue
    seen.add(jp); lines.append(f'{jp}\t{it["en"]}\t{it["cat"]}')
open("names-to-annotate.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(f"{len(lines)} names written to names-to-annotate.txt ({len(done)} already have a breakdown)")
