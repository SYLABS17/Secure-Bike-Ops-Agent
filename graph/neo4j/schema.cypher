// RCA DB Neo4j schema
// Run this first in Neo4j Aura, Neo4j Browser, or cypher-shell.

CREATE CONSTRAINT rca_metric_id IF NOT EXISTS
FOR (n:Metric) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_period_id IF NOT EXISTS
FOR (n:TimePeriod) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_observation_id IF NOT EXISTS
FOR (n:Observation) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_driver_id IF NOT EXISTS
FOR (n:Driver) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_segment_id IF NOT EXISTS
FOR (n:Segment) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_hypothesis_id IF NOT EXISTS
FOR (n:Hypothesis) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_evidence_id IF NOT EXISTS
FOR (n:Evidence) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_recommendation_id IF NOT EXISTS
FOR (n:Recommendation) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_action_id IF NOT EXISTS
FOR (n:Action) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_owner_id IF NOT EXISTS
FOR (n:Owner) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_agent_id IF NOT EXISTS
FOR (n:Agent) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_datasource_id IF NOT EXISTS
FOR (n:DataSource) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT rca_report_id IF NOT EXISTS
FOR (n:Report) REQUIRE n.id IS UNIQUE;

CREATE INDEX rca_metric_name IF NOT EXISTS
FOR (n:Metric) ON (n.name);

CREATE INDEX rca_segment_type IF NOT EXISTS
FOR (n:Segment) ON (n.segment_type);

CREATE INDEX rca_driver_category IF NOT EXISTS
FOR (n:Driver) ON (n.category);

CREATE INDEX rca_observation_status IF NOT EXISTS
FOR (n:Observation) ON (n.status);
