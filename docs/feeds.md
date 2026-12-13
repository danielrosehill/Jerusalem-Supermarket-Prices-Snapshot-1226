# Feed mechanics (verified 2026-12-13)

Mostly as documented in skill `home-finances:grocery-prices` (`references/chain-feeds.md`). What this
build found on top of that:

- **Store-ID matching on 5-segment filenames must use the store segment, not "any of the first two".**
  `PriceFull7290058140886-001-732-...`: `001` is the sub-chain. A first version matched store `001` on
  it and downloaded Rami Levy store 732. Fixed in `scripts/fetch_feeds.py` `pick()`.
- **Cerberus listing size:** Rami Levy's root listing had 3,047 files. Request `iDisplayLength=100000`
  to get them in one POST.
- **Promotions: all five chains now use the item-level layout.** Every chain, Cerberus ones included,
  carries `RewardType`, `MinQty`, `DiscountedPrice`, `DiscountRate`, `DiscountedPricePerMida` on
  `PromotionItems/Item` (Cerberus) or `Groups/.../PromotionItem`. This contradicts the skill's
  2026-08-27 note that Cerberus puts them on `<Promotion>`. `ClubID` was a bare `0` at Carrefour,
  Osher Ad and Rami Levy and `0 - כלל הלקוחות` at Shufersal and Yochananof.
- **`DiscountedPrice` is the total for `MinQty` units** ("2 ב 22" -> MinQty 2, DiscountedPrice 22.00).
  RewardType values seen: 0, 1, 2, 3, 6, 10.
- **Units:** `UnitQty` in {גרם, קילוגרם, מיליליטר, ליטר, יחידות, מטרים, לא ידוע}; `UnitOfMeasure` for
  weighted items is `100 גרם`, `קילוגרם`, `1קילוגרם` or `ק"ג`. Osher Ad leaves `UnitQty` as `לא ידוע`
  on 28% of items.
- **Osher Ad publishes** (Cerberus `osherad`, chain 7290103152017), even though it has no online shop.
- **Baladi:** `www.baladisupermarket.com/v2/retailers/1291/...` returns HTTP 403 to plain curl from
  laptop egress (2026-12-13). Its catalogue has to be pulled from a browser session.
