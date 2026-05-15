DROP TABLE IF EXISTS dbo.domain_kpi_snapshot;
DROP TABLE IF EXISTS dbo.delivery_exceptions;
DROP TABLE IF EXISTS dbo.carrier_events;
DROP TABLE IF EXISTS dbo.shipments;
DROP TABLE IF EXISTS dbo.distribution_centers;
DROP TABLE IF EXISTS dbo.dealers;
GO

CREATE TABLE dbo.dealers (
    dealer_id INT PRIMARY KEY,
    dealer_name NVARCHAR(120) NOT NULL,
    market NVARCHAR(80) NOT NULL,
    tier NVARCHAR(40) NOT NULL
);

CREATE TABLE dbo.distribution_centers (
    dc_id INT PRIMARY KEY,
    dc_name NVARCHAR(120) NOT NULL,
    region NVARCHAR(80) NOT NULL
);

CREATE TABLE dbo.shipments (
    shipment_id INT PRIMARY KEY,
    dealer_id INT NOT NULL REFERENCES dbo.dealers(dealer_id),
    dc_id INT NOT NULL REFERENCES dbo.distribution_centers(dc_id),
    ship_date DATE NOT NULL,
    promised_delivery_date DATE NOT NULL,
    actual_delivery_date DATE NULL,
    bike_units INT NOT NULL,
    carrier NVARCHAR(80) NOT NULL,
    freight_cost DECIMAL(12,2) NOT NULL,
    status NVARCHAR(40) NOT NULL
);

CREATE TABLE dbo.carrier_events (
    carrier_event_id INT PRIMARY KEY,
    shipment_id INT NOT NULL REFERENCES dbo.shipments(shipment_id),
    event_date DATE NOT NULL,
    event_type NVARCHAR(80) NOT NULL,
    event_location NVARCHAR(120) NOT NULL
);

CREATE TABLE dbo.delivery_exceptions (
    exception_id INT PRIMARY KEY,
    shipment_id INT NOT NULL REFERENCES dbo.shipments(shipment_id),
    exception_type NVARCHAR(80) NOT NULL,
    exception_reason NVARCHAR(160) NOT NULL,
    estimated_delay_days INT NOT NULL
);

CREATE TABLE dbo.domain_kpi_snapshot (
    snapshot_month DATE PRIMARY KEY,
    dealer_otif_pct DECIMAL(6,2) NOT NULL,
    late_shipments INT NOT NULL,
    transit_days DECIMAL(6,2) NOT NULL,
    freight_cost_per_bike DECIMAL(12,2) NOT NULL
);
GO

INSERT INTO dbo.dealers VALUES
    (301, 'Summit Cycle Group', 'Pacific Northwest', 'strategic'),
    (302, 'Metro Pedal Works', 'Northeast', 'strategic'),
    (303, 'Lakeside Bike Co', 'Great Lakes', 'growth'),
    (304, 'Canyon Wheelhouse', 'Southwest', 'growth');

INSERT INTO dbo.distribution_centers VALUES
    (11, 'Portland DC', 'West'),
    (12, 'Columbus DC', 'Central'),
    (13, 'Rotterdam DC', 'Europe');

INSERT INTO dbo.shipments VALUES
    (60001, 301, 11, '2026-05-01', '2026-05-04', '2026-05-04', 86, 'BlueLine Freight', 4128.00, 'delivered'),
    (60002, 302, 12, '2026-05-01', '2026-05-04', '2026-05-07', 112, 'NorthStar Logistics', 7056.00, 'delivered-late'),
    (60003, 303, 12, '2026-05-02', '2026-05-05', NULL, 74, 'NorthStar Logistics', 4884.00, 'in-exception'),
    (60004, 304, 11, '2026-05-03', '2026-05-06', '2026-05-08', 58, 'BlueLine Freight', 3538.00, 'delivered-late');

INSERT INTO dbo.carrier_events VALUES
    (70001, 60002, '2026-05-04', 'terminal delay', 'Harrisburg Terminal'),
    (70002, 60003, '2026-05-05', 'linehaul missed', 'Columbus DC'),
    (70003, 60004, '2026-05-06', 'weather hold', 'Boise Crossdock');

INSERT INTO dbo.delivery_exceptions VALUES
    (80001, 60002, 'late-delivery', 'carrier terminal backlog', 3),
    (80002, 60003, 'missed-pickup', 'driver capacity shortage', 4),
    (80003, 60004, 'weather-delay', 'regional snow closure', 2);

INSERT INTO dbo.domain_kpi_snapshot VALUES
    ('2026-01-01', 94.7, 12, 3.40, 48.20),
    ('2026-02-01', 94.1, 15, 3.50, 49.10),
    ('2026-03-01', 92.2, 24, 3.90, 52.60),
    ('2026-04-01', 86.5, 48, 4.80, 59.40),
    ('2026-05-01', 84.9, 57, 5.10, 62.70);
GO