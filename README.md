# Jerusalem supermarket prices: point-in-time snapshot (December 2026)

Shelf and promotion prices for every product at five supermarkets in the **Talpiot** retail
cluster, Jerusalem, all within about 500 m of each other, taken from the feeds Israeli chains must
publish under the Promotion of Competition in the Food Sector Law (2014). Built for household
comparison and for researchers looking at price dispersion, identical pricing and competition in
Israel's food retail market.

- **Dataset (Parquet + CSV):** https://huggingface.co/datasets/danielrosehill/Jerusalem-Supermarket-Prices-1226
- **Snapshot date:** 2026-12-13 (feed files timestamped 00:40 to 19:11 Israel time, see `data/raw/2026-12-13/manifest.json`)

| Chain | Branch | Store ID | Feed platform |
|---|---|---|---|
| Shufersal (Deal banner) | Pierre Koenig 35 | 045 (sub-chain 002) | prices.shufersal.co.il |
| Rami Levy | HaOman 15 | 001 | url.publishedprices.co.il (`RamiLevi`) |
| Carrefour (Hyper) | HaOman 14 | 128 | prices.carrefour.co.il |
| Osher Ad | Pierre Koenig 26 (Hadar Mall) | 026 | url.publishedprices.co.il (`osherad`) |
| Yochananof | HaOman | 020 | url.publishedprices.co.il (`yohananof`) |

## First results (2026-12-13, 1,284 products stocked by all five)

| Chain | Common basket, shelf ₪ | With open promos ₪ | Price index (median = 100) | Cheapest on % of items |
|---|---|---|---|---|
| Yochananof | 19,564.77 | 17,876.67 | 96.8 | 65.1 |
| Osher Ad | 19,885.27 | 18,028.44 | 97.8 | 55.6 |
| Rami Levy | 19,964.13 | 17,438.06 | 98.0 | 61.4 |
| Carrefour | 21,288.98 | 20,272.16 | 104.7 | 10.9 |
| Shufersal Deal | 22,598.83 | 20,658.03 | 112.9 | 2.7 |

"Cheapest" counts ties, so the shares add up to more than 100%. Prices are one branch per chain on one
day. They are not chain-wide or national prices.

## Rebuild

```bash
uv run python -I scripts/fetch_feeds.py                     # -> data/raw/<today>/
uv run --with pandas --with pyarrow python -I scripts/build_dataset.py data/raw/<today>
```

Stores are configured in `config/stores.json`. Feed mechanics and gotchas are in `docs/feeds.md`, and the column definitions in `docs/schema.md`.

## Caveats

- Some staples (e.g. 3% milk) are under statutory price control, so their near-zero spread is regulation, not competition. They are not flagged yet.
- Promo per-unit price = `DiscountedPrice / MinQty`, open-to-all (club 0) and non-coupon promotions valid on the snapshot date, and only when it undercuts the shelf price. `RewardType` has no published code book.
- A few `range_pct` outliers (max 579%) are feed errors or mismatched pack data. Filter on `n_chains` and sanity-bound before aggregating.
- Baladi (online, Jerusalem) is planned as a sixth column. It is not a mandated feed; it will be added from its public storefront and labelled separately.

License: data CC BY 4.0 (source data is published by the chains under statutory obligation); code MIT.
