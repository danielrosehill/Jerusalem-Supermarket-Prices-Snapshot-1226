# Tables (data/processed/<date>/, Parquet and CSV)

**prices**: one row per (chain, store, item_code). `price` is the shelf price in ILS including VAT (18%).
`std_unit` is one of kg/l/unit/m. `price_per_std_unit` is computed from `Quantity`+`UnitQty`; weighted
items are converted from their `UnitOfMeasure`. `feed_unit_of_measure_price` is kept as the chain stated it.
`is_comparable_barcode` is true for GTIN-8/12/13 codes, excluding in-store 2x codes. `promo_unit_price`,
`promo_min_qty` and `promo_id` hold the best qualifying promotion (see README). `effective_price` is
`promo_unit_price` if present, else `price`.

**promotions**: one row per (promotion, item). Raw promo terms, `is_open_to_all` (club 0), `is_coupon`, validity window.

**product_comparison**: one row per comparable, non-weighted barcode. `price__<chain>` and
`effective__<chain>` columns, `n_chains`, `min`/`max`/`median`, `cv` (std/mean),
`range_pct` ((max-min)/min*100), `cheapest_chains` (pipe-joined, ties included), and
`max_chains_same_price` (largest number of chains charging exactly the same price; an
identical-pricing indicator). The same metrics prefixed `effective_` use promo prices.

**chain_summary**: per chain, over products stocked by all chains. Basket totals, price index
(mean of price/median, x100), share cheapest, and share of the chain's SKUs carrying a qualifying promo.
