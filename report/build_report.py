#!/usr/bin/env python3
"""Build the point-in-time PDF report.

Usage: uv run --with pandas --with pyarrow --with matplotlib --with weasyprint --with python-bidi \
         python -I report/build_report.py data/processed/<date> <benchmark-repo>/results/<date> [--out report/<file>.pdf]
"""
import argparse, base64, html, io, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np, pandas as pd
try:
    from bidi import get_display
except ImportError:
    from bidi.algorithm import get_display

STORES = ["baladi", "carrefour", "osher-ad", "rami-levy", "shufersal", "yochananof"]  # fixed order -> fixed colour
LABEL = {"baladi": "Baladi (online)", "carrefour": "Carrefour Hyper", "osher-ad": "Osher Ad", "rami-levy": "Rami Levy",
         "shufersal": "Shufersal Deal", "yochananof": "Yochananof"}
COLOR = dict(zip(STORES, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]))
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": TXT2,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False, "axes.spines.right": False})


def svg(fig):
    b = io.StringIO(); fig.savefig(b, format="svg", bbox_inches="tight"); plt.close(fig)
    return b.getvalue()[b.getvalue().index("<svg"):]


def hbar(values, title, fmt, ref=None, xlabel=""):
    v = values.sort_values()
    fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(v) + 0.6))
    ax.barh([LABEL.get(k, k) for k in v.index], v.values, color=[COLOR.get(k, "#257de0") for k in v.index], height=0.6)
    for i, x in enumerate(v.values):
        ax.text(x, i, " " + fmt(x), va="center", color=TXT, fontsize=8.5)
    if ref is not None:
        ax.axvline(ref, color=TXT2, lw=1, ls=(0, (3, 3)))
    ax.set_xlim(0 if ref is None else min(v.min(), ref) * 0.9, v.max() * 1.15)
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True); ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left", color=TXT, fontsize=10)
    return svg(fig)


def grouped(df, cols, names, colors, title, fmt):
    df = df.sort_values(cols[0])
    fig, ax = plt.subplots(figsize=(6.4, 0.36 * len(df) + 0.6))
    y = np.arange(len(df)); h = 0.36
    for j, (c, n, col) in enumerate(zip(cols, names, colors)):
        ys = y + (j - 0.5) * (h + 0.04)
        ax.barh(ys, df[c], height=h, color=col, label=n)
        for yy, x in zip(ys, df[c]):
            ax.text(x, yy, " " + fmt(x), va="center", fontsize=8, color=TXT)
    ax.set_yticks(y, [LABEL.get(k, k) for k in df.index]); ax.set_xlim(0, df[cols].max().max() * 1.18)
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=8); ax.set_title(title, loc="left", color=TXT, fontsize=10, pad=18)
    return svg(fig)


def hist(x, title, xlabel, bins, ref=None):
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    ax.hist(x, bins=bins, color="#257de0", edgecolor="white", linewidth=1.5)
    if ref is not None:
        ax.axvline(ref, color=TXT, lw=1, ls=(0, (3, 3)))
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True); ax.set_xlabel(xlabel); ax.set_ylabel("products")
    ax.set_title(title, loc="left", color=TXT, fontsize=10)
    return svg(fig)


def diverging(s, title):
    s = s.sort_values()
    fig, ax = plt.subplots(figsize=(6.4, 0.3 * len(s) + 0.8))
    cols = ["#257de0" if v < 0 else "#ec4647" for v in s.values]
    ax.barh(list(s.index), s.values, color=cols, height=0.62)
    for i, v in enumerate(s.values):
        ax.text(v, i, (" " if v >= 0 else "") + f"{v:+.0f}%" + ("" if v >= 0 else " "), va="center", ha="left" if v >= 0 else "right", fontsize=7.5, color=TXT)
    ax.axvline(0, color=TXT2, lw=0.8); lim = max(abs(s).max() * 1.3, 10); ax.set_xlim(-lim, lim)
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True); ax.set_xlabel("Baladi vs cheapest Talpiot store, median %")
    ax.set_title(title, loc="left", color=TXT, fontsize=10)
    return svg(fig)


def table(df, cls=""):
    return df.to_html(index=False, classes=cls, border=0, na_rep="–", escape=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("processed"); ap.add_argument("basket"); ap.add_argument("--out")
    a = ap.parse_args(); d = Path(a.processed); bdir = Path(a.basket); date = d.name
    c = pd.read_parquet(d / "product_comparison.parquet"); p = pd.read_parquet(d / "prices.parquet")
    s = pd.read_parquet(d / "chain_summary.parquet").set_index("chain")
    bt = pd.read_csv(bdir / "basket_totals.csv").set_index("store")
    bts = pd.read_csv(bdir.parent / (bdir.name + "-shelf") / "basket_totals.csv").set_index("store")
    bl = pd.read_csv(bdir / "basket_lines.csv")
    raw_bal = pd.DataFrame(json.loads((d.parent.parent / "raw" / date / "baladi__catalogue.json").read_text())["products"])

    pc = [f"price__{k}" for k in STORES]
    full = c[c.n_chains == len(STORES)]
    talp = [x for x in pc if x != "price__baladi"]
    b = c[c.price__baladi.notna() & c[talp].notna().any(axis=1)].copy()
    b["ratio"] = b.price__baladi / b[talp].min(axis=1)
    b = b.merge(raw_bal[["barcode", "family"]].dropna().drop_duplicates("barcode"), left_on="item_code", right_on="barcode", how="left")
    fam = b.groupby("family").agg(n=("ratio", "size"), med=("ratio", "median")).query("n >= 8")
    fam_s = pd.concat([fam.med.nsmallest(10), fam.med.nlargest(10)]).sub(1).mul(100)
    t5 = c[c[talp].notna().sum(axis=1) >= 4]
    t5_range = ((t5[talp].max(axis=1) - t5[talp].min(axis=1)) / t5[talp].min(axis=1) * 100)
    identical4 = int((t5[talp].nunique(axis=1) == 1).sum())
    kosher = p[(p.chain == "baladi")].is_kosher_indicated.fillna(False).astype(bool)
    st = {
        "n_prices": len(p), "n_full": len(full), "n_b": len(b),
        "b_cheaper": (b.ratio < 1).mean() * 100, "b_equal": (b.ratio == 1).mean() * 100, "b_dearer": (b.ratio > 1).mean() * 100,
        "b_med": b.ratio.median(), "t5_n": len(t5), "t5_zero": (t5_range == 0).mean() * 100, "t5_med": t5_range.median(),
        "identical4": identical4, "kosher_pct": kosher.mean() * 100, "kosher_n": int(kosher.sum()),
    }

    charts = {
        "index": hbar(s.price_index_vs_median, f"Price index on the {st['n_full']} products all six stores sell (median = 100)", lambda x: f"{x:.1f}", ref=100),
        "basket": grouped(bt, ["same_sku", "cheapest"], ["Same products", "Cheapest equivalents"], ["#257de0", "#6a4ce2"],
                          "Our weekly household basket, ₪ (with open promotions)", lambda x: f"₪{x:.0f}"),
        "promo": grouped(s.rename(columns={"common_basket_total_shelf": "shelf", "common_basket_total_effective": "eff"}),
                         ["shelf", "eff"], ["Shelf price", "With open promotions"], ["#257de0", "#6a4ce2"],
                         f"Cost of the {st['n_full']}-product common basket, ₪", lambda x: f"₪{x:,.0f}"),
        "cheapest": hbar(s.share_cheapest_pct, "Share of common-basket products where the store is cheapest (ties count)", lambda x: f"{x:.0f}%"),
        "ratio": hist(b.ratio.clip(0.4, 2.0), f"Baladi price ÷ cheapest Talpiot price, {st['n_b']:,} matched products", "ratio (1.0 = same price; clipped to 0.4–2.0)", bins=np.arange(0.4, 2.05, 0.05), ref=1.0),
        "spread": hist(t5_range.clip(0, 60), f"Price spread across Talpiot stores, {st['t5_n']:,} products sold by ≥4 of 5", "(max − min) ÷ min, % (clipped at 60%)", bins=np.arange(0, 62, 2)),
        "families": diverging(fam_s, "Baladi by category: 10 cheapest and 10 dearest (≥8 matched products)"),
    }

    # Appendix tables
    app_b = full[["item_code", "item_name"] + pc].copy().sort_values("item_name")
    app_b.columns = ["Barcode", "Product"] + [LABEL[k].replace(" (online)", "") for k in STORES]
    cheapest_cells = app_b.columns[2:]
    bl_p = bl.pivot(index="line", columns="store", values="same_sku").round(2)
    bl_p = bl_p[[k for k in STORES if k in bl_p.columns]]; bl_p.columns = [LABEL[k].replace(" (online)", "") for k in bl_p.columns]
    basket_lines = json.loads((bdir.parent.parent / "basket.json").read_text())["lines"]
    desc = {l["id"]: l["desc"] for l in basket_lines}
    bl_p.insert(0, "Item", [desc.get(i, i) for i in bl_p.index]); bl_p = bl_p.reset_index(drop=True)
    tot = pd.DataFrame({"Store": [LABEL[k] for k in bt.index], "Same products, promos": bt.same_sku.values, "Cheapest, promos": bt.cheapest.values,
                        "Same products, shelf": bts.loc[bt.index].same_sku.values, "Cheapest, shelf": bts.loc[bt.index].cheapest.values,
                        "Lines imputed": bt.imputed.values})

    def fmt_row_html(df):
        h = ['<table class="app"><thead><tr>' + "".join(f"<th>{html.escape(str(x))}</th>" for x in df.columns) + "</tr></thead><tbody>"]
        for _, r in df.iterrows():
            vals = r[cheapest_cells].astype(float); mn = vals.min()
            cells = [f"<td class=code>{r['Barcode']}</td>", f"<td class=he dir=rtl>{html.escape(str(r['Product']))}</td>"]
            cells += [f"<td class='{'min' if v == mn else ''}'>{v:.2f}</td>" for v in vals]
            h.append("<tr>" + "".join(cells) + "</tr>")
        return "".join(h) + "</tbody></table>"

    winners = b[b.ratio < 1].sort_values("ratio").head(12)[["item_name", "price__baladi"]].assign(best=b[b.ratio < 1].sort_values("ratio").head(12)[talp].min(axis=1))
    winners.columns = ["Product", "Baladi ₪", "Cheapest Talpiot ₪"]
    rl, bal = bt.loc["rami-levy"], bt.loc["baladi"]

    H = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    @page {{ size: A4; margin: 16mm 15mm 16mm 15mm; @bottom-center {{ content: "Jerusalem supermarket prices · snapshot {date} · page " counter(page); font-size: 7.5pt; color: #666; }} }}
    body {{ font-family: 'DejaVu Sans'; font-size: 9.4pt; color: #191919; line-height: 1.42; }}
    h1 {{ font-size: 21pt; margin: 0 0 2mm; }} h2 {{ font-size: 13.5pt; margin: 7mm 0 2mm; border-bottom: 1px solid #ddd; padding-bottom: 1mm; }}
    h3 {{ font-size: 10.5pt; margin: 4mm 0 1mm; }}
    .kicker {{ color: #666; font-size: 9pt; text-transform: uppercase; letter-spacing: .06em; }}
    .tiles {{ display: flex; gap: 3mm; margin: 4mm 0; }} .tile {{ flex: 1; border: 1px solid #e6e6e6; border-radius: 4px; padding: 3mm; }}
    .tile b {{ display: block; font-size: 17pt; }} .tile span {{ color: #666; font-size: 8pt; }}
    .chart {{ margin: 2mm 0 4mm; page-break-inside: avoid; }} .chart svg {{ width: 100%; height: auto; }}
    .note {{ color: #666; font-size: 8pt; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 8pt; }} th, td {{ padding: 1.2mm 1.6mm; border-bottom: 1px solid #eee; text-align: right; }}
    th {{ background: #f6f6f6; font-weight: bold; }} td:first-child, th:first-child {{ text-align: left; }}
    table.app {{ font-size: 6.6pt; }} table.app td, table.app th {{ padding: .6mm 1mm; }} td.he {{ text-align: right; font-size: 7pt; }} td.code {{ color: #666; }}
    td.min {{ font-weight: bold; background: #eaf3fc; }}
    .pb {{ page-break-before: always; }} ul {{ padding-left: 5mm; }} li {{ margin-bottom: 1.2mm; }}
    </style></head><body>

    <div class="kicker">Point-in-time research · snapshot {date}</div>
    <h1>Where is a Jerusalem grocery basket cheapest?</h1>
    <p>Prices for every product at five supermarkets in the Talpiot cluster in Jerusalem (Shufersal Deal, Rami Levy,
    Carrefour Hyper, Osher Ad, Yochananof, all within about 500 m) and the Baladi online supermarket. {st['n_prices']:,} prices,
    one branch per chain, taken on {date}.</p>

    <h2>The newsletter version</h2>
    <div class="tiles">
      <div class="tile"><b>₪{rl.same_sku:.0f}</b><span>our weekly basket at Rami Levy, the cheapest store</span></div>
      <div class="tile"><b>₪{bal.same_sku:.0f}</b><span>the same basket at Baladi, the dearest (+{(bal.same_sku/rl.same_sku-1)*100:.0f}%)</span></div>
      <div class="tile"><b>{st['b_cheaper']:.0f}%</b><span>of matched products where Baladi beats every Talpiot store</span></div>
      <div class="tile"><b>{st['kosher_pct']:.0f}%</b><span>of Baladi's catalogue carries a kosher marking</span></div>
    </div>
    <ul>
      <li><b>We expected Baladi to be cheaper. It isn't, at least not on branded groceries.</b> Its median price is {(st['b_med']-1)*100:.0f}% above the cheapest Talpiot store, and on the
      products all six stores sell, its price index ({s.price_index_vs_median['baladi']:.0f}) is close to Shufersal Deal's ({s.price_index_vs_median['shufersal']:.0f}).</li>
      <li><b>Rami Levy and Yochananof are the cheapest stores in Talpiot.</b> Yochananof is cheapest at shelf prices and Rami Levy once promotions are counted. Our 23-line weekly basket costs ₪{rl.same_sku:.0f}
      at Rami Levy and ₪{bt.loc['shufersal'].same_sku:.0f} at Shufersal Deal.</li>
      <li><b>Promotions matter more than which chain you pick.</b> Open promotions cut Rami Levy's 692-product common basket from
      ₪{s.common_basket_total_shelf['rami-levy']:,.0f} to ₪{s.common_basket_total_effective['rami-levy']:,.0f} ({(1-s.common_basket_total_effective['rami-levy']/s.common_basket_total_shelf['rami-levy'])*100:.0f}%).</li>
      <li><b>Prices in Talpiot sit close together.</b> For {st['t5_n']:,} products sold by at least four Talpiot stores, the median gap between the cheapest and
      dearest store is {st['t5_med']:.0f}%. Only {st['t5_zero']:.0f}% are priced identically everywhere, mostly price-controlled staples and products whose price the supplier sets.</li>
      <li><b>Baladi still wins in pockets.</b> Imported sugar-free biscuits, coffee capsules and some confectionery are 30-45% cheaper there.</li>
    </ul>
    <p class="note">Same products: our usual product for each line, or the store's cheapest equivalent if it doesn't stock it.
    Cheapest equivalents: the lowest price per kg, litre or pack among matching products. Lines a store doesn't sell are filled with the other stores' median.
    Baladi's ₪20 delivery fee is not included.</p>
    <div class="chart">{charts['basket']}</div>


    <h2 class="pb">Findings</h2>
    <h3>1. Price level</h3>
    <div class="chart">{charts['index']}</div>
    <div class="chart">{charts['cheapest']}</div>
    <h3>2. Promotions</h3>
    <div class="chart">{charts['promo']}</div>
    <p>Open promotions (any customer, no club card or coupon, valid on {date}) appear on {s.share_on_promo_pct['shufersal']:.0f}% of Shufersal Deal's SKUs,
    {s.share_on_promo_pct['rami-levy']:.0f}% of Rami Levy's and {s.share_on_promo_pct['baladi']:.1f}% of Baladi's. Many promotions are multi-buys ("2 for ₪22") or carry
    conditions such as a ₪75 minimum purchase. Here they are counted at the per-unit promotion price.</p>
    <h3>3. Baladi against Talpiot</h3>
    <p>{st['n_b']:,} Baladi products matched a Talpiot product by barcode. Baladi is cheaper than every Talpiot store
    on {st['b_cheaper']:.1f}%, ties on {st['b_equal']:.1f}% and is dearer on {st['b_dearer']:.1f}%.</p>
    <div class="chart">{charts['ratio']}</div>
    <div class="chart">{charts['families']}</div>
    <h3>Biggest Baladi savings</h3>
    {table(winners.round(2))}
    <h3 class="pb">4. Price dispersion and identical pricing</h3>
    <div class="chart">{charts['spread']}</div>
    <p>Only {st['t5_zero']:.0f}% of products sold by at least four Talpiot stores cost exactly the same at each. The median spread is {st['t5_med']:.1f}%.
    Identical prices across competing chains can mean price regulation (3% and 1% milk and eggs are controlled), prices set by the supplier,
    or tacit coordination. This data can't tell them apart, but it shows where to look. Flagging price-controlled products is planned.</p>

    <h3>5. Kosher at Baladi</h3>
    <p>{st['kosher_n']:,} of {len(raw_bal):,} Baladi products ({st['kosher_pct']:.0f}%) carry a kosher marking: the product tag "Kosher" and/or a named
    certifying body (from the GS1 product database, e.g. Badatz Beit Yosef, the Chief Rabbinate). An unmarked product is not
    necessarily non-kosher. The data is missing for much fresh produce, deli and own-label stock, so check those individually.</p>

    <h2>Tips</h2>
    <ul>
      <li>For a mixed weekly shop in Talpiot, <b>Rami Levy or Yochananof</b>. The difference between them is a few shekels a week.</li>
      <li><b>Price-controlled staples</b> (1% and 3% milk in cartons, eggs) cost the same everywhere, so buy them wherever you happen to be.</li>
      <li><b>Drinks and snacks vary most.</b> Coke 500 ml is ₪6.90 at Shufersal Deal and ₪5.80 at Rami Levy and Osher Ad.</li>
      <li><b>Read the promotion conditions.</b> Many big discounts need a ₪75 basket or cap the quantity ("up to 3"). Huggies Freedom Dry was ₪21.90 instead of ₪41.50 on those terms.</li>
      <li><b>Baladi:</b> worth it for specific items (Gullón sugar-free biscuits, L'Or and Jacobs capsules, some sweets and protein bars), not for a full basket.
      A kosher-filtered shortlist of 213 products where Baladi is cheapest is kept with the project.</li>
      <li>Same barcode, same product: compare unit prices (per kg or litre), not pack prices. Chains' unit labels are unreliable, so check the pack size.</li>
    </ul>

    <h2>Method and caveats</h2>
    <ul class="note">
      <li>The five chains are sourced from Price Transparency Law feeds (PriceFull + PromoFull) for one branch each: Shufersal 045, Rami Levy 001, Carrefour 128, Osher Ad 026, Yochananof 020.
      Baladi comes from its storefront API (Self-Point retailer 1291, branch 1733); 2,051 Baladi products have no barcode because the crawl stopped when the site rate-limited it.</li>
      <li>Matching is by barcode (GTIN-8/12/13; in-store codes excluded). The promo per-unit price is DiscountedPrice ÷ MinQty, used only if below the shelf price.</li>
      <li>One branch, one day. Prices change daily and differ between branches of the same chain.</li>
      <li>Data, code and documentation: github.com/danielrosehill/Jerusalem-Supermarket-Prices-Snapshot-1226 · huggingface.co/datasets/danielrosehill/Jerusalem-Supermarket-Prices-1226 ·
      basket: github.com/danielrosehill/Israel-Household-Grocery-Basket-Benchmark</li>
    </ul>

    <h2 class="pb">Appendix A · Weekly household basket</h2>
    {table(tot.round(2))}
    <h3>Line prices, same products with promotions, ₪ per week</h3>
    {table(bl_p)}
    <p class="note">The product chosen per store and how it was matched are in basket_lines.csv in the benchmark repo.</p>

    <h2 class="pb">Appendix B · Products sold at all six stores ({st['n_full']})</h2>
    <p class="note">Shelf prices in ₪ including VAT, on {date}. Bold marks the cheapest store for each product. The full price list ({st['n_prices']:,} rows, every product at
    every store, with promotions and unit prices) is in the Hugging Face dataset.</p>
    {fmt_row_html(app_b)}
    </body></html>"""
    out = Path(a.out or Path(__file__).parent / f"Jerusalem-Supermarket-Prices-{date}.pdf")
    import weasyprint
    weasyprint.HTML(string=H).write_pdf(out)
    (out.with_suffix(".html")).write_text(H)
    print(out, f"{out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
