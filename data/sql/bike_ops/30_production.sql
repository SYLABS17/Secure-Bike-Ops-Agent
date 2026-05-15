DROP TABLE IF EXISTS dbo.domain_kpi_snapshot;
DROP TABLE IF EXISTS dbo.line_downtime_events;
DROP TABLE IF EXISTS dbo.bike_builds;
DROP TABLE IF EXISTS dbo.production_orders;
DROP TABLE IF EXISTS dbo.work_centers;
DROP TABLE IF EXISTS dbo.plants;
GO

CREATE TABLE dbo.plants (
    plant_id INT PRIMARY KEY,
    plant_name NVARCHAR(120) NOT NULL,
    region NVARCHAR(80) NOT NULL
);

CREATE TABLE dbo.work_centers (
    work_center_id INT PRIMARY KEY,
    plant_id INT NOT NULL REFERENCES dbo.plants(plant_id),
    work_center_name NVARCHAR(120) NOT NULL,
    line_type NVARCHAR(80) NOT NULL
);

CREATE TABLE dbo.production_orders (
    production_order_id INT PRIMARY KEY,
    plant_id INT NOT NULL REFERENCES dbo.plants(plant_id),
    bike_model NVARCHAR(120) NOT NULL,
    planned_start DATE NOT NULL,
    planned_units INT NOT NULL,
    completed_units INT NOT NULL,
    status NVARCHAR(40) NOT NULL
);

CREATE TABLE dbo.bike_builds (
    build_id INT PRIMARY KEY,
    production_order_id INT NOT NULL REFERENCES dbo.production_orders(production_order_id),
    build_date DATE NOT NULL,
    serial_prefix NVARCHAR(40) NOT NULL,
    units_completed INT NOT NULL,
    units_scrapped INT NOT NULL
);

CREATE TABLE dbo.line_downtime_events (
    downtime_event_id INT PRIMARY KEY,
    work_center_id INT NOT NULL REFERENCES dbo.work_centers(work_center_id),
    event_date DATE NOT NULL,
    reason_code NVARCHAR(80) NOT NULL,
    downtime_minutes INT NOT NULL,
    linked_part_number NVARCHAR(40) NULL
);

CREATE TABLE dbo.domain_kpi_snapshot (
    snapshot_month DATE PRIMARY KEY,
    plan_attainment_pct DECIMAL(6,2) NOT NULL,
    units_completed INT NOT NULL,
    scrap_rate_pct DECIMAL(6,2) NOT NULL,
    downtime_minutes INT NOT NULL
);
GO

INSERT INTO dbo.plants VALUES
    (1, 'Cascade Assembly Plant', 'North America'),
    (2, 'Danube Performance Plant', 'Europe');

INSERT INTO dbo.work_centers VALUES
    (101, 1, 'Frame Prep Line 1', 'frame-prep'),
    (102, 1, 'Final Assembly Line 2', 'final-assembly'),
    (201, 2, 'Carbon Cell A', 'composite'),
    (202, 2, 'Final Assembly Line 4', 'final-assembly');

INSERT INTO dbo.production_orders VALUES
    (7001, 1, 'TrailRidge 29 Pro', '2026-05-01', 620, 548, 'behind-plan'),
    (7002, 1, 'CityGlide Commuter', '2026-05-01', 780, 760, 'on-plan'),
    (7003, 2, 'GravelQuest Carbon', '2026-05-01', 520, 386, 'behind-plan'),
    (7004, 2, 'AeroSprint Road', '2026-05-01', 440, 431, 'on-plan');

INSERT INTO dbo.bike_builds VALUES
    (8101, 7001, '2026-05-06', 'TR29', 118, 4),
    (8102, 7002, '2026-05-06', 'CGCM', 164, 2),
    (8103, 7003, '2026-05-06', 'GQCB', 72, 8),
    (8104, 7004, '2026-05-06', 'ASRD', 91, 1);

INSERT INTO dbo.line_downtime_events VALUES
    (9101, 202, '2026-05-03', 'missing carbon forks', 265, 'FRK-CBN-GRV'),
    (9102, 102, '2026-05-04', 'drivetrain kit shortage', 190, 'DRV-12S-PRO'),
    (9103, 201, '2026-05-05', 'quality hold', 145, 'FRK-CBN-GRV'),
    (9104, 101, '2026-05-05', 'paint booth maintenance', 55, NULL);

INSERT INTO dbo.domain_kpi_snapshot VALUES
    ('2026-01-01', 96.2, 8420, 1.40, 840),
    ('2026-02-01', 95.6, 8680, 1.50, 910),
    ('2026-03-01', 93.8, 8910, 1.90, 1215),
    ('2026-04-01', 89.9, 8140, 2.60, 1790),
    ('2026-05-01', 87.4, 7720, 3.10, 2260);
GO