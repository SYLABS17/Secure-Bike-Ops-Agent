// Synthetic RCA DB graph seed data for Neo4j
// Database/use-case name: RCA DB
// Run after graph/neo4j/schema.cypher.
// The data is synthetic and safe for demos. It models an end-to-end revenue RCA investigation.

// Optional cleanup for repeatable demo loads.
MATCH (n)
WHERE n.demo_dataset = 'rca-db-synthetic-v1'
DETACH DELETE n;

MERGE (metric:Metric {id: 'metric_revenue'})
SET metric.name = 'Revenue',
    metric.description = 'Booked sales revenue from order lines',
    metric.unit = 'USD',
    metric.calculation = 'SUM(line_total)',
    metric.demo_dataset = 'rca-db-synthetic-v1';

MERGE (baseline:TimePeriod {id: 'period_2025_q3'})
SET baseline.name = 'FY2025 Q3',
    baseline.period_type = 'quarter',
    baseline.start_date = date('2025-07-01'),
    baseline.end_date = date('2025-09-30'),
    baseline.demo_dataset = 'rca-db-synthetic-v1';

MERGE (comparison:TimePeriod {id: 'period_2025_q4'})
SET comparison.name = 'FY2025 Q4',
    comparison.period_type = 'quarter',
    comparison.start_date = date('2025-10-01'),
    comparison.end_date = date('2025-12-31'),
    comparison.demo_dataset = 'rca-db-synthetic-v1';

MERGE (observation:Observation {id: 'obs_revenue_decline_qoq'})
SET observation.name = 'Quarter-over-quarter revenue decline',
    observation.status = 'investigated',
    observation.baseline_value = 12800000.0,
    observation.comparison_value = 11240000.0,
    observation.absolute_change = -1560000.0,
    observation.percent_change = -12.19,
    observation.severity = 'high',
    observation.business_question = 'Why did revenue decline in FY2025 Q4 compared with FY2025 Q3?',
    observation.demo_dataset = 'rca-db-synthetic-v1';

MERGE (observation)-[:MEASURES]->(metric)
MERGE (observation)-[:BASELINE_PERIOD]->(baseline)
MERGE (observation)-[:COMPARISON_PERIOD]->(comparison);

UNWIND [
  {id: 'seg_territory_north_america', name: 'North America', segment_type: 'territory_group'},
  {id: 'seg_territory_pacific', name: 'Pacific', segment_type: 'territory_group'},
  {id: 'seg_territory_europe', name: 'Europe', segment_type: 'territory_group'},
  {id: 'seg_category_bikes', name: 'Bikes', segment_type: 'product_category'},
  {id: 'seg_category_components', name: 'Components', segment_type: 'product_category'},
  {id: 'seg_category_clothing', name: 'Clothing', segment_type: 'product_category'},
  {id: 'seg_customer_enterprise', name: 'Enterprise Accounts', segment_type: 'customer_segment'},
  {id: 'seg_customer_reseller', name: 'Reseller Channel', segment_type: 'customer_segment'},
  {id: 'seg_customer_online', name: 'Online Direct', segment_type: 'customer_segment'}
] AS row
MERGE (segment:Segment {id: row.id})
SET segment.name = row.name,
    segment.segment_type = row.segment_type,
    segment.demo_dataset = 'rca-db-synthetic-v1'
MERGE (observation)-[:SLICED_BY]->(segment);

UNWIND [
  {id: 'driver_na_volume_drop', name: 'North America order volume decline', category: 'volume', impact: -610000.0, confidence: 0.82, rank: 1, segment_id: 'seg_territory_north_america'},
  {id: 'driver_bikes_mix_shift', name: 'Product mix shifted away from high-value bikes', category: 'mix', impact: -420000.0, confidence: 0.76, rank: 2, segment_id: 'seg_category_bikes'},
  {id: 'driver_enterprise_delays', name: 'Enterprise account order delays', category: 'customer_behavior', impact: -310000.0, confidence: 0.69, rank: 3, segment_id: 'seg_customer_enterprise'},
  {id: 'driver_discounting_components', name: 'Component discounting increased', category: 'price_discount', impact: -145000.0, confidence: 0.58, rank: 4, segment_id: 'seg_category_components'},
  {id: 'driver_pacific_growth_offset', name: 'Pacific growth partially offset decline', category: 'offset', impact: 90000.0, confidence: 0.72, rank: 5, segment_id: 'seg_territory_pacific'}
] AS row
MATCH (segment:Segment {id: row.segment_id})
MERGE (driver:Driver {id: row.id})
SET driver.name = row.name,
    driver.category = row.category,
    driver.estimated_impact_usd = row.impact,
    driver.confidence = row.confidence,
    driver.rank = row.rank,
    driver.demo_dataset = 'rca-db-synthetic-v1'
MERGE (driver)-[:AFFECTS]->(metric)
MERGE (driver)-[:EXPLAINS {impact_usd: row.impact, confidence: row.confidence}]->(observation)
MERGE (driver)-[:CONCENTRATED_IN]->(segment);

UNWIND [
  {id: 'hyp_volume', name: 'Demand volume decline', method: 'contribution_analysis', driver_id: 'driver_na_volume_drop'},
  {id: 'hyp_mix', name: 'Revenue mix shifted to lower-value products', method: 'mix_analysis', driver_id: 'driver_bikes_mix_shift'},
  {id: 'hyp_customer_timing', name: 'Key customers delayed orders into next period', method: 'customer_cohort_review', driver_id: 'driver_enterprise_delays'},
  {id: 'hyp_discount', name: 'Discounting reduced realized revenue', method: 'price_discount_decomposition', driver_id: 'driver_discounting_components'}
] AS row
MATCH (driver:Driver {id: row.driver_id})
MERGE (hypothesis:Hypothesis {id: row.id})
SET hypothesis.name = row.name,
    hypothesis.method = row.method,
    hypothesis.status = 'supported_for_demo',
    hypothesis.demo_dataset = 'rca-db-synthetic-v1'
MERGE (hypothesis)-[:TESTS]->(driver);

UNWIND [
  {id: 'evidence_na_orders', name: 'North America order count declined 18 percent', evidence_type: 'metric_delta', value: '-18%', driver_id: 'driver_na_volume_drop'},
  {id: 'evidence_bikes_decline', name: 'Bikes category declined faster than total revenue', evidence_type: 'category_variance', value: '-16%', driver_id: 'driver_bikes_mix_shift'},
  {id: 'evidence_enterprise_accounts', name: 'Top enterprise accounts created 20 fewer large orders', evidence_type: 'customer_contribution', value: '20 orders', driver_id: 'driver_enterprise_delays'},
  {id: 'evidence_component_discount', name: 'Average discount rate increased in Components', evidence_type: 'discount_rate', value: '+2.8 pts', driver_id: 'driver_discounting_components'},
  {id: 'evidence_pacific_growth', name: 'Pacific territory grew despite global decline', evidence_type: 'offset', value: '+90K USD', driver_id: 'driver_pacific_growth_offset'}
] AS row
MATCH (driver:Driver {id: row.driver_id})
MERGE (evidence:Evidence {id: row.id})
SET evidence.name = row.name,
    evidence.evidence_type = row.evidence_type,
    evidence.value = row.value,
    evidence.source = 'synthetic RCA DB demo data',
    evidence.demo_dataset = 'rca-db-synthetic-v1'
MERGE (evidence)-[:SUPPORTS]->(driver);

UNWIND [
  {id: 'owner_sales_ops', name: 'Sales Operations', function: 'Revenue Operations'},
  {id: 'owner_product', name: 'Product Management', function: 'Product'},
  {id: 'owner_finance', name: 'Finance Analytics', function: 'Finance'},
  {id: 'owner_data', name: 'Data Analytics', function: 'Data'}
] AS row
MERGE (owner:Owner {id: row.id})
SET owner.name = row.name,
    owner.function = row.function,
    owner.demo_dataset = 'rca-db-synthetic-v1';

UNWIND [
  {id: 'rec_na_recovery', name: 'Launch North America recovery review', priority: 'high', driver_id: 'driver_na_volume_drop', owner_id: 'owner_sales_ops'},
  {id: 'rec_bikes_mix', name: 'Review bike category demand and pipeline', priority: 'high', driver_id: 'driver_bikes_mix_shift', owner_id: 'owner_product'},
  {id: 'rec_customer_followup', name: 'Follow up with delayed enterprise accounts', priority: 'medium', driver_id: 'driver_enterprise_delays', owner_id: 'owner_sales_ops'},
  {id: 'rec_discount_review', name: 'Validate component discount policy', priority: 'medium', driver_id: 'driver_discounting_components', owner_id: 'owner_finance'}
] AS row
MATCH (driver:Driver {id: row.driver_id})
MATCH (owner:Owner {id: row.owner_id})
MERGE (recommendation:Recommendation {id: row.id})
SET recommendation.name = row.name,
    recommendation.priority = row.priority,
    recommendation.status = 'proposed',
    recommendation.demo_dataset = 'rca-db-synthetic-v1'
MERGE (recommendation)-[:ADDRESSES]->(driver)
MERGE (recommendation)-[:OWNED_BY]->(owner);

UNWIND [
  {id: 'action_sales_review', name: 'Review top declining North America accounts', due_in_days: 7, recommendation_id: 'rec_na_recovery'},
  {id: 'action_bikes_pipeline', name: 'Compare bike pipeline and inventory constraints', due_in_days: 10, recommendation_id: 'rec_bikes_mix'},
  {id: 'action_enterprise_contact', name: 'Contact delayed enterprise accounts', due_in_days: 5, recommendation_id: 'rec_customer_followup'},
  {id: 'action_discount_audit', name: 'Audit component discount exceptions', due_in_days: 14, recommendation_id: 'rec_discount_review'}
] AS row
MATCH (recommendation:Recommendation {id: row.recommendation_id})
MERGE (action:Action {id: row.id})
SET action.name = row.name,
    action.status = 'not_started',
    action.due_in_days = row.due_in_days,
    action.demo_dataset = 'rca-db-synthetic-v1'
MERGE (action)-[:IMPLEMENTS]->(recommendation);

UNWIND [
  {id: 'agent_orchestrator', name: 'RCA Orchestrator', role: 'Plans and coordinates the investigation'},
  {id: 'agent_data_retrieval', name: 'Data Retrieval Agent', role: 'Retrieves graph and metric evidence'},
  {id: 'agent_rca_analyst', name: 'RCA Analyst Agent', role: 'Ranks root causes and validates evidence'},
  {id: 'agent_report_generator', name: 'Report Generator Agent', role: 'Generates executive RCA narrative'}
] AS row
MERGE (agent:Agent {id: row.id})
SET agent.name = row.name,
    agent.role = row.role,
    agent.demo_dataset = 'rca-db-synthetic-v1'
MERGE (agent)-[:PARTICIPATES_IN]->(observation);

UNWIND [
  {id: 'source_neo4j_rca_db', name: 'Neo4j RCA DB', system_type: 'graph_database'},
  {id: 'source_synthetic_sales', name: 'Synthetic Sales Facts', system_type: 'demo_dataset'},
  {id: 'source_business_rules', name: 'RCA Business Rules', system_type: 'governance'}
] AS row
MERGE (source:DataSource {id: row.id})
SET source.name = row.name,
    source.system_type = row.system_type,
    source.demo_dataset = 'rca-db-synthetic-v1'
MERGE (source)-[:PROVIDES_EVIDENCE_FOR]->(observation);

MERGE (report:Report {id: 'report_revenue_decline_qoq'})
SET report.name = 'Executive RCA Report - Revenue Decline QoQ',
    report.status = 'sample_complete',
    report.summary = 'Revenue declined by 12.19 percent, with the largest modeled contributors in North America volume, bike category mix, enterprise account timing, and component discounting.',
    report.demo_dataset = 'rca-db-synthetic-v1'
MERGE (report)-[:SUMMARIZES]->(observation);

UNWIND ['rec_na_recovery', 'rec_bikes_mix', 'rec_customer_followup', 'rec_discount_review'] AS recommendation_id
MATCH (report:Report {id: 'report_revenue_decline_qoq'})
MATCH (recommendation:Recommendation {id: recommendation_id})
MERGE (report)-[:INCLUDES]->(recommendation);
