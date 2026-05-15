DROP TABLE IF EXISTS dbo.domain_kpi_snapshot;
DROP TABLE IF EXISTS dbo.quality_incidents;
DROP TABLE IF EXISTS dbo.purchase_orders;
DROP TABLE IF EXISTS dbo.inventory_positions;
DROP TABLE IF EXISTS dbo.part_catalog;
DROP TABLE IF EXISTS dbo.suppliers;
GO

CREATE TABLE dbo.suppliers (
    supplier_id INT PRIMARY KEY,
    supplier_name NVARCHAR(120) NOT NULL,
    country NVARCHAR(80) NOT NULL,
    risk_tier NVARCHAR(20) NOT NULL
);

CREATE TABLE dbo.part_catalog (
    part_id INT PRIMARY KEY,
    part_number NVARCHAR(40) NOT NULL UNIQUE,
    part_name NVARCHAR(120) NOT NULL,
    category NVARCHAR(80) NOT NULL,
    standard_cost DECIMAL(12,2) NOT NULL,
    supplier_id INT NOT NULL REFERENCES dbo.suppliers(supplier_id)
);

CREATE TABLE dbo.inventory_positions (
    part_id INT NOT NULL REFERENCES dbo.part_catalog(part_id),
    snapshot_date DATE NOT NULL,
    on_hand_units INT NOT NULL,
    allocated_units INT NOT NULL,
    backordered_units INT NOT NULL,
    days_of_supply DECIMAL(8,2) NOT NULL,
    PRIMARY KEY (part_id, snapshot_date)
);

CREATE TABLE dbo.purchase_orders (
    purchase_order_id INT PRIMARY KEY,
    part_id INT NOT NULL REFERENCES dbo.part_catalog(part_id),
    supplier_id INT NOT NULL REFERENCES dbo.suppliers(supplier_id),
    order_date DATE NOT NULL,
    promised_date DATE NOT NULL,
    received_date DATE NULL,
    ordered_units INT NOT NULL,
    received_units INT NOT NULL,
    status NVARCHAR(40) NOT NULL
);

CREATE TABLE dbo.quality_incidents (
    incident_id INT PRIMARY KEY,
    part_id INT NOT NULL REFERENCES dbo.part_catalog(part_id),
    detected_date DATE NOT NULL,
    defect_type NVARCHAR(80) NOT NULL,
    rejected_units INT NOT NULL,
    disposition NVARCHAR(80) NOT NULL
);

CREATE TABLE dbo.domain_kpi_snapshot (
    snapshot_month DATE PRIMARY KEY,
    supplier_otd_pct DECIMAL(6,2) NOT NULL,
    days_of_supply DECIMAL(8,2) NOT NULL,
    backordered_units INT NOT NULL,
    defect_ppm INT NOT NULL
);
GO

INSERT INTO dbo.suppliers VALUES
    (1, 'Alpine Alloy Works', 'United States', 'medium'),
    (2, 'Kobe Drivetrain Ltd', 'Japan', 'low'),
    (3, 'Rheinland Brake Systems', 'Germany', 'low'),
    (4, 'Valencia Carbon Composites', 'Spain', 'high');

INSERT INTO dbo.part_catalog VALUES
    (101, 'FRM-AL-7005', 'Hydroformed aluminum frame', 'Frame', 188.00, 1),
    (102, 'DRV-12S-PRO', '12 speed drivetrain kit', 'Drivetrain', 246.00, 2),
    (103, 'BRK-HYD-X2', 'Hydraulic disc brake set', 'Braking', 119.00, 3),
    (104, 'FRK-CBN-GRV', 'Carbon gravel fork', 'Fork', 156.00, 4),
    (105, 'WHL-700C-END', 'Endurance wheelset', 'Wheel', 98.00, 1);

INSERT INTO dbo.inventory_positions VALUES
    (101, '2026-05-01', 420, 350, 0, 18.4),
    (102, '2026-05-01', 185, 260, 75, 7.2),
    (103, '2026-05-01', 610, 540, 0, 22.1),
    (104, '2026-05-01', 96, 210, 114, 4.8),
    (105, '2026-05-01', 730, 655, 0, 25.7);

INSERT INTO dbo.purchase_orders VALUES
    (5001, 102, 2, '2026-04-10', '2026-04-28', '2026-05-06', 320, 260, 'partial-late'),
    (5002, 104, 4, '2026-04-12', '2026-04-30', NULL, 240, 0, 'late-open'),
    (5003, 103, 3, '2026-04-15', '2026-05-03', '2026-05-02', 500, 500, 'received'),
    (5004, 101, 1, '2026-04-18', '2026-05-05', '2026-05-05', 300, 300, 'received');

INSERT INTO dbo.quality_incidents VALUES
    (9001, 104, '2026-04-22', 'steerer tube void', 18, 'supplier corrective action'),
    (9002, 102, '2026-05-04', 'cassette indexing drift', 12, 'rework'),
    (9003, 101, '2026-05-05', 'paint adhesion', 9, 'scrap');

INSERT INTO dbo.domain_kpi_snapshot VALUES
    ('2026-01-01', 95.4, 21.6, 6, 410),
    ('2026-02-01', 94.8, 20.2, 14, 460),
    ('2026-03-01', 92.9, 17.5, 38, 690),
    ('2026-04-01', 88.6, 11.8, 141, 1180),
    ('2026-05-01', 86.8, 9.7, 189, 1460);
GO