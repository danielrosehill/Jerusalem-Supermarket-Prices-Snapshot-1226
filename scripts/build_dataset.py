#!/usr/bin/env python3
"""Normalise raw PriceFull/PromoFull files into analysis tables.

Usage: uv run --with pandas --with pyarrow python -I scripts/build_dataset.py data/raw/<date> [--out data/processed/<date>]
Outputs (Parquet + CSV): prices, promotions, product_comparison, chain_summary. Schema: docs/schema.md.
"""
import argparse, gzip, json, re, sys, xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
QTY_UNIT = {"גרם": ("kg", 0.001), "קילוגרם": ("kg", 1), "מיליליטר": ("l", 0.001), "ליטר": ("l", 1),
            "יחידות": ("unit", 1), "יחידה": ("unit", 1), "מטרים": ("m", 1)}


def load(path):
    raw = Path(path).read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return ET.fromstring(raw)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def comparable(code):
    """Cross-chain barcode: GTIN-8/12/13, excluding in-store codes (prefix 2x, 13 digits) and short internal codes."""
    return bool(re.fullmatch(r"\d{8}|\d{12}|\d{13}", code or "")) and not (len(code) == 13 and code[0] == "2")


def weighted_uom_factor(uom):
    """Multiplier turning a weighted item's ItemPrice into price per kg/l. None if unrecognised."""
    u = (uom or "").replace(" ", "").replace('"', "")
    if u in ("100גרם",): return "kg", 10
    if u in ("100מיליליטר", "100מל"): return "l", 10
    if u in ("קילוגרם", "1קילוגרם", "קג"): return "kg", 1
    if u in ("ליטר", "1ליטר"): return "l", 1
    return None, None


def parse_prices(path, store, date):
    root = load(path)
    hdr = lambda *t: next((root.findtext(x) for x in t if root.findtext(x)), "")
    rows = []
    for it in root.iter("Item"):
        g = lambda t: (it.findtext(t) or "").strip()
        price = num(g("ItemPrice")); weighted = g("bIsWeighted") == "1"
        qty = num(g("Quantity")); unit, f = QTY_UNIT.get(g("UnitQty"), (None, None))
        if weighted:
            unit, wf = weighted_uom_factor(g("UnitOfMeasure"))
            ppu = price * wf if wf else np.nan
        else:
            std_qty = qty * f if (f and qty and qty > 0) else np.nan
            ppu = price / std_qty if std_qty == std_qty else np.nan
        rows.append({
            "snapshot_date": date, "chain": store["chain"], "chain_id": hdr("ChainId", "ChainID"),
            "sub_chain_id": hdr("SubChainId", "SubChainID"), "store_id": hdr("StoreId", "StoreID"),
            "item_code": g("ItemCode"), "is_comparable_barcode": comparable(g("ItemCode")),
            "item_name": g("ItemName"), "manufacturer": g("ManufacturerName") or g("ManufactureName"),
            "manufacture_country": g("ManufactureCountry"), "is_weighted": weighted,
            "quantity": qty, "unit_qty": g("UnitQty"), "unit_of_measure": g("UnitOfMeasure"),
            "qty_in_package": num(g("QtyInPackage")), "allow_discount": g("AllowDiscount") == "1",
            "price": price, "feed_unit_of_measure_price": num(g("UnitOfMeasurePrice")),
            "std_unit": unit, "price_per_std_unit": ppu,
            "price_update_time": g("PriceUpdateDate") or g("PriceUpdateTime"),
        })
    return pd.DataFrame(rows)


def parse_promos(path, store, date):
    root = load(path); rows = []
    for p in root.iter("Promotion"):
        g = lambda t: (p.findtext(t) or "").strip()
        club = (g("ClubID") or g("Clubs/ClubId")).split(" ")[0].split("-")[0] or "0"
        for it in p.iter("PromotionItem") if p.find(".//PromotionItem") is not None else p.iter("Item"):
            h = lambda t: (it.findtext(t) or p.findtext(t) or "").strip()
            rows.append({
                "snapshot_date": date, "chain": store["chain"], "store_id": store["store_id"],
                "promotion_id": g("PromotionID") or g("PromotionId"), "description": g("PromotionDescription"),
                "item_code": h("ItemCode"), "reward_type": h("RewardType"), "min_qty": num(h("MinQty")),
                "max_qty": num(h("MaxQty")), "discounted_price": num(h("DiscountedPrice")),
                "discount_rate": num(h("DiscountRate")), "club_id": club, "is_open_to_all": club == "0",
                "start": g("PromotionStartDateTime") or g("PromotionStartDate"),
                "end": g("PromotionEndDateTime") or g("PromotionEndDate"),
                "promotion_days": g("PromotionDays"), "additional_restrictions": g("AdditionalRestrictions"),
                "is_coupon": g("AdditionalIsCoupon") == "1",
            })
    return pd.DataFrame(rows)


BALADI_UNIT = {"gram": ("kg", 0.001), "kilogram": ("kg", 1), "ml": ("l", 0.001), "liter": ("l", 1), "ltr": ("l", 1),
               "oz": ("kg", 0.0283495), "lb": ("kg", 0.453592), "fl oz": ("l", 0.0295735),
               "item": ("unit", 1), "ct": ("unit", 1), "pc": ("unit", 1), "pk": ("unit", 1), "pack": ("unit", 1), "meter": ("m", 1)}


def parse_baladi(path, date):
    """Baladi storefront catalogue (Self-Point retailer 1291, branch 1733), from scripts/baladi_crawl.js.
    Not a Price Transparency Law feed: source = 'storefront'. Weighable items are priced per kg."""
    recs = json.loads(Path(path).read_text())["products"]
    rows = []
    for r in recs:
        code = r.get("barcode") or ""
        unit, f = BALADI_UNIT.get((r.get("unit") or "").lower(), (None, None))
        w = r.get("weight") or 0
        price = r.get("regular_price") or np.nan
        if r.get("is_weighable"):
            unit, ppu = "kg", price
        else:
            ppu = price / (w * f) if (f and w) else np.nan
        sale = r.get("sale_price")
        tags = r.get("tags") or []; sup = r.get("supervisions") or []
        rows.append({
            "snapshot_date": date, "chain": "baladi", "chain_id": "", "sub_chain_id": "", "store_id": "1733",
            "item_code": code, "is_comparable_barcode": comparable(code), "item_name": r.get("name_he") or "",
            "manufacturer": r.get("brand_he") or r.get("brand_en") or "", "manufacture_country": "|".join(r.get("origin") or []),
            "is_weighted": bool(r.get("is_weighable")), "quantity": w, "unit_qty": r.get("unit") or "", "unit_of_measure": "",
            "qty_in_package": r.get("number_of_items"), "allow_discount": True, "price": price,
            "feed_unit_of_measure_price": np.nan, "std_unit": unit, "price_per_std_unit": ppu, "price_update_time": "",
            "promo_unit_price": sale if (sale and sale < price) else np.nan, "promo_min_qty": 1 if (sale and sale < price) else np.nan,
            "promo_id": "storefront_sale" if (sale and sale < price) else np.nan,
            "source": "storefront", "name_en": r.get("name_en"), "baladi_product_id": r.get("id"),
            "kosher_tag": "Kosher" in tags, "kosher_supervisions": "|".join(sup),
            "is_kosher_indicated": ("Kosher" in tags) or bool(sup), "is_out_of_stock": r.get("is_out_of_stock"),
            "baladi_tags": "|".join(tags),
        })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("raw"); ap.add_argument("--out")
    ap.add_argument("--baladi", help="path to baladi__catalogue.json (storefront crawl, scripts/baladi_crawl.js); omitted from the public build")
    a = ap.parse_args(); raw = Path(a.raw); date = raw.name
    out = Path(a.out or ROOT / "data/processed" / date); out.mkdir(parents=True, exist_ok=True)
    stores = {s["chain"]: s for s in json.loads((ROOT / "config/stores.json").read_text())["stores"]}
    P, R = [], []
    for f in sorted(raw.glob("*__*__*")):
        chain, kind, _ = f.name.split("__", 2)
        (P if kind == "pricefull" else R).append((parse_prices if kind == "pricefull" else parse_promos)(f, stores[chain], date))
    prices = pd.concat(P, ignore_index=True); promos = pd.concat(R, ignore_index=True)
    prices["source"] = "price_transparency_feed"

    # Effective single-basket price: best open-to-all, non-coupon promo valid on the snapshot date,
    # per unit = DiscountedPrice / MinQty, kept only if it undercuts the shelf price.
    d = pd.Timestamp(date)
    v = promos[promos.is_open_to_all & ~promos.is_coupon & (promos.discounted_price > 0)].copy()
    v = v[(pd.to_datetime(v.start, errors="coerce") <= d + pd.Timedelta(days=1)) & (pd.to_datetime(v.end, errors="coerce") >= d)]
    v["promo_unit_price"] = v.discounted_price / v.min_qty.where(v.min_qty >= 1, 1)
    best = v.sort_values("promo_unit_price").drop_duplicates(["chain", "item_code"])[["chain", "item_code", "promo_unit_price", "min_qty", "promotion_id"]]
    best = best.rename(columns={"min_qty": "promo_min_qty", "promotion_id": "promo_id"})
    prices = prices.merge(best, on=["chain", "item_code"], how="left")
    bad = prices.promo_unit_price >= prices.price
    prices.loc[bad, ["promo_unit_price", "promo_min_qty", "promo_id"]] = np.nan
    if a.baladi:
        prices = pd.concat([prices, parse_baladi(a.baladi, date)], ignore_index=True)
    prices["effective_price"] = prices.promo_unit_price.fillna(prices.price)

    # Cross-chain comparison on comparable, non-weighted barcodes (same SKU = same pack size).
    c = prices[prices.is_comparable_barcode & ~prices.is_weighted & (prices.price > 0)].drop_duplicates(["chain", "item_code"])
    chains = sorted(c.chain.unique())
    wide = c.pivot(index="item_code", columns="chain", values="price")
    weff = c.pivot(index="item_code", columns="chain", values="effective_price")
    names = c.sort_values("chain").groupby("item_code").agg(item_name=("item_name", "first"), manufacturer=("manufacturer", "first"))
    comp = names.join(wide.add_prefix("price__")).join(weff.add_prefix("effective__"))
    comp["n_chains"] = wide.notna().sum(1)
    for tag, w in (("", wide), ("effective_", weff)):
        comp[f"{tag}min"] = w.min(1); comp[f"{tag}max"] = w.max(1); comp[f"{tag}median"] = w.median(1)
        comp[f"{tag}cv"] = w.std(1, ddof=0) / w.mean(1)
        comp[f"{tag}range_pct"] = (w.max(1) - w.min(1)) / w.min(1) * 100
        comp[f"{tag}cheapest_chains"] = w.apply(lambda r: "|".join(r.index[r == r.min()]) if r.notna().any() else "", axis=1)
    comp["max_chains_same_price"] = wide.apply(lambda r: r.dropna().value_counts().max() if r.notna().any() else 0, axis=1)
    comp = comp.reset_index()

    # Chain summary over products stocked by every chain (common basket).
    full = comp[comp.n_chains == len(chains)]
    summ = []
    for ch in chains:
        rel = (full[f"price__{ch}"] / full["median"])
        summ.append({"chain": ch, "skus_in_feed": int((prices.chain == ch).sum()),
                     "comparable_skus": int((c.chain == ch).sum()),
                     "common_basket_items": len(full),
                     "common_basket_total_shelf": round(full[f"price__{ch}"].sum(), 2),
                     "common_basket_total_effective": round(full[f"effective__{ch}"].sum(), 2),
                     "price_index_vs_median": round(rel.mean() * 100, 2),
                     "share_cheapest_pct": round(full.cheapest_chains.str.split("|").apply(lambda x: ch in x).mean() * 100, 1),
                     "share_on_promo_pct": round(((prices.chain == ch) & prices.promo_unit_price.notna()).sum() / (prices.chain == ch).sum() * 100, 1)})
    summ = pd.DataFrame(summ)

    for name, df in (("prices", prices), ("promotions", promos), ("product_comparison", comp), ("chain_summary", summ)):
        df.to_parquet(out / f"{name}.parquet", index=False); df.to_csv(out / f"{name}.csv", index=False)
    print(f"prices {len(prices)}  promos {len(promos)}  compared {len(comp)}  common-to-all {len(full)}")
    print(summ.to_string(index=False))
    print("identical price at all chains:", int((full.max_chains_same_price == len(chains)).sum()), "of", len(full))


if __name__ == "__main__":
    main()
