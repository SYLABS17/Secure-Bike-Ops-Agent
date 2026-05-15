# Fabric: silver curation
#
# Reads bronze Delta tables in the lakehouse for the given domain, applies
# light schema hygiene and standard business keys, and writes silver Delta
# tables. Silver tables are what specialist agents query through the Fabric
# SQL endpoint MCP server.
#
# Parameters:
#   domain : parts | production | logistics | sales

domain = "parts"

DOMAIN_TABLES = {
    "parts": ["suppliers", "part_catalog", "inventory_positions", "purchase_orders", "quality_incidents"],
    "production": ["plants", "work_centers", "production_orders", "bike_builds", "line_downtime_events"],
    "logistics": ["dealers", "distribution_centers", "shipments", "carrier_events", "delivery_exceptions"],
    "sales": ["dealers", "bike_models", "dealer_orders", "monthly_sales", "promotions"],
}

if domain not in DOMAIN_TABLES:
    raise ValueError(f"Unknown domain {domain}. Allowed: {list(DOMAIN_TABLES)}")

from pyspark.sql import functions as F  # noqa: E402

for table in DOMAIN_TABLES[domain]:
    bronze_name = f"bronze_{table}"
    silver_name = f"silver_{table}"
    print(f"Curating {bronze_name} -> {silver_name}")

    bronze_df = spark.table(bronze_name)
    silver_df = bronze_df.dropDuplicates()

    for column_name in silver_df.columns:
        if silver_df.schema[column_name].dataType.simpleString() == "string":
            silver_df = silver_df.withColumn(column_name, F.trim(F.col(column_name)))

    silver_df = silver_df.withColumn("_curated_at_utc", F.current_timestamp())
    (
        silver_df.write.mode("overwrite")
        .option("overwriteSchema", "true")
        .format("delta")
        .saveAsTable(silver_name)
    )
    print(f"Wrote silver table {silver_name}: {silver_df.count()} rows")

print("Silver curation complete for domain", domain)
