// RCA DB saved queries for Neo4j Aura Explorer or Neo4j Browser.

// 1. Full RCA DB graph
MATCH path = (n)-[r]-(m)
WHERE n.demo_dataset = 'rca-db-synthetic-v1'
RETURN path
LIMIT 250;

// 2. Executive root cause chain
MATCH path = (driver:Driver)-[:EXPLAINS]->(observation:Observation)-[:MEASURES]->(metric:Metric)
WHERE observation.id = 'obs_revenue_decline_qoq'
OPTIONAL MATCH (evidence:Evidence)-[:SUPPORTS]->(driver)
OPTIONAL MATCH (recommendation:Recommendation)-[:ADDRESSES]->(driver)
RETURN driver, observation, metric, evidence, recommendation
ORDER BY driver.rank;

// 3. Ranked drivers by impact
MATCH (driver:Driver)-[explains:EXPLAINS]->(observation:Observation {id: 'obs_revenue_decline_qoq'})
RETURN driver.rank AS rank,
       driver.name AS driver,
       driver.category AS category,
       explains.impact_usd AS impact_usd,
       explains.confidence AS confidence
ORDER BY rank;

// 4. Evidence and caveats for each driver
MATCH (evidence:Evidence)-[:SUPPORTS]->(driver:Driver)-[:EXPLAINS]->(:Observation {id: 'obs_revenue_decline_qoq'})
RETURN driver.name AS driver,
       evidence.name AS evidence,
       evidence.evidence_type AS evidence_type,
       evidence.value AS value,
       evidence.source AS source
ORDER BY driver.rank;

// 5. Recommendations with owners and actions
MATCH (recommendation:Recommendation)-[:ADDRESSES]->(driver:Driver)
MATCH (recommendation)-[:OWNED_BY]->(owner:Owner)
OPTIONAL MATCH (action:Action)-[:IMPLEMENTS]->(recommendation)
RETURN recommendation.priority AS priority,
       recommendation.name AS recommendation,
       driver.name AS driver,
       owner.name AS owner,
       collect(action.name) AS actions
ORDER BY CASE recommendation.priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END;

// 6. Segments linked to top drivers
MATCH (driver:Driver)-[:CONCENTRATED_IN]->(segment:Segment)
RETURN driver.rank AS rank,
       driver.name AS driver,
       segment.segment_type AS segment_type,
       segment.name AS segment
ORDER BY rank;

// 7. Agent workflow around the investigation
MATCH (agent:Agent)-[:PARTICIPATES_IN]->(observation:Observation {id: 'obs_revenue_decline_qoq'})
RETURN agent.name AS agent,
       agent.role AS role,
       observation.business_question AS business_question
ORDER BY agent.name;

// 8. Report to action traceability
MATCH path = (report:Report {id: 'report_revenue_decline_qoq'})-[:SUMMARIZES]->(observation:Observation)<-[:EXPLAINS]-(driver:Driver)<-[:ADDRESSES]-(recommendation:Recommendation)<-[:IMPLEMENTS]-(action:Action)
RETURN path
LIMIT 100;

// 9. Data lineage for the RCA investigation
MATCH (source:DataSource)-[:PROVIDES_EVIDENCE_FOR]->(observation:Observation {id: 'obs_revenue_decline_qoq'})
RETURN source.name AS source,
       source.system_type AS system_type,
       observation.name AS investigation;

// 10. Demo graph statistics
MATCH (n)
WHERE n.demo_dataset = 'rca-db-synthetic-v1'
WITH count(n) AS nodes
MATCH ()-[r]->()
WHERE startNode(r).demo_dataset = 'rca-db-synthetic-v1'
RETURN nodes, count(r) AS relationships;
