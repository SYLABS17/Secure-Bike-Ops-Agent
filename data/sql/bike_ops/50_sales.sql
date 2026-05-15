DROP TABLE IF EXISTS dbo.domain_kpi_snapshot;
DROP TABLE IF EXISTS dbo.promotions;
DROP TABLE IF EXISTS dbo.monthly_sales;
DROP TABLE IF EXISTS dbo.dealer_orders;
DROP TABLE IF EXISTS dbo.bike_models;
DROP TABLE IF EXISTS dbo.dealers;
GO

CREATE TABLE dbo.dealers (
    dealer_id INT PRIMARY KEY,
    dealer_name NVARCHAR(120) NOT NULL,
    market NVARCHAR(80) NOT NULL,
    tier NVARCHAR(40) NOT NULL
);

CREATE TABLE dbo.bike_models (
    model_id INT PRIMARY KEY,
    model_name NVARCHAR(120) NOT NULL,
    category NVARCHAR(80) NOT NULL,
    list_price DECIMAL(12,2) NOT NULL,
    standard_cost DECIMAL(12,2) NOT NULL
);

CREATE TABLE dbo.dealer_orders (
    dealer_order_id INT PRIMARY KEY,
    dealer_id INT NOT NULL REFERENCES dbo.dealers(dealer_id),
    model_id INT NOT NULL REFERENCES dbo.bike_models(model_id),
    order_date DATE NOT NULL,
    ordered_units INT NOT NULL,
    fulfilled_units INT NOT NULL,
    status NVARCHAR(40) NOT NULL
);

CREATE TABLE dbo.monthly_sales (
    sales_id INT PRIMARY KEY,
    dealer_id INT NOT NULL REFERENCES dbo.dealers(dealer_id),
    model_id INT NOT NULL REFERENCES dbo.bike_models(model_id),
    sales_month DATE NOT NULL,
    units_sold INT NOT NULL,
    net_revenue DECIMAL(18,2) NOT NULL,
    gross_margin DECIMAL(18,2) NOT NULL,
    discount_amount DECIMAL(18,2) NOT NULL
);

CREATE TABLE dbo.promotions (
    promotion_id INT PRIMARY KEY,
    model_id INT NOT NULL REFERENCES dbo.bike_models(model_id),
    promotion_name NVARCHAR(120) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    discount_rate_pct DECIMAL(6,2) NOT NULL
);

CREATE TABLE dbo.domain_kpi_snapshot (
    snapshot_month DATE PRIMARY KEY,
    net_revenue DECIMAL(18,2) NOT NULL,
    gross_margin_pct DECIMAL(6,2) NOT NULL,
    dealer_order_fill_rate DECIMAL(6,2) NOT NULL,
    discount_rate_pct DECIMAL(6,2) NOT NULL
);
GO

INSERT INTO dbo.dealers VALUES
    (301, 'Summit Cycle Group', 'Pacific Northwest', 'strategic'),
    (302, 'Metro Pedal Works', 'Northeast', 'strategic'),
    (303, 'Lakeside Bike Co', 'Great Lakes', 'growth'),
    (304, 'Canyon Wheelhouse', 'Southwest', 'growth');

INSERT INTO dbo.bike_models VALUES
    (1, 'TrailRidge 29 Pro', 'Mountain', 2499.00, 1530.00),
    (2, 'CityGlide Commuter', 'Commuter', 1099.00, 690.00),
    (3, 'GravelQuest Carbon', 'Gravel', 3199.00, 2040.00),
    (4, 'AeroSprint Road', 'Road', 3899.00, 2460.00);

INSERT INTO dbo.dealer_orders VALUES
    (41001, 301, 3, '2026-05-01', 90, 58, 'partially-fulfilled'),
    (41002, 302, 1, '2026-05-02', 120, 96, 'partially-fulfilled'),
    (41003, 303, 2, '2026-05-03', 140, 140, 'fulfilled'),
    (41004, 304, 4, '2026-05-03', 75, 62, 'partially-fulfilled');

INSERT INTO dbo.monthly_sales VALUES
    (51001, 301, 3, '2026-05-01', 74, 219891.00, 75111.00, 16785.00),
    (51002, 302, 1, '2026-05-01', 106, 245641.00, 78121.00, 19288.00),
    (51003, 303, 2, '2026-05-01', 138, 142899.00, 45123.00, 8842.00),
    (51004, 304, 4, '2026-05-01', 61, 220623.00, 72814.00, 17219.00);

INSERT INTO dbo.promotions VALUES
    (61001, 3, 'Spring Gravel Dealer Recovery', '2026-04-15', '2026-05-31', 7.50),
    (61002, 1, 'Mountain Demo Fleet Support', '2026-05-01', '2026-05-31', 6.00),
    (61003, 2, 'Urban Commuter Bundle', '2026-05-01', '2026-06-15', 4.00);

INSERT INTO dbo.domain_kpi_snapshot VALUES
    ('2026-01-01', 18420000.00, 34.8, 96.2, 3.4),
    ('2026-02-01', 18990000.00, 35.1, 95.8, 3.6),
    ('2026-03-01', 19650000.00, 35.0, 94.4, 4.1),
    ('2026-04-01', 18110000.00, 32.7, 88.6, 5.8),
    ('2026-05-01', 17640000.00, 31.9, 84.7, 6.9);
GO