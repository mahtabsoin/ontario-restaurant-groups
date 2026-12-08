"""Inspect the Overture places schema and sample values for the current release."""
import duckdb

RELEASE = "2026-11-18.0"
SRC = f"s3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/*"

con = duckdb.connect()
con.sql("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
for col in ["addresses", "taxonomy", "brand", "names"]:
    t = con.execute(f"SELECT typeof({col}) FROM read_parquet('{SRC}') LIMIT 1").fetchall()[0][0]
    print(col, "=>", t, "\n")

# Small sample: downtown Toronto
q = f"""
SELECT names.primary AS name, basic_category, taxonomy.primary AS tax_primary,
       taxonomy.hierarchy AS hier, addresses[1].region AS region, addresses[1].country AS country,
       websites[1] AS site, phones[1] AS phone, confidence, operating_status
FROM read_parquet('{SRC}')
WHERE bbox.xmin BETWEEN -79.40 AND -79.37 AND bbox.ymin BETWEEN 43.64 AND 43.66
LIMIT 25
"""
import pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20); pd.set_option("display.max_colwidth", 40)
print(con.execute(q).df())


