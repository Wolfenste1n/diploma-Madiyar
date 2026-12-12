Put the client's price list and FAQ here on the server (this folder is mounted into the containers as /app/kb).

- price list: `.csv` (`;` or `,`) or `.xlsx`, first sheet; required columns: name/наименование, category/категория, price/цена; optional: unit, in_stock/наличие, sku/артикул, brand, description
- FAQ: `.md`, every question starts with `## `
- optional `smoke.yaml`: control questions checked after each update

Then run: `docker compose run --rm api leadagent ingest /app/kb`
Real files from this folder are not committed to git.
