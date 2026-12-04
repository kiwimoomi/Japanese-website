#!/usr/bin/env python3
"""Collects real products from Convini Now (all pages) and konbiniDB (optional) into explore-products.js
for the Nihongo Konbini "Explore the Store" page. For personal study use. Run on your own computer (needs internet):

    python3 build_explore_products.py                 # Convini Now, all pages (~900 products, about 20 minutes)
    python3 build_explore_products.py --konbinidb 20  # also read 20 konbiniDB listing pages (30 products each)
    python3 build_explore_products.py --limit 50      # quick test run
    python3 build_explore_products.py --konbinidb 10 --kdb-section beverages-alcohol   # konbiniDB drinks only

Nothing is invented: a product is written only if its page gives a name, a Japanese name, a photo URL and a source URL.
Results are cached in explore-cache.json, so you can stop and resume. Put the output next to the HTML file."""
import re, sys, json, time, html, argparse, urllib.request, urllib.robotparser
UA = "NihongoKonbini-personal-study/1.0"
CN = "https://www.convini-now.com"
CATMAP = {"onigiri": "onigiri", "bento": "bento", "bread": "sandwiches", "sweets": "desserts", "ice-cream": "desserts"}
KDB_CAT = {"rice-bento-sushi": "bento", "bread-sandwiches": "sandwiches", "noodles-pasta-gratin": "noodles", "beverages-alcohol": "drinks",
           "sweets-snacks-ice-cream": None, "deli-salad": None, "foods-frozen-foods": None, "daily-goods-electronics": "essentials"}

def get(url, delay=1.0):
    for attempt in range(1, 5):
        time.sleep(delay * attempt * (3 if attempt > 1 else 1))
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
        with urllib.request.urlopen(req, timeout=30) as r:
            page = r.read().decode("utf-8", "replace")
        if "request is being verified" not in page and "One moment, please" not in page: return page   # anti-bot page: wait and retry
        print("  (site asked to verify, retrying)", flush=True)
    raise RuntimeError("blocked by site verification: " + url)

def meta(page, prop):
    m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']*)["\']' % re.escape(prop), page) or \
        re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']%s["\']' % re.escape(prop), page)
    return html.unescape(m.group(1)).strip() if m else ""

def text_lines(page):
    page = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    return [html.unescape(l).strip() for l in re.sub(r"<[^>]+>", "\n", page).split("\n") if l.strip()]

def convini_list_page(n):
    page = get(f"{CN}/en?prefecture=JP-13&page={n}")
    links = re.findall(r'href=["\'](/en/products/[A-Za-z0-9-]+)(?:\?[^"\']*)?["\']', page)
    last = re.search(r"(\d+)\s*/\s*(\d+)", " ".join(text_lines(page)))
    return list(dict.fromkeys(links)), (int(last.group(2)) if last else None)

def convini_product(path):
    url = CN + path
    page = get(url)
    image, title = meta(page, "og:image"), meta(page, "og:title")
    if not image or "opengraph-image" in image: return None
    en = re.sub(r"\s*\|\s*[^|]+$", "", title)
    store = title.rsplit("|", 1)[-1].strip() if "|" in title else ""
    price = re.search(r"¥\s?([\d,]+)", meta(page, "og:description"))
    lines = text_lines(page); jp = ""
    for i, l in enumerate(lines):
        if l == "Japanese product name" and i + 1 < len(lines): jp = lines[i + 1]; break
    h1 = page.find("<h1"); cats = re.findall(r"/en/categories/([a-z-]+)", page[:h1] if h1 > 0 else page)
    cat = CATMAP.get(cats[-1]) if cats else None
    if not (en and jp and cat): return None
    return {"cat": cat, "jp": jp, "en": en, "image": image, "price": "¥" + price.group(1) if price else "", "store": store, "url": url}

LAW = "lawson/all-products/original-products/"
PRESETS = {
 "drinks": ["familymart/beverages", "familymart/famimaru/famimaru/beverages", "7-eleven/7-premium/soft-drinks", LAW + "chilled-beverages",
            LAW + "lawson-original/drinks", LAW + "lawson-original/beverages", "natural-lawson/products-list/drinks", "lawson-store-100/products-list/beverages"],
 "snacks": ["7-eleven/7-premium/sweets/snacks", LAW + "natural-lawson-snacks", LAW + "lawson-original/sweets-snacks", "lawson-store-100/products-list/snacks"],
 "candy": ["7-eleven/7-premium/sweets/candy-gum", "7-eleven/7-premium/sweets/chocolate-baked-goods", "7-eleven/7-premium/sweets/japanese-sweets", "7-eleven/7-premium/sweets/snacks", "familymart/sweets-confections", "familymart/famimaru/famimaru-sweets/sweets-confections"],
 "noodles": [LAW + "lawson-original/cup-noodles", "7-eleven/japanese-noodles", "familymart/famimaru/famimaru-kitchen/japanese-noodles", LAW + "japanese-noodles"],
}
PRESET_CAT = {"drinks": "drinks", "snacks": "snacks", "noodles": "noodles", "candy": "snacks"}   # candy goes under your Snacks filter
def store_of(path):
    return ("7-Eleven" if path.startswith("7-eleven") else "FamilyMart" if path.startswith("familymart") else "Lawson Store 100" if path.startswith("lawson-store-100")
            else "Natural Lawson" if path.startswith("natural-lawson") else "Lawson")

SWEET_WORDS = ("candy", "gum", "chocolate", "sweet", "confection", "snack", "gummy", "cookie", "biscuit")
def discover_sweets():
    """reads konbiniDB's own sidebar and returns every section whose name looks like candy / chocolate / sweets / snacks (all chains)"""
    page = get("https://konbinidb.com/en/product/")
    found = re.findall(r'href=["\'](?:https://konbinidb\.com)?/en/product/([a-z0-9/-]+?)/["\']', page)
    out = [f for f in dict.fromkeys(found) if not re.search(r"/\d+$|^\d+$", f) and any(w in f.split("/")[-1] for w in SWEET_WORDS)]
    print("sweet sections found:", *out, sep="\n  ", flush=True); return out

def kdb_list_page(n, section=""):
    base = "https://konbinidb.com/en/product/" + (section.strip("/") + "/" if section else "")
    page = get(f"{base}page/{n}/" if n > 1 else base)
    return list(dict.fromkeys(re.findall(r'href=["\'](?:https://konbinidb\.com)?(/en/product/[a-z0-9-]+/\d+/)["\']', page)))

def kdb_product(url, cat=None, store=""):
    if url.startswith("/"): url = "https://konbinidb.com" + url
    page = get(url)
    image = meta(page, "og:image")
    if not image or image.endswith("konminidb_logo_2.png") or "no_image" in image: return None    # no real photo: skip
    lines = text_lines(page); jp = en = price = ""
    for i, l in enumerate(lines):
        if l == "Product" and lines[i + 1:i + 2] == ["Name"] and i + 3 < len(lines): jp, en = lines[i + 2], lines[i + 3]
        if l == "Price" and i + 1 < len(lines): m = re.search(r"¥\s?([\d,]+)", lines[i + 1]); price = "¥" + m.group(1) if m else price
    cat = cat or KDB_CAT.get(url.split("/product/")[1].split("/")[0])
    if not (jp and en and cat): return None                                                          # category unknown: skip rather than guess
    return {"cat": cat, "jp": jp, "en": en, "image": image, "price": price, "store": store, "url": url}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--konbinidb", type=int, default=0); ap.add_argument("--kdb-section", default="", help="konbiniDB section to read, e.g. beverages-alcohol"); ap.add_argument("--preset", choices=list(PRESETS) + ["sweets", "all"], help="read konbiniDB drinks / snacks / noodles sections"); ap.add_argument("--pages", type=int, default=15, help="max listing pages per section"); ap.add_argument("--no-convini", action="store_true"); a = ap.parse_args()
    rp = urllib.robotparser.RobotFileParser(CN + "/robots.txt"); rp.read()
    try: cache = json.load(open("explore-cache.json", encoding="utf-8"))
    except Exception: cache = {}
    def save(): json.dump(cache, open("explore-cache.json", "w", encoding="utf-8"), ensure_ascii=False)
    paths, n, last = [], 1, (0 if a.no_convini else 1)
    while n <= last:
        links, found = convini_list_page(n); last = found or last; paths += links; print(f"list page {n}/{last}: {len(links)} products", flush=True); n += 1
    todo = [p for p in dict.fromkeys(paths) if rp.can_fetch(UA, CN + p)]
    for i, p in enumerate(todo[: a.limit or None], 1):
        if p in cache: continue
        try: cache[p] = convini_product(p)
        except Exception as e: print("skip", p, e); continue
        if i % 20 == 0: save(); print(f"  {i}/{len(todo)}", flush=True)
    names = list(PRESETS) if a.preset == "all" else [a.preset] if a.preset else []
    jobs = []
    for name in names: jobs += [("candy", q) for q in discover_sweets()] if name == "sweets" else [(name, q) for q in PRESETS[name]]
    for name, path in jobs:
        if True:
            for n in range(1, a.pages + 1):
                try: links = kdb_list_page(n, path)
                except Exception as e: print(f"  {path} page {n}: {e}"); break
                new = [u for u in links if u not in cache and "https://konbinidb.com" + u not in cache]
                if not links: break
                for u in new:
                    try: cache["https://konbinidb.com" + u] = kdb_product(u, PRESET_CAT[name], store_of(path))
                    except Exception as e: print("skip", u, e)
                print(f"{name}: {path} page {n}: {len(links)} listed, {len(new)} new", flush=True); save()
    for n in range(1, a.konbinidb + 1):
        for u in kdb_list_page(n, a.kdb_section):
            if u in cache: continue
            try: cache[u] = kdb_product(u)
            except Exception as e: print("skip", u, e)
        save(); print(f"konbiniDB list page {n} done", flush=True)
    save(); items = [v for v in cache.values() if v]
    open("explore-products.js", "w", encoding="utf-8").write("window.EX_EXTRA=" + json.dumps(items, ensure_ascii=False, indent=1) + ";\n")
    print(f"wrote {len(items)} products to explore-products.js ({sum(1 for v in cache.values() if not v)} skipped for missing photo, Japanese name or category)")
main()
