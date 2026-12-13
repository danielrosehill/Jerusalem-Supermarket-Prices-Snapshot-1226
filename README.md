# Jerusalem supermarket prices: point-in-time snapshot (December 2026)

Shelf and promotion prices for every product at five supermarkets in the **Talpiot** retail
cluster, Jerusalem, all within about 500 m of each other, plus the **Baladi** online supermarket (Jerusalem). The five chains come from the feeds Israeli chains must
publish under the Promotion of Competition in the Food Sector Law (2014). Built for household
comparison and for researchers looking at price dispersion, identical pricing and competition in
Israel's food retail market.

- **Explorer (HF Space):** https://huggingface.co/spaces/danielrosehill/Jerusalem-Supermarket-Prices (source in `space/`; deploy with `hf upload danielrosehill/Jerusalem-Supermarket-Prices space . --repo-type space`)
- **Dataset (Parquet + CSV):** https://huggingface.co/datasets/danielrosehill/Jerusalem-Supermarket-Prices-1226
- **Snapshot date:** 2026-12-13 (feed files timestamped 00:40 to 19:11 Israel time, see `data/raw/2026-12-13/manifest.json`)

| Chain | Branch | Store ID | Feed platform |
|---|---|---|---|
| Shufersal (Deal banner) | Pierre Koenig 35 | 045 (sub-chain 002) | prices.shufersal.co.il |
| Rami Levy | HaOman 15 | 001 | url.publishedprices.co.il (`RamiLevi`) |
| Carrefour (Hyper) | HaOman 14 | 128 | prices.carrefour.co.il |
| Osher Ad | Pierre Koenig 26 (Hadar Mall) | 026 | url.publishedprices.co.il (`osherad`) |
| Yochananof | HaOman | 020 | url.publishedprices.co.il (`yohananof`) |
| Baladi (online) | baladisupermarket.com | Self-Point retailer 1291, branch 1733 | Storefront catalogue, `scripts/baladi_crawl.js` (rows have `source = storefront`) |

## First results (2026-12-13, five feed chains only, 1,284 products stocked by all five)

| Chain | Common basket, shelf ₪ | With open promos ₪ | Price index (median = 100) | Cheapest on % of items |
|---|---|---|---|---|
| Yochananof | 19,564.77 | 17,876.67 | 96.8 | 65.1 |
| Osher Ad | 19,885.27 | 18,028.44 | 97.8 | 55.6 |
| Rami Levy | 19,964.13 | 17,438.06 | 98.0 | 61.4 |
| Carrefour | 21,288.98 | 20,272.16 | 104.7 | 10.9 |
| Shufersal Deal | 22,598.83 | 20,658.03 | 112.9 | 2.7 |

"Cheapest" counts ties, so the shares add up to more than 100%. Prices are one branch per chain on one
day. They are not chain-wide or national prices.

## Baladi vs Talpiot (2026-12-13)

Baladi is not a mandated feed: its rows come from its public storefront API, with `source = storefront`.
Of 3,933 Baladi products matched by barcode to at least one Talpiot store, Baladi is cheapest on 15.5%,
ties on 10.1% and is dearer on 74.4%. Its median price is 1.144x the cheapest Talpiot store, and its
price index on the 692 products all six stores stock is 114.2, close to Shufersal Deal. Baladi rows also carry
`kosher_tag`, `kosher_supervisions` (certifying bodies, from GS1) and `is_kosher_indicated`: 43% of its
catalogue is marked. Unmarked does not mean non-kosher. 2,051 Baladi products have no barcode
because the detail endpoint rate-limited (HTTP 429) and the crawl stopped. Baladi sale prices
(`branch.salePrice`) appear on only 227 products, so its promotions may be under-captured.

## Report

[`report/Jerusalem-Supermarket-Prices-2026-12-13.pdf`](report/Jerusalem-Supermarket-Prices-2026-12-13.pdf) (21 pages): newsletter-style summary, charts, findings, tips, method,
and appendices with the household basket and the 692 products every store sells. Rebuild with `report/build_report.py`
(see its docstring; it needs the basket results from the benchmark repo).

## Rebuild

The scripts here are the first version. The maintained, generic versions are in the
[israel-supermarket-benchmark](https://github.com/danielrosehill/Israel-Supermarket-Benchmark) plugin (any city, any branches,
any Self-Point online store). Use it for new snapshots.


```bash
uv run python -I scripts/fetch_feeds.py                     # -> data/raw/<today>/
uv run --with pandas --with pyarrow python -I scripts/build_dataset.py data/raw/<today> [--baladi data/raw/<today>/baladi__catalogue.json]
```

Stores are configured in `config/stores.json`. Feed mechanics and gotchas are in `docs/feeds.md`, and the column definitions in `docs/schema.md`.

## Caveats

- Some staples (e.g. 3% milk) are under statutory price control, so their near-zero spread is regulation, not competition. They are not flagged yet.
- Promo per-unit price = `DiscountedPrice / MinQty`, open-to-all (club 0) and non-coupon promotions valid on the snapshot date, and only when it undercuts the shelf price. `RewardType` has no published code book.
- A few `range_pct` outliers (max 579%) are feed errors or mismatched pack data. Filter on `n_chains` and sanity-bound before aggregating.

License: data CC BY 4.0 (source data is published by the chains under statutory obligation); code MIT.
