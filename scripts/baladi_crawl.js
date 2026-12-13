// Baladi (baladisupermarket.com) catalogue crawl. Run in the browser console of a
// www.baladisupermarket.com tab (a session the site set up itself; plain curl gets HTTP 403).
// Self-Point retailer 1291, branch 1733. Verified 2026-12-13: 9,134 active visible products.
//
// 1. List endpoint, 200 per page: prices, names, brand, unit/weight, tags (incl. "Kosher",
//    "Kosher for Passover"), supervisions (kashrut bodies, source GS1), origin.
//    It does NOT return the barcode; the GS1 image URL embeds it (/gs1-products/<n>/{{size}}/<ean>-<x>/<ean>/...)
//    for ~75% of products.
// 2. Detail endpoint /products/<id> returns localBarcode for the rest (3 workers, 150 ms gap).
// 3. Saves baladi__catalogue.json via a blob download; move it to data/raw/<date>/.
window.__bal = {state: 'listing', recs: [], done: 0, errors: 0};
(async () => {
  const S = window.__bal, B = '/v2/retailers/1291/branches/1733';
  const F = encodeURIComponent(JSON.stringify({must: {exists: ['family.id', 'branch.regularPrice'], term: {'branch.isActive': true, 'branch.isVisible': true}}}));
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const tagN = t => t.names?.[2]?.name || t.names?.[1]?.name;
  for (let from = 0; ; from += 200) {
    const r = await (await fetch(`${B}/products?appId=4&filters=${F}&from=${from}&size=200&languageId=1`)).json();
    for (const p of r.products || []) {
      const m = (p.image?.url || '').match(/\/(\d{8,14})\/[^\/]*$/);
      S.recs.push({id: p.id, product_id: p.productId, external_id: p.externalId, barcode: m ? m[1] : null, barcode_source: m ? 'image_url' : null,
        name_he: p.names?.[1]?.short || p.localName, name_en: p.names?.[2]?.short || null, brand_he: p.brand?.names?.[1] || null, brand_en: p.brand?.names?.[2] || null,
        family: p.family?.names?.[1]?.name || null, weight: p.weight, unit: p.unitOfMeasure?.names?.[2] || p.unitOfMeasure?.defaultName || null,
        number_of_items: p.numberOfItems, is_weighable: !!p.isWeighable, unit_resolution: p.unitResolution,
        regular_price: p.branch?.regularPrice, sale_price: p.branch?.salePrice ?? null, is_out_of_stock: !!p.branch?.isOutOfStock,
        tags: (p.productTagsData || []).map(tagN), supervisions: (p.supervisions || []).map(s => s.name), supervision_source: [...new Set((p.supervisions || []).map(s => s.source))],
        origin: (p.metaData?.originCountries || []).map(c => c.code)});
    }
    S.total = r.total;
    if (!r.products || r.products.length < 200) break;
    await sleep(300);
  }
  S.state = 'details';
  const todo = S.recs.filter(x => !x.barcode); S.todo = todo.length;
  let i = 0;
  const worker = async () => { while (i < todo.length) { const x = todo[i++];
    try { const d = await (await fetch(`${B}/products/${x.id}?appId=4`)).json(); x.barcode = d.localBarcode || d.barcode || null; x.barcode_source = x.barcode ? 'detail' : null; } catch (e) { S.errors++; }
    S.done++; await sleep(150); } };
  await Promise.all([worker(), worker(), worker()]);
  S.state = 'done';
})().catch(e => { window.__bal.state = 'error: ' + e.message; });

// When __bal.state === 'done':
// const blob = new Blob([JSON.stringify({crawled_at: new Date().toISOString(), retailer: 1291, branch: 1733, products: __bal.recs})], {type: 'application/json'});
// Object.assign(document.createElement('a'), {href: URL.createObjectURL(blob), download: 'baladi__catalogue.json'}).click();
