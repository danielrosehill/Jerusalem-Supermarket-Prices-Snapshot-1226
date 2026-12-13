#!/usr/bin/env python3
"""Download the latest PriceFull + PromoFull for every store in config/stores.json.

Usage: uv run python -I scripts/fetch_feeds.py [--out data/raw/<yyyy-mm-dd>]
Stdlib only. Platform mechanics: docs/feeds.md.
"""
import argparse, datetime as dt, html, http.cookiejar, json, re, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (price-comparison research)"}


def opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def get(op, url, data=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers=UA)
    with op.open(req, timeout=180) as r:
        return r.read()


def ts(name):
    """Sort key: digits after chain-sub-store, i.e. the timestamp at the right-hand end."""
    return re.sub(r"\D", "", name.rsplit(".", 1)[0])[-14:].rjust(14, "0") if name else ""


def pick(names, prefix, chain_id, store_id):
    """Latest file of exactly this type for this store. Checking the chain id right after the
    prefix stops 'price' from matching 'pricefull' and 'promo' from matching 'promofull'."""
    out = []
    for n in names:
        low = n.lower()
        if not low.startswith(prefix + chain_id):
            continue
        segs = low[len(prefix + chain_id):].split(".")[0].lstrip("-").split("-")
        # 5-segment names: sub-store-date-time; 3-segment: store-timestamp
        sid = segs[1] if len(segs) >= 4 else segs[0]
        if sid == store_id:
            out.append(n)
    return max(out, key=ts) if out else None


def shufersal(op, store):
    files = {}
    for kind, cat in (("pricefull", 2), ("promofull", 4)):
        page = get(op, f"https://prices.shufersal.co.il/FileObject/UpdateCategory?catID={cat}&storeId={store['store_id_int']}").decode()
        urls = [html.unescape(u) for u in re.findall(r'https://pricesprodpublic[^"]+', page)]
        urls.sort(key=lambda u: ts(u.split("?")[0].rsplit("/", 1)[-1]))
        if urls:
            files[kind] = (urls[-1].split("?")[0].rsplit("/", 1)[-1], urls[-1])
    return files


def carrefour(op, store):
    page = get(op, "https://prices.carrefour.co.il/").decode()
    path = re.search(r"path\s*=\s*['\"](\d+)['\"]", page).group(1)
    names = sorted(set(re.findall(r"(?:PriceFull|PromoFull)\d+-[\d-]+\.(?:gz|xml)", page)))
    files = {}
    for kind in ("pricefull", "promofull"):
        n = pick(names, kind, store["chain_id"], store["store_id"])
        if n:
            files[kind] = (n, f"https://prices.carrefour.co.il/{path}/{n}")
    return files


def cerberus(op, store):
    base = "https://url.publishedprices.co.il"
    tok = lambda b: re.search(r'name="csrftoken" content="([^"]+)"', b.decode()).group(1)
    t = tok(get(op, f"{base}/login"))
    get(op, f"{base}/login/user", {"username": store["cerberus_user"], "password": "", "csrftoken": t})
    t = tok(get(op, f"{base}/file"))
    d = json.loads(get(op, f"{base}/file/json/dir", {"sEcho": 1, "iDisplayStart": 0, "iDisplayLength": 100000, "cd": "/", "csrftoken": t}))
    if d.get("error"):
        raise RuntimeError(f"cerberus listing error: {d['error']}")
    names = [x["name"] for x in d["aaData"]]
    files = {}
    for kind in ("pricefull", "promofull"):
        n = pick(names, kind, store["chain_id"], store["store_id"])
        if n:
            files[kind] = (n, f"{base}/file/d/{n}")
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "data/raw" / dt.date.today().isoformat()))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((ROOT / "config/stores.json").read_text())
    manifest = []
    for store in cfg["stores"]:
        op = opener()
        try:
            files = {"shufersal": shufersal, "carrefour": carrefour, "cerberus": cerberus}[store["platform"]](op, store)
        except Exception as e:
            print(f"FAIL {store['chain']}: {e}", file=sys.stderr); continue
        for kind in ("pricefull", "promofull"):
            if kind not in files:
                print(f"MISSING {store['chain']} {kind}", file=sys.stderr); continue
            name, url = files[kind]
            body = get(op, url)
            if body[:2] != b"\x1f\x8b" and b"<" not in body[:64]:
                print(f"BAD {store['chain']} {name}: not gzip/xml", file=sys.stderr); continue
            (out / f"{store['chain']}__{kind}__{name}").write_bytes(body)
            manifest.append({"chain": store["chain"], "store_id": store["store_id"], "kind": kind, "file": name,
                             "bytes": len(body), "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
            print(f"{store['chain']:<11} {kind:<9} {name} {len(body)//1024} KB")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
