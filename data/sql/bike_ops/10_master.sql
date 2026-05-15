DROP TABLE IF EXISTS dbo.graph_integration_backlog;
DROP TABLE IF EXISTS dbo.agent_handoff_policy;
DROP TABLE IF EXISTS dbo.enterprise_kpi_snapshot;
DROP TABLE IF EXISTS dbo.business_units;
GO

CREATE TABLE dbo.business_units (
    business_unit_id INT IDENTITY(1,1) PRIMARY KEY,
    business_unit_key NVARCHAR(40) NOT NULL UNIQUE,
    display_name NVARCHAR(120) NOT NULL,
    source_database NVARCHAR(128) NOT NULL,
    executive_owner NVARCHAR(120) NOT NULL
);
GO

CREATE TABLE dbo.enterprise_kpi_snapshot (
    snapshot_month DATE NOT NULL,
    net_revenue DECIMAL(18,2) NOT NULL,
    gross_margin_pct DECIMAL(6,2) NOT NULL,
    supplier_otd_pct DECIMAL(6,2) NOT NULL,
    plan_attainment_pct DECIMAL(6,2) NOT NULL,
    dealer_otif_pct DECIMAL(6,2) NOT NULL,
    open_risk_count INT NOT NULL,
    PRIMARY KEY (snapshot_month)
);
GO

CREATE TABLE dbo.agent_handoff_policy (
    policy_id INT IDENTITY(1,1) PRIMARY KEY,
    from_agent NVARCHAR(80) NOT NULL,
    to_agent NVARCHAR(80) NOT NULL,
    trigger_phrase NVARCHAR(160) NOT NULL,
    evidence_required NVARCHAR(400) NOT NULL,
    private_tool_route NVARCHAR(240) NOT NULL
);
GO

CREATE TABLE dbo.graph_integration_backlog (
    backlog_id INT IDENTITY(1,1) PRIMARY KEY,
    graph_option NVARCHAR(40) NOT NULL,
    target_runtime NVARCHAR(80) NOT NULL,
    private_network_pattern NVARCHAR(240) NOT NULL,
    status NVARCHAR(40) NOT NULL
);
GO

INSERT INTO dbo.business_units (business_unit_key, display_name, source_database, executive_owner)
VALUES
    ('parts', 'Parts and Supplier Operations', 'bikeops_parts', 'VP Supply Base'),
    ('production', 'Bike Production Operations', 'bikeops_production', 'VP Manufacturing'),
    ('logistics', 'Dealer Logistics and Delivery', 'bikeops_logistics', 'VP Logistics'),
    ('sales', 'Dealer Sales and Revenue', 'bikeops_sales', 'VP Sales');

INSERT INTO dbo.enterprise_kpi_snapshot (snapshot_month, net_revenue, gross_margin_pct, supplier_otd_pct, plan_attainment_pct, dealer_otif_pct, open_risk_count)
VALUES
    ('2026-01-01', 18420000.00, 34.8, 95.4, 96.2, 94.7, 3),
    ('2026-02-01', 18990000.00, 35.1, 94.8, 95.6, 94.1, 4),
    ('2026-03-01', 19650000.00, 35.0, 92.9, 93.8, 92.2, 7),
    ('2026-04-01', 18110000.00, 32.7, 88.6, 89.9, 86.5, 12),
    ('2026-05-01', 17640000.00, 31.9, 86.8, 87.4, 84.9, 15);

INSERT INTO dbo.agent_handoff_policy (from_agent, to_agent, trigger_phrase, evidence_required, private_tool_route)
VALUES
    ('BikeOpsEnterpriseMasterAgent', 'BikeOpsPartsAgent', 'part shortage', 'supplier_otd_pct, days_of_supply, backordered_units, defect_ppm', 'https://sql-mcp.bikeops.internal/mcp/domains/parts'),
    ('BikeOpsEnterpriseMasterAgent', 'BikeOpsProductionAgent', 'build-plan variance', 'plan_attainment_pct, units_completed, scrap_rate_pct, downtime_minutes', 'https://sql-mcp.bikeops.internal/mcp/domains/production'),
    ('BikeOpsEnterpriseMasterAgent', 'BikeOpsLogisticsAgent', 'late dealer delivery', 'dealer_otif_pct, late_shipments, transit_days, freight_cost_per_bike', 'https://sql-mcp.bikeops.internal/mcp/domains/logistics'),
    ('BikeOpsEnterpriseMasterAgent', 'BikeOpsSalesAgent', 'revenue decline', 'net_revenue, gross_margin_pct, dealer_order_fill_rate, discount_rate_pct', 'https://sql-mcp.bikeops.internal/mcp/domains/sales');

INSERT INTO dbo.graph_integration_backlog (graph_option, target_runtime, private_network_pattern, status)
VALUES
    ('Cosmos DB Gremlin', 'Azure PaaS', 'Private endpoint in Foundry or operations VNet with private DNS', 'planned'),
    ('Neo4j', 'AKS StatefulSet', 'Internal load balancer, private disks, namespace network policy', 'planned');
GO