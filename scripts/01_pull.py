"""Step 1: pull every food & drink place in Canada from Overture Maps into a local Parquet file.

Reads Overture's public Parquet files directly from S3. The bbox filter lets DuckDB skip
row groups outside Canada's extent, so only a fraction of the global dataset is downloaded.
"""
import time
import duckdb

RELEASE = "2026-11-18.0"
SRC = f"s3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/*"
OUT = "data/ca_food_drink.parquet"

t0 = time.time()
con = duckdb.connect()
con.sql("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
con.execute(f"""
COPY (
  SELECT
    id,
    names.primary                         AS name,
    brand.names.primary                   AS brand_name,
    brand.wikidata                        AS brand_wikidata,
    basic_category,
    taxonomy.primary                      AS category,
    taxonomy.hierarchy[2]                 AS category_group,
    websites,
    socials,
    phones,
    addresses[1].freeform                 AS street,
    addresses[1].locality                 AS city,
    addresses[1].postcode                 AS postcode,
    replace(addresses[1].region, 'CA-', '') AS province,
    confidence,
    operating_status,
    ST_Y(geometry)                        AS lat,
    ST_X(geometry)                        AS lon
  FROM read_parquet('{SRC}')
  WHERE bbox.xmin BETWEEN -141.1 AND -52.5
    AND bbox.ymin BETWEEN 41.6 AND 70.0
    AND addresses[1].country = 'CA'
    AND taxonomy.hierarchy[1] = 'food_and_drink'
) TO '{OUT}' (FORMAT parquet)
""").fetchall()
n = con.execute(f"SELECT count(*) FROM '{OUT}'").fetchall()[0][0]
print(f"rows={n} seconds={time.time() - t0:.0f}")
