"""Gradio explorer for danielrosehill/Jerusalem-Supermarket-Prices-1226 (snapshot 2026-12-13)."""
import gradio as gr
import pandas as pd
import plotly.graph_objects as go
from huggingface_hub import hf_hub_download

REPO = "danielrosehill/Jerusalem-Supermarket-Prices-1226"
load = lambda n: pd.read_parquet(hf_hub_download(REPO, f"data/{n}.parquet", repo_type="dataset"))
comp, prices, summ, basket = load("product_comparison"), load("prices"), load("chain_summary"), load("household_basket")

STORES = ["baladi", "carrefour", "osher-ad", "rami-levy", "shufersal", "yochananof"]
LABEL = {"baladi": "Baladi (online)", "carrefour": "Carrefour Hyper", "osher-ad": "Osher Ad", "rami-levy": "Rami Levy",
         "shufersal": "Shufersal Deal", "yochananof": "Yochananof"}
COLOR = dict(zip(STORES, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]))
TALP = [f"price__{s}" for s in STORES if s != "baladi"]
bal = prices[prices.chain == "baladi"].drop_duplicates("item_code").set_index("item_code")


def bar(series, title, fmt, ref=None):
    s = series.sort_values()
    fig = go.Figure(go.Bar(x=s.values, y=[LABEL[k] for k in s.index], orientation="h",
                           marker_color=[COLOR[k] for k in s.index], text=[fmt(v) for v in s.values], textposition="outside",
                           hovertemplate="%{y}: %{text}<extra></extra>"))
    if ref is not None:
        fig.add_vline(x=ref, line_dash="dot", line_color="#666")
    fig.update_layout(title=title, height=330, margin=dict(l=10, r=40, t=50, b=20), plot_bgcolor="white",
                      xaxis=dict(gridcolor="#e6e6e6", range=[min(0, ref or 0) if ref is None else s.min() * 0.9, s.max() * 1.15]))
    return fig


def basket_fig(basis):
    b = basket[basket.price_basis == basis].groupby("store")[["same_sku", "cheapest"]].sum().sort_values("same_sku")
    fig = go.Figure()
    for col, name, c in (("same_sku", "Same products", "#257de0"), ("cheapest", "Cheapest equivalents", "#6a4ce2")):
        fig.add_bar(y=[LABEL[k] for k in b.index], x=b[col], name=name, orientation="h", marker_color=c,
                    text=[f"₪{v:.0f}" for v in b[col]], textposition="outside")
    fig.update_layout(barmode="group", title="Weekly household basket, ₪", height=420, plot_bgcolor="white",
                      margin=dict(l=10, r=40, t=50, b=20), legend=dict(orientation="h", y=1.08), xaxis=dict(gridcolor="#e6e6e6"))
    return fig


def search(q, min_stores):
    q = (q or "").strip()
    if not q:
        return pd.DataFrame()
    m = comp[(comp.item_code == q) | comp.item_name.str.contains(q, case=False, regex=False, na=False)]
    if q.isascii() and not q.isdigit():  # English: search Baladi's English names too
        codes = bal[bal.name_en.fillna("").str.contains(q, case=False, regex=False)].index
        m = pd.concat([m, comp[comp.item_code.isin(codes)]]).drop_duplicates("item_code")
    m = m[m.n_chains >= min_stores].sort_values("n_chains", ascending=False).head(200)
    out = m[["item_code", "item_name", "n_chains"] + [f"price__{s}" for s in STORES] + ["cheapest_chains", "range_pct"]].copy()
    out.columns = ["Barcode", "Product", "Stores"] + [LABEL[s] for s in STORES] + ["Cheapest at", "Spread %"]
    return out.round(2)


def baladi_view(kosher_only, cheaper_only, q):
    b = comp[comp.price__baladi.notna() & comp[TALP].notna().any(axis=1)].copy()
    b["best_talpiot"] = b[TALP].min(axis=1)
    b["best_at"] = b[TALP].idxmin(axis=1).str.replace("price__", "").map(LABEL)
    b["diff_pct"] = ((b.price__baladi / b.best_talpiot - 1) * 100).round(1)
    b = b.join(bal[["name_en", "is_kosher_indicated", "kosher_supervisions"]], on="item_code")
    if kosher_only:
        b = b[b.is_kosher_indicated.fillna(False).astype(bool)]
    if cheaper_only:
        b = b[b.diff_pct < 0]
    if q:
        b = b[b.item_name.str.contains(q, regex=False, na=False) | b.name_en.fillna("").str.contains(q, case=False, regex=False)]
    b = b.sort_values("diff_pct").head(500)
    out = b[["item_code", "item_name", "name_en", "price__baladi", "best_talpiot", "best_at", "diff_pct", "kosher_supervisions"]]
    out.columns = ["Barcode", "Product", "English name", "Baladi ₪", "Cheapest Talpiot ₪", "At", "Baladi vs cheapest %", "Kashrut"]
    return out


S = summ.set_index("chain")
with gr.Blocks(title="Jerusalem supermarket prices") as demo:
    gr.Markdown("# Jerusalem supermarket prices · snapshot 2026-12-13\nFive Talpiot supermarkets (Price Transparency Law feeds) and Baladi online (storefront). "
                "One branch per chain, one day. [Dataset](https://huggingface.co/datasets/danielrosehill/Jerusalem-Supermarket-Prices-1226) · "
                "[PDF report](https://huggingface.co/datasets/danielrosehill/Jerusalem-Supermarket-Prices-1226/resolve/main/report/Jerusalem-Supermarket-Prices-2026-12-13.pdf) · "
                "[Code](https://github.com/danielrosehill/Jerusalem-Supermarket-Prices-Snapshot-1226)")
    with gr.Tab("Overview"):
        with gr.Row():
            gr.Plot(bar(S.price_index_vs_median, f"Price index, {int(S.common_basket_items.iloc[0])} products all stores sell (median = 100)", lambda v: f"{v:.1f}", ref=100))
            gr.Plot(bar(S.share_cheapest_pct, "Share of those products where the store is cheapest", lambda v: f"{v:.0f}%"))
        basis = gr.Radio(["with_open_promotions", "shelf"], value="with_open_promotions", label="Basket prices")
        bp = gr.Plot(basket_fig("with_open_promotions"))
        basis.change(basket_fig, basis, bp)
        st = summ[["chain", "skus_in_feed", "comparable_skus", "common_basket_total_shelf", "common_basket_total_effective", "price_index_vs_median", "share_cheapest_pct", "share_on_promo_pct"]].copy()
        st["chain"] = st.chain.map(LABEL)
        gr.Dataframe(st, label="Chain summary")
    with gr.Tab("Find a product"):
        with gr.Row():
            q = gr.Textbox(label="Product name or barcode. Hebrew searches every store; English matches Baladi's English names only (e.g. \"Humus\", not \"hummus\")", placeholder="קוטג' / Humus / 7290004127329")
            ms = gr.Slider(1, 6, value=2, step=1, label="Sold by at least N stores")
        res = gr.Dataframe(wrap=True)
        q.submit(search, [q, ms], res); ms.change(search, [q, ms], res)
    with gr.Tab("Baladi vs Talpiot"):
        with gr.Row():
            ko = gr.Checkbox(True, label="Kosher-marked only"); ch = gr.Checkbox(True, label="Cheaper at Baladi only")
            bq = gr.Textbox(label="Filter by name")
        bres = gr.Dataframe(baladi_view(True, True, ""), wrap=True)
        for w in (ko, ch):
            w.change(baladi_view, [ko, ch, bq], bres)
        bq.submit(baladi_view, [ko, ch, bq], bres)
        gr.Markdown("A missing kosher marking doesn't mean a product isn't kosher. The marking comes from GS1 product data, which is incomplete.")
    with gr.Tab("Household basket"):
        bb = basket[basket.price_basis == "with_open_promotions"].pivot(index="line", columns="store", values="same_sku").round(2)
        bb.columns = [LABEL[c] for c in bb.columns]
        gr.Dataframe(bb.reset_index(), label="Weekly basket lines, same products, with open promotions (₪)")

demo.launch()
