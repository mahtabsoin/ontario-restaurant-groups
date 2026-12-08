"""Coverage check: where Overture's Ontario food & drink records come from, and how complete they are."""
import duckdb

RELEASE = "2026-11-18.0"
SRC = f"s3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/*"
con = duckdb.connect()
con.sql("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
con.execute(f"""
CREATE TABLE on_food AS
SELECT id, confidence, operating_status, websites, phones, sources, taxonomy.hierarchy[2] AS grp
FROM read_parquet('{SRC}')
WHERE bbox.xmin BETWEEN -95.2 AND -74.3 AND bbox.ymin BETWEEN 41.6 AND 57.0
  AND addresses[1].country = 'CA' AND replace(addresses[1].region,'CA-','') = 'ON'
  AND taxonomy.hierarchy[1] = 'food_and_drink'
""").fetchall()

def show(title, q):
    print("\n==", title)
    print(con.execute(q).df().to_string(index=False))

show("totals", """
SELECT count(*) AS places,
  round(100.0*count(*) FILTER (WHERE len(websites)>0)/count(*),1) AS pct_website,
  round(100.0*count(*) FILTER (WHERE len(phones)>0)/count(*),1) AS pct_phone,
  round(100.0*count(*) FILTER (WHERE confidence>=0.5)/count(*),1) AS pct_conf_50,
  round(100.0*count(*) FILTER (WHERE confidence>=0.9)/count(*),1) AS pct_conf_90
FROM on_food""")
show("source datasets (any property)", """
SELECT s.dataset, count(DISTINCT id) AS places
FROM on_food, unnest(sources) AS u(s) GROUP BY 1 ORDER BY 2 DESC""")
show("licenses", """
SELECT s.license, count(DISTINCT id) AS places
FROM on_food, unnest(sources) AS u(s) GROUP BY 1 ORDER BY 2 DESC""")
show("number of sources per place", """
SELECT n_sources, count(*) AS places FROM (
  SELECT id, count(DISTINCT s.dataset) AS n_sources FROM on_food, unnest(sources) AS u(s) GROUP BY id)
GROUP BY 1 ORDER BY 1""")
show("by group (restaurant, bar, cafe...)", """
SELECT grp, count(*) AS places FROM on_food GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
show("operating status", "SELECT operating_status, count(*) FROM on_food GROUP BY 1")
