"""
End-to-End Integration Tests for Deep Research and Grafiti
============================================================

This script tests the full integration with:
1. DeepResearch backend (c:\DeepResearch)
2. Grafiti backend (c:\Grafiti)

Run this test after starting both services:
- DeepResearch: cd c:\DeepResearch\backend && python -m uvicorn main:app --port 8001
- Grafiti: cd c:\Grafiti\src && python -m uvicorn main:app --port 8002

Usage:
    python tests/test_integrations_e2e.py
"""

import asyncio
import aiohttp
import json
import sys
import os
from datetime import datetime
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from enum import Enum

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Test configuration
DEEP_RESEARCH_URL = os.getenv("DEEP_RESEARCH_URL", "http://localhost:8001")
GRAFITI_URL = os.getenv("GRAFITI_URL", "http://localhost:8002")

# ANSI colors for output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


def print_header(text: str):
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{text}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}\n")


def print_success(text: str):
    print(f"{Colors.GREEN}✓ {text}{Colors.RESET}")


def print_error(text: str):
    print(f"{Colors.RED}✗ {text}{Colors.RESET}")


def print_warning(text: str):
    print(f"{Colors.YELLOW}⚠ {text}{Colors.RESET}")


def print_info(text: str):
    print(f"{Colors.CYAN}ℹ {text}{Colors.RESET}")


@dataclass
class TestResult:
    """Test result container."""
    name: str
    passed: bool
    message: str
    details: Optional[Dict[str, Any]] = None
    duration_ms: float = 0


class IntegrationTester:
    """End-to-end integration tester."""
    
    def __init__(self):
        self.results: List[TestResult] = []
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=60)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    def add_result(self, result: TestResult):
        """Add a test result."""
        self.results.append(result)
        if result.passed:
            print_success(f"{result.name}: {result.message} ({result.duration_ms:.0f}ms)")
        else:
            print_error(f"{result.name}: {result.message}")
    
    # ========================================================================
    # DEEP RESEARCH TESTS
    # ========================================================================
    
    async def test_deep_research_health(self) -> TestResult:
        """Test DeepResearch health endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(f"{DEEP_RESEARCH_URL}/health") as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                if resp.status == 200:
                    data = await resp.json()
                    return TestResult(
                        name="DeepResearch Health",
                        passed=True,
                        message=f"Service healthy - {data.get('environment', 'unknown')} env",
                        details=data,
                        duration_ms=duration
                    )
                else:
                    return TestResult(
                        name="DeepResearch Health",
                        passed=False,
                        message=f"HTTP {resp.status}",
                        duration_ms=duration
                    )
        except aiohttp.ClientConnectorError:
            return TestResult(
                name="DeepResearch Health",
                passed=False,
                message=f"Cannot connect to {DEEP_RESEARCH_URL} - is the service running?"
            )
        except Exception as e:
            return TestResult(
                name="DeepResearch Health",
                passed=False,
                message=str(e)
            )
    
    async def test_deep_research_root(self) -> TestResult:
        """Test DeepResearch root endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(f"{DEEP_RESEARCH_URL}/") as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                if resp.status == 200:
                    data = await resp.json()
                    return TestResult(
                        name="DeepResearch Root",
                        passed=True,
                        message=f"API v{data.get('version', '?')} - {data.get('name', 'unknown')}",
                        details=data,
                        duration_ms=duration
                    )
                else:
                    return TestResult(
                        name="DeepResearch Root",
                        passed=False,
                        message=f"HTTP {resp.status}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="DeepResearch Root",
                passed=False,
                message=str(e)
            )
    
    async def test_deep_research_query(self, query: str = "What are the top causes of customer churn in SaaS?") -> TestResult:
        """Test DeepResearch research query."""
        start = datetime.now()
        try:
            payload = {
                "query": query,
                "strategy": "parallel",
                "include_sources": True,
                "max_results": 5
            }
            
            async with self.session.post(
                f"{DEEP_RESEARCH_URL}/api/v1/research",
                json=payload
            ) as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                
                if resp.status == 200:
                    data = await resp.json()
                    sources_count = len(data.get('sources', []))
                    confidence = data.get('confidence', 0)
                    report_length = len(data.get('report', ''))
                    
                    return TestResult(
                        name="DeepResearch Query",
                        passed=True,
                        message=f"Got {sources_count} sources, {confidence:.0%} confidence, {report_length} chars",
                        details={
                            "query": query,
                            "sources_count": sources_count,
                            "confidence": confidence,
                            "report_preview": data.get('report', '')[:200] + "...",
                            "agents": data.get('agents', [])
                        },
                        duration_ms=duration
                    )
                else:
                    error_text = await resp.text()
                    return TestResult(
                        name="DeepResearch Query",
                        passed=False,
                        message=f"HTTP {resp.status}: {error_text[:100]}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="DeepResearch Query",
                passed=False,
                message=str(e)
            )
    
    async def test_deep_research_agents(self) -> TestResult:
        """Test DeepResearch agents endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(f"{DEEP_RESEARCH_URL}/api/v1/agents") as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                if resp.status == 200:
                    data = await resp.json()
                    return TestResult(
                        name="DeepResearch Agents",
                        passed=True,
                        message=f"Agents status retrieved",
                        details=data,
                        duration_ms=duration
                    )
                else:
                    return TestResult(
                        name="DeepResearch Agents",
                        passed=False,
                        message=f"HTTP {resp.status}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="DeepResearch Agents",
                passed=False,
                message=str(e)
            )
    
    # ========================================================================
    # GRAFITI TESTS
    # ========================================================================
    
    async def test_grafiti_health(self) -> TestResult:
        """Test Grafiti health endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(f"{GRAFITI_URL}/health") as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                if resp.status == 200:
                    data = await resp.json()
                    neo4j_status = data.get('neo4j', {}).get('status', 'unknown')
                    return TestResult(
                        name="Grafiti Health",
                        passed=True,
                        message=f"Service healthy - Neo4j: {neo4j_status}",
                        details=data,
                        duration_ms=duration
                    )
                else:
                    return TestResult(
                        name="Grafiti Health",
                        passed=False,
                        message=f"HTTP {resp.status}",
                        duration_ms=duration
                    )
        except aiohttp.ClientConnectorError:
            return TestResult(
                name="Grafiti Health",
                passed=False,
                message=f"Cannot connect to {GRAFITI_URL} - is the service running?"
            )
        except Exception as e:
            return TestResult(
                name="Grafiti Health",
                passed=False,
                message=str(e)
            )
    
    async def test_grafiti_root(self) -> TestResult:
        """Test Grafiti root endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(f"{GRAFITI_URL}/") as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                if resp.status == 200:
                    data = await resp.json()
                    return TestResult(
                        name="Grafiti Root",
                        passed=True,
                        message=f"API v{data.get('version', '?')} - {data.get('name', 'unknown')}",
                        details=data,
                        duration_ms=duration
                    )
                else:
                    return TestResult(
                        name="Grafiti Root",
                        passed=False,
                        message=f"HTTP {resp.status}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="Grafiti Root",
                passed=False,
                message=str(e)
            )
    
    async def test_grafiti_search(self, query: str = "revenue decline causes") -> TestResult:
        """Test Grafiti search endpoint."""
        start = datetime.now()
        try:
            payload = {
                "query": query,
                "num_results": 10,
                "include_communities": True
            }
            
            async with self.session.post(
                f"{GRAFITI_URL}/api/v1/search/",
                json=payload
            ) as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                
                if resp.status == 200:
                    data = await resp.json()
                    edges_count = len(data.get('edges', []))
                    entities_count = len(data.get('entities', []))
                    
                    return TestResult(
                        name="Grafiti Search",
                        passed=True,
                        message=f"Found {edges_count} facts, {entities_count} entities",
                        details={
                            "query": query,
                            "edges_count": edges_count,
                            "entities_count": entities_count,
                            "search_time_ms": data.get('search_time_ms', 0),
                            "sample_entities": [e.get('name') for e in data.get('entities', [])[:3]]
                        },
                        duration_ms=duration
                    )
                else:
                    error_text = await resp.text()
                    return TestResult(
                        name="Grafiti Search",
                        passed=False,
                        message=f"HTTP {resp.status}: {error_text[:100]}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="Grafiti Search",
                passed=False,
                message=str(e)
            )
    
    async def test_grafiti_context(self, query: str = "customer churn") -> TestResult:
        """Test Grafiti context endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(
                f"{GRAFITI_URL}/api/v1/search/context",
                params={"query": query, "num_results": 10}
            ) as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                
                if resp.status == 200:
                    data = await resp.json()
                    context_length = len(data.get('context', ''))
                    
                    return TestResult(
                        name="Grafiti Context",
                        passed=True,
                        message=f"Got {context_length} chars of context",
                        details={
                            "query": query,
                            "context_preview": data.get('context', '')[:300] + "..."
                        },
                        duration_ms=duration
                    )
                else:
                    error_text = await resp.text()
                    return TestResult(
                        name="Grafiti Context",
                        passed=False,
                        message=f"HTTP {resp.status}: {error_text[:100]}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="Grafiti Context",
                passed=False,
                message=str(e)
            )
    
    async def test_grafiti_entities(self) -> TestResult:
        """Test Grafiti entities endpoint."""
        start = datetime.now()
        try:
            async with self.session.get(
                f"{GRAFITI_URL}/api/v1/entities/",
                params={"limit": 10}
            ) as resp:
                duration = (datetime.now() - start).total_seconds() * 1000
                
                if resp.status == 200:
                    data = await resp.json()
                    # Handle both list and dict responses
                    if isinstance(data, list):
                        count = len(data)
                        entities = data
                    else:
                        count = len(data.get('entities', data.get('items', [])))
                        entities = data.get('entities', data.get('items', []))
                    
                    return TestResult(
                        name="Grafiti Entities",
                        passed=True,
                        message=f"Retrieved {count} entities",
                        details={
                            "count": count,
                            "sample_names": [e.get('name', e.get('uuid', '?'))[:30] for e in entities[:5]]
                        },
                        duration_ms=duration
                    )
                else:
                    error_text = await resp.text()
                    return TestResult(
                        name="Grafiti Entities",
                        passed=False,
                        message=f"HTTP {resp.status}: {error_text[:100]}",
                        duration_ms=duration
                    )
        except Exception as e:
            return TestResult(
                name="Grafiti Entities",
                passed=False,
                message=str(e)
            )
    
    # ========================================================================
    # CLIENT LIBRARY TESTS
    # ========================================================================
    
    async def test_deep_research_client(self) -> TestResult:
        """Test DeepResearchClient from our integration."""
        start = datetime.now()
        try:
            from src.integrations.deep_research_client import DeepResearchClient
            
            client = DeepResearchClient(base_url=DEEP_RESEARCH_URL)
            
            # Test health check
            is_healthy = await client.health_check()
            
            if is_healthy:
                # Test actual research
                result = await client.research("What causes SaaS customer churn?")
                await client.close()
                
                duration = (datetime.now() - start).total_seconds() * 1000
                
                if result.error:
                    return TestResult(
                        name="DeepResearchClient",
                        passed=False,
                        message=f"Research error: {result.error}",
                        duration_ms=duration
                    )
                
                return TestResult(
                    name="DeepResearchClient",
                    passed=True,
                    message=f"Client works! {len(result.references)} refs, {result.confidence:.0%} conf",
                    details={
                        "answer_preview": result.answer[:200] + "..." if result.answer else "No answer",
                        "references_count": len(result.references),
                        "confidence": result.confidence
                    },
                    duration_ms=duration
                )
            else:
                await client.close()
                duration = (datetime.now() - start).total_seconds() * 1000
                return TestResult(
                    name="DeepResearchClient",
                    passed=False,
                    message="Health check failed - service may be down",
                    duration_ms=duration
                )
                
        except ImportError as e:
            return TestResult(
                name="DeepResearchClient",
                passed=False,
                message=f"Import error: {e}"
            )
        except Exception as e:
            return TestResult(
                name="DeepResearchClient",
                passed=False,
                message=str(e)
            )
    
    async def test_grafiti_client(self) -> TestResult:
        """Test GrafitiClient from our integration."""
        start = datetime.now()
        try:
            from src.integrations.grafiti_client import GrafitiClient
            
            client = GrafitiClient(base_url=GRAFITI_URL)
            
            # Test health check
            is_healthy = await client.health_check()
            
            if is_healthy:
                # Test actual search
                result = await client.search("revenue decline factors")
                await client.close()
                
                duration = (datetime.now() - start).total_seconds() * 1000
                
                if result.error:
                    return TestResult(
                        name="GrafitiClient",
                        passed=False,
                        message=f"Search error: {result.error}",
                        duration_ms=duration
                    )
                
                return TestResult(
                    name="GrafitiClient",
                    passed=True,
                    message=f"Client works! {len(result.entities)} entities, {len(result.facts)} facts",
                    details={
                        "entities_count": len(result.entities),
                        "facts_count": len(result.facts),
                        "answer_preview": result.answer[:200] + "..." if result.answer else "No answer"
                    },
                    duration_ms=duration
                )
            else:
                await client.close()
                duration = (datetime.now() - start).total_seconds() * 1000
                return TestResult(
                    name="GrafitiClient",
                    passed=False,
                    message="Health check failed - service may be down",
                    duration_ms=duration
                )
                
        except ImportError as e:
            return TestResult(
                name="GrafitiClient",
                passed=False,
                message=f"Import error: {e}"
            )
        except Exception as e:
            return TestResult(
                name="GrafitiClient",
                passed=False,
                message=str(e)
            )
    
    # ========================================================================
    # RUN ALL TESTS
    # ========================================================================
    
    async def run_all_tests(self):
        """Run all integration tests."""
        print_header("End-to-End Integration Tests")
        print_info(f"DeepResearch URL: {DEEP_RESEARCH_URL}")
        print_info(f"Grafiti URL: {GRAFITI_URL}")
        
        # DeepResearch tests
        print_header("DeepResearch Backend Tests")
        
        result = await self.test_deep_research_health()
        self.add_result(result)
        
        if result.passed:
            result = await self.test_deep_research_root()
            self.add_result(result)
            
            result = await self.test_deep_research_agents()
            self.add_result(result)
            
            print_info("Running research query (this may take 30-60 seconds)...")
            result = await self.test_deep_research_query()
            self.add_result(result)
        else:
            print_warning("Skipping DeepResearch tests - service not available")
        
        # Grafiti tests
        print_header("Grafiti Backend Tests")
        
        result = await self.test_grafiti_health()
        self.add_result(result)
        
        if result.passed:
            result = await self.test_grafiti_root()
            self.add_result(result)
            
            result = await self.test_grafiti_entities()
            self.add_result(result)
            
            result = await self.test_grafiti_search()
            self.add_result(result)
            
            result = await self.test_grafiti_context()
            self.add_result(result)
        else:
            print_warning("Skipping Grafiti tests - service not available")
        
        # Client library tests
        print_header("Client Library Tests")
        
        result = await self.test_deep_research_client()
        self.add_result(result)
        
        result = await self.test_grafiti_client()
        self.add_result(result)
        
        # Summary
        self.print_summary()
    
    def print_summary(self):
        """Print test summary."""
        print_header("Test Summary")
        
        passed = sum(1 for r in self.results if r.passed)
        failed = sum(1 for r in self.results if not r.passed)
        total = len(self.results)
        
        print(f"\n{Colors.BOLD}Results: {passed}/{total} passed{Colors.RESET}")
        
        if failed > 0:
            print(f"\n{Colors.RED}Failed tests:{Colors.RESET}")
            for r in self.results:
                if not r.passed:
                    print(f"  - {r.name}: {r.message}")
        
        # Service status
        print(f"\n{Colors.BOLD}Service Status:{Colors.RESET}")
        
        dr_healthy = any(r.name == "DeepResearch Health" and r.passed for r in self.results)
        gr_healthy = any(r.name == "Grafiti Health" and r.passed for r in self.results)
        
        if dr_healthy:
            print_success("DeepResearch: Running")
        else:
            print_error("DeepResearch: Not running")
            print_info("  Start with: cd c:\\DeepResearch\\backend && python -m uvicorn main:app --port 8001")
        
        if gr_healthy:
            print_success("Grafiti: Running")
        else:
            print_error("Grafiti: Not running")
            print_info("  Start with: cd c:\\Grafiti\\src && python -m uvicorn main:app --port 8002")
        
        # Exit code
        if failed == 0:
            print(f"\n{Colors.GREEN}{Colors.BOLD}All tests passed! ✓{Colors.RESET}")
            return 0
        else:
            print(f"\n{Colors.RED}{Colors.BOLD}Some tests failed! ✗{Colors.RESET}")
            return 1


async def main():
    """Main entry point."""
    async with IntegrationTester() as tester:
        exit_code = await tester.run_all_tests()
    return exit_code


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
