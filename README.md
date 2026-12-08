# Ontario restaurant groups (5 to 10 locations)

A lead list of restaurant groups in Ontario with 5 to 10 locations, built from open map data instead of a company database or Google Maps scraping. Fork it to refresh the list, change the band, or point it at another province or category.

**Output:** `output/Ontario Restaurant Groups 5-10 Locations.xlsx`

| Tab | What it holds |
|---|---|
| Read me | Method, caveats, how to read each column |
| A - 5-10 in Ontario | Groups with 5 to 10 locations inside Ontario, plus near misses (4, 11, 12) |
| B - 5-10 in Canada | Groups with 5 to 10 locations across Canada and at least one in Ontario, plus near misses |
| Locations | Every location behind those groups, with address and phone |
| Verify - name only | Groups matched on name or phone only (no website). Lower confidence |

## How it works

1. `scripts/01_pull.py` reads Overture Maps' public Parquet files on S3 with DuckDB and keeps every food and drink place in Canada (~156k rows, ~30 seconds, ~19 MB). Nothing is scraped.
2. `scripts/02_group.py` decides which locations belong to the same operator:
   - shared website domain or phone number links locations (union-find)
   - delivery apps, social media, booking sites, site builders, venues and hotels are excluded so they cannot merge unrelated restaurants (`PLATFORM_DOMAINS`)
   - no-website locations join a group when their name matches exactly
   - duplicate records within ~120 m are merged
   - counts per group in Ontario and in Canada, then the 4 to 12 band is kept and labelled
3. `scripts/03_export.py` writes the Excel workbook.

## Run it

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv duckdb pandas pyarrow openpyxl
.\.venv\Scripts\python.exe scripts\01_pull.py
.\.venv\Scripts\python.exe scripts\02_group.py
.\.venv\Scripts\python.exe scripts\03_export.py
```

To refresh with a newer Overture release, change `RELEASE` in `01_pull.py`. To change the band, edit `MIN_LOC`, `MAX_LOC`, `NEAR_MIN`, `NEAR_MAX` in `02_group.py`. To target another province or category, edit the filters in `01_pull.py`.

## Known limits

- Counts are approximate. Spot checks: Pickle Barrel 10 in data vs about 6 today, Il Fornello 10 vs about 7, Mad Radish 8 vs about 11. Open data keeps some closed stores and misses some new ones.
- Brands are found, parents are not always (Pickle Barrel belongs to Recipe Unlimited).
- "Ordering / POS platforms seen" only reflects links listed in the data.

## Next step (not built)

Enrich the shortlist (owner, head office, decision maker, current location count) with an agent web API such as Exa Websets, Parallel FindAll or context.dev.

## Data and license

The code is MIT licensed (see `LICENSE`).

The place data in `output/` is derived from [Overture Maps Foundation](https://overturemaps.org) data. Each record keeps the license of its source: most are under the [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/), records from Foursquare Open Source Places are under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0), and records from AllThePlaces are under CC0 1.0. See the [Overture Places guide](https://docs.overturemaps.org/guides/places) for details. All data used is public.
