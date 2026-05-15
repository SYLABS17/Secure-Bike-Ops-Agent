# Fabric: bronze ingest from Azure SQL OLTP
#
# This notebook is intended to run inside a Microsoft Fabric workspace bound to
# the bike ops private capacity. It reads from the OLTP Azure SQL databases
# over the Fabric managed private endpoint and writes raw Delta tables into
# the per-domain Lakehouse in OneLake.
#
# Run modes:
#   - Default lakehouse for the notebook should be the lakehouse for the chosen
#     domain (lh_bikeops_<domain>).
#   - Schedule one execution per domain via a Fabric pipeline.
#
# Parameters (set as Fabric notebook parameters):
#   domain                : parts | production | logistics | sales
#   sql_server_fqdn       : <sql-server>.database.windows.net
#   sql_database          : bikeops_<domain>
#   sql_auth_mode         : aad_msi (default) | aad_password
#   sql_user / sql_password : only used when aad_password
#
# Authentication: when running on Fabric, the Spark JDBC driver authenticates
# with the workspace identity over Microsoft Entra. The workspace identity must
# be added as an Entra-only SQL user with db_datareader on each OLTP database.

# PARAMETERS CELL (replace with notebook parameters in Fabric UI)
domain = "parts"
sql_server_fqdn = "REPLACE_SQL_SERVER.database.windows.net"
sql_database = f"bikeops_{domain}"
sql_auth_mode = "aad_msi"
sql_user = ""
sql_password = ""

DOMAIN_TABLES = {
    "parts": ["suppliers", "part_catalog", "inventory_positions", "purchase_orders", "quality_incidents"],
    "production": ["plants", "work_centers", "production_orders", "bike_builds", "line_downtime_events"],
    "logistics": ["dealers", "distribution_centers", "shipments", "carrier_events", "delivery_exceptions"],
    "sales": ["dealers", "bike_models", "dealer_orders", "monthly_sales", "promotions"],
}

if domain not in DOMAIN_TABLES:
    raise ValueError(f"Unknown domain {domain}. Allowed: {list(DOMAIN_TABLES)}")

jdbc_url = f"jdbc:sqlserver://{sql_server_fqdn}:1433;database={sql_database};encrypt=true;trustServerCertificate=false;loginTimeout=30;"
common_options = {
    "url": jdbc_url,
    "driver": "com.microsoft.sqlserver.jdbc.SQLServerDriver",
}

if sql_auth_mode == "aad_msi":
    common_options["authentication"] = "ActiveDirectoryMSI"
elif sql_auth_mode == "aad_password":
    if not sql_user or not sql_password:
        raise ValueError("sql_user and sql_password required for aad_password mode.")
    common_options["authentication"] = "ActiveDirectoryPassword"
    common_options["user"] = sql_user
    common_options["password"] = sql_password
else:
    raise ValueError(f"Unsupported sql_auth_mode {sql_auth_mode}.")

from pyspark.sql import functions as F  # noqa: E402

for table in DOMAIN_TABLES[domain]:
    print(f"Ingesting {sql_database}.dbo.{table}")
    df = (
        spark.read.format("jdbc")
        .options(**common_options, dbtable=f"dbo.{table}")
        .load()
        .withColumn("_ingested_at_utc", F.current_timestamp())
        .withColumn("_source_database", F.lit(sql_database))
    )
    bronze_table = f"bronze_{table}"
    (
        df.write.mode("overwrite")
        .option("overwriteSchema", "true")
        .format("delta")
        .saveAsTable(bronze_table)
    )
    print(f"Wrote bronze table {bronze_table}: {df.count()} rows")

print("Bronze ingest complete for domain", domain)
