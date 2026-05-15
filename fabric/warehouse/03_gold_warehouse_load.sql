-- Fabric: gold warehouse load
--
-- Run this script against the bikeops_gold Warehouse in the bike-ops-analytics
-- workspace. It joins curated silver tables across domain Lakehouses (via
-- Fabric cross-database three-part references) and produces the conformed
-- dimensions and fact tables consumed by the Foundry agents through the
-- Fabric Warehouse MCP server.
--
-- Notes:
--   * Replace <workspace> with the bike ops Fabric workspace name.
--   * Three-part naming: [<lakehouse_sql_db>].dbo.<silver_table> works inside
--     the same Fabric workspace SQL endpoint.

CREATE SCHEMA IF NOT EXISTS dbo;

DROP TABLE IF EXISTS dbo.dim_date;
CREATE TABLE dbo.dim_date AS
SELECT DISTINCT
    CAST(order_date AS DATE) AS date_key,
    DATEPART(year, order_date) AS calendar_year,
    DATEPART(quarter, order_date) AS calendar_quarter,
    DATEPART(month, order_date) AS calendar_month
FROM lh_bikeops_sales.dbo.silver_dealer_orders;

DROP TABLE IF EXISTS dbo.dim_dealer;
CREATE TABLE dbo.dim_dealer AS
SELECT
    dealer_id,
    dealer_name,
    region,
    tier
FROM lh_bikeops_sales.dbo.silver_dealers;

DROP TABLE IF EXISTS dbo.dim_bike_model;
CREATE TABLE dbo.dim_bike_model AS
SELECT
    model_id,
    model_name,
    category,
    msrp
FROM lh_bikeops_sales.dbo.silver_bike_models;

DROP TABLE IF EXISTS dbo.dim_supplier;
CREATE TABLE dbo.dim_supplier AS
SELECT
    supplier_id,
    supplier_name,
    country,
    risk_tier
FROM lh_bikeops_parts.dbo.silver_suppliers;

DROP TABLE IF EXISTS dbo.dim_plant;
CREATE TABLE dbo.dim_plant AS
SELECT
    plant_id,
    plant_name,
    country,
    capacity_units_per_day
FROM lh_bikeops_production.dbo.silver_plants;

DROP TABLE IF EXISTS dbo.fact_parts_inventory_daily;
CREATE TABLE dbo.fact_parts_inventory_daily AS
SELECT
    snapshot_date AS date_key,
    supplier_id,
    part_id,
    on_hand_units,
    days_of_supply,
    backordered_units
FROM lh_bikeops_parts.dbo.silver_inventory_positions;

DROP TABLE IF EXISTS dbo.fact_production_daily;
CREATE TABLE dbo.fact_production_daily AS
SELECT
    build_date AS date_key,
    plant_id,
    units_completed,
    scrap_units,
    downtime_minutes
FROM lh_bikeops_production.dbo.silver_bike_builds;

DROP TABLE IF EXISTS dbo.fact_logistics_shipment_daily;
CREATE TABLE dbo.fact_logistics_shipment_daily AS
SELECT
    ship_date AS date_key,
    dealer_id,
    distribution_center_id,
    bikes_shipped,
    on_time_flag,
    transit_days,
    freight_cost
FROM lh_bikeops_logistics.dbo.silver_shipments;

DROP TABLE IF EXISTS dbo.fact_sales_daily;
CREATE TABLE dbo.fact_sales_daily AS
SELECT
    sale_date AS date_key,
    dealer_id,
    model_id,
    units_sold,
    net_revenue,
    gross_margin,
    discount_amount
FROM lh_bikeops_sales.dbo.silver_monthly_sales;

DROP TABLE IF EXISTS dbo.fact_enterprise_kpi_daily;
CREATE TABLE dbo.fact_enterprise_kpi_daily AS
SELECT
    s.date_key,
    SUM(s.net_revenue) AS net_revenue,
    SUM(s.gross_margin) AS gross_margin,
    SUM(p.units_completed) AS units_built,
    SUM(l.bikes_shipped) AS units_shipped,
    AVG(CAST(l.on_time_flag AS FLOAT)) AS dealer_otif
FROM dbo.fact_sales_daily s
LEFT JOIN dbo.fact_production_daily p ON p.date_key = s.date_key
LEFT JOIN dbo.fact_logistics_shipment_daily l ON l.date_key = s.date_key
GROUP BY s.date_key;
