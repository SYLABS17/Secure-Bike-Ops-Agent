#!/usr/bin/env python3
"""
Validate Manually Created Agents in Azure AI Foundry
====================================================

This script validates that all required agents have been created
in Azure AI Foundry and tests basic connectivity.

Usage:
    python validate_agents.py
    python validate_agents.py --verbose
    python validate_agents.py --test-agent orchestrator
"""

import os
import sys
import json
import asyncio
import argparse
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

from dotenv import load_dotenv
load_dotenv()

# Check for required packages
try:
    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import MessageRole, RunStatus
    from azure.identity import DefaultAzureCredential
except ImportError:
    print("❌ Missing required packages. Run: pip install azure-ai-projects azure-identity")
    sys.exit(1)


class ValidationStatus(Enum):
    PASSED = "✅ PASSED"
    FAILED = "❌ FAILED"
    WARNING = "⚠️ WARNING"
    SKIPPED = "⏭️ SKIPPED"


@dataclass
class AgentConfig:
    """Configuration for an expected agent."""
    name: str
    role: str
    description: str
    env_var: str  # Environment variable holding agent ID
    required: bool = True


@dataclass
class ValidationResult:
    """Result of a validation check."""
    check_name: str
    status: ValidationStatus
    message: str
    details: Optional[Dict[str, Any]] = None


# Expected agents configuration
EXPECTED_AGENTS = [
    AgentConfig(
        name="RCA Orchestrator",
        role="orchestrator",
        description="Coordinates all other agents, routes tasks, synthesizes results",
        env_var="AGENT_ORCHESTRATOR_ID",
        required=True
    ),
    AgentConfig(
        name="Data Retrieval Agent",
        role="data_retrieval",
        description="Queries Fabric Data Agent for business data",
        env_var="AGENT_DATA_RETRIEVAL_ID",
        required=True
    ),
    AgentConfig(
        name="Hypothesis Generator",
        role="hypothesis_generator",
        description="Generates testable hypotheses for investigation",
        env_var="AGENT_HYPOTHESIS_ID",
        required=True
    ),
    AgentConfig(
        name="RCA Analyst",
        role="rca_analyst",
        description="Performs statistical analysis (Pareto, contribution, anomaly)",
        env_var="AGENT_RCA_ANALYST_ID",
        required=True
    ),
    AgentConfig(
        name="Validator",
        role="validator",
        description="Validates findings for quality and accuracy",
        env_var="AGENT_VALIDATOR_ID",
        required=False  # Optional for MVP
    ),
    AgentConfig(
        name="Insight Synthesizer",
        role="insight_synthesizer",
        description="Connects dots and generates strategic insights",
        env_var="AGENT_INSIGHT_SYNTHESIZER_ID",
        required=False  # Optional for MVP
    ),
    AgentConfig(
        name="Report Generator",
        role="report_generator",
        description="Creates executive summaries and recommendations",
        env_var="AGENT_REPORT_GENERATOR_ID",
        required=True
    ),
]


class AgentValidator:
    """Validates Azure AI Foundry agent setup."""
    
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.results: List[ValidationResult] = []
        self.client: Optional[AIProjectClient] = None
        self.agents_found: Dict[str, Any] = {}
        
    def log(self, message: str):
        """Print if verbose mode is enabled."""
        if self.verbose:
            print(f"   {message}")
    
    def add_result(self, check_name: str, status: ValidationStatus, message: str, details: Dict = None):
        """Add a validation result."""
        result = ValidationResult(check_name, status, message, details)
        self.results.append(result)
        
        # Print immediately
        print(f"{status.value} {check_name}: {message}")
        if details and self.verbose:
            for key, value in details.items():
                print(f"      {key}: {value}")
    
    def validate_environment(self) -> bool:
        """Validate required environment variables."""
        print("\n" + "=" * 60)
        print("1. ENVIRONMENT VALIDATION")
        print("=" * 60 + "\n")
        
        # Check connection string
        conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
        if not conn_str:
            self.add_result(
                "Connection String",
                ValidationStatus.FAILED,
                "AZURE_AI_PROJECT_CONNECTION_STRING not set"
            )
            return False
        
        # Parse connection string
        try:
            parts = conn_str.split(";")
            if len(parts) >= 4:
                self.add_result(
                    "Connection String",
                    ValidationStatus.PASSED,
                    f"Found valid connection string",
                    {"endpoint": parts[0][:50] + "...", "parts": len(parts)}
                )
            else:
                self.add_result(
                    "Connection String",
                    ValidationStatus.WARNING,
                    "Connection string format may be incorrect"
                )
        except Exception as e:
            self.add_result(
                "Connection String",
                ValidationStatus.WARNING,
                f"Could not parse connection string: {e}"
            )
        
        # Check agent IDs
        missing_required = []
        missing_optional = []
        found_agents = []
        
        for agent_config in EXPECTED_AGENTS:
            agent_id = os.getenv(agent_config.env_var)
            if agent_id:
                found_agents.append(agent_config.name)
                self.agents_found[agent_config.role] = {
                    "id": agent_id,
                    "config": agent_config
                }
            elif agent_config.required:
                missing_required.append(f"{agent_config.env_var} ({agent_config.name})")
            else:
                missing_optional.append(f"{agent_config.env_var} ({agent_config.name})")
        
        if found_agents:
            self.add_result(
                "Agent IDs",
                ValidationStatus.PASSED,
                f"Found {len(found_agents)} agent IDs configured",
                {"agents": ", ".join(found_agents)}
            )
        
        if missing_required:
            self.add_result(
                "Required Agent IDs",
                ValidationStatus.FAILED,
                f"Missing {len(missing_required)} required agent IDs",
                {"missing": ", ".join(missing_required)}
            )
            return False
        
        if missing_optional:
            self.add_result(
                "Optional Agent IDs",
                ValidationStatus.WARNING,
                f"{len(missing_optional)} optional agents not configured",
                {"missing": ", ".join(missing_optional)}
            )
        
        return True
    
    def validate_connection(self) -> bool:
        """Validate connection to Azure AI Foundry."""
        print("\n" + "=" * 60)
        print("2. CONNECTION VALIDATION")
        print("=" * 60 + "\n")
        
        try:
            conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
            credential = DefaultAzureCredential()
            
            self.client = AIProjectClient.from_connection_string(
                conn_str=conn_str,
                credential=credential
            )
            
            self.add_result(
                "AI Foundry Connection",
                ValidationStatus.PASSED,
                "Successfully connected to Azure AI Foundry"
            )
            return True
            
        except Exception as e:
            self.add_result(
                "AI Foundry Connection",
                ValidationStatus.FAILED,
                f"Failed to connect: {str(e)[:100]}"
            )
            return False
    
    def validate_agents(self) -> bool:
        """Validate each agent exists and is accessible."""
        print("\n" + "=" * 60)
        print("3. AGENT VALIDATION")
        print("=" * 60 + "\n")
        
        if not self.client:
            self.add_result(
                "Agent Validation",
                ValidationStatus.SKIPPED,
                "Skipped - no connection"
            )
            return False
        
        all_valid = True
        
        for role, agent_info in self.agents_found.items():
            agent_id = agent_info["id"]
            config = agent_info["config"]
            
            try:
                # Try to get agent details
                agent = self.client.agents.get_agent(agent_id)
                
                self.add_result(
                    f"Agent: {config.name}",
                    ValidationStatus.PASSED,
                    f"Found agent '{agent.name}'",
                    {
                        "id": agent_id[:20] + "...",
                        "model": getattr(agent, 'model', 'N/A'),
                        "created": str(getattr(agent, 'created_at', 'N/A'))[:19]
                    }
                )
                
                # Store agent details for later use
                agent_info["agent"] = agent
                
            except Exception as e:
                error_msg = str(e)
                if "not found" in error_msg.lower():
                    self.add_result(
                        f"Agent: {config.name}",
                        ValidationStatus.FAILED,
                        f"Agent ID not found in AI Foundry",
                        {"id": agent_id[:20] + "...", "error": error_msg[:50]}
                    )
                else:
                    self.add_result(
                        f"Agent: {config.name}",
                        ValidationStatus.FAILED,
                        f"Error accessing agent: {error_msg[:50]}"
                    )
                all_valid = False
        
        return all_valid
    
    def test_agent(self, role: str, test_message: str = None) -> bool:
        """Test a specific agent with a simple message."""
        print("\n" + "=" * 60)
        print(f"4. AGENT TEST: {role.upper()}")
        print("=" * 60 + "\n")
        
        if role not in self.agents_found:
            self.add_result(
                f"Test {role}",
                ValidationStatus.FAILED,
                f"Agent '{role}' not configured"
            )
            return False
        
        agent_info = self.agents_found[role]
        agent_id = agent_info["id"]
        
        # Default test messages per role
        default_messages = {
            "orchestrator": "List the specialist agents you can coordinate.",
            "data_retrieval": "What data sources can you query?",
            "hypothesis_generator": "What categories of hypotheses do you generate?",
            "rca_analyst": "What statistical methods can you apply?",
            "validator": "What quality checks do you perform?",
            "insight_synthesizer": "How do you synthesize insights?",
            "report_generator": "What sections does your report include?"
        }
        
        test_message = test_message or default_messages.get(role, "Hello, please confirm you are operational.")
        
        try:
            # Create thread
            thread = self.client.agents.create_thread()
            self.log(f"Created thread: {thread.id[:20]}...")
            
            # Send message
            self.client.agents.create_message(
                thread_id=thread.id,
                role=MessageRole.USER,
                content=test_message
            )
            self.log(f"Sent message: '{test_message[:50]}...'")
            
            # Run agent
            run = self.client.agents.create_run(
                thread_id=thread.id,
                agent_id=agent_id
            )
            self.log(f"Started run: {run.id[:20]}...")
            
            # Wait for completion (with timeout)
            max_wait = 60  # seconds
            start_time = datetime.now()
            
            while run.status in [RunStatus.QUEUED, RunStatus.IN_PROGRESS]:
                elapsed = (datetime.now() - start_time).seconds
                if elapsed > max_wait:
                    self.add_result(
                        f"Test {role}",
                        ValidationStatus.WARNING,
                        f"Agent timed out after {max_wait}s"
                    )
                    self.client.agents.delete_thread(thread.id)
                    return False
                
                import time
                time.sleep(1)
                run = self.client.agents.get_run(thread_id=thread.id, run_id=run.id)
                self.log(f"Status: {run.status} ({elapsed}s)")
            
            # Check result
            if run.status == RunStatus.COMPLETED:
                messages = self.client.agents.list_messages(thread_id=thread.id)
                assistant_messages = [m for m in messages.data if m.role == MessageRole.ASSISTANT]
                
                if assistant_messages:
                    response = assistant_messages[0].content[0].text.value
                    response_preview = response[:200] + "..." if len(response) > 200 else response
                    
                    self.add_result(
                        f"Test {role}",
                        ValidationStatus.PASSED,
                        f"Agent responded successfully",
                        {"response_length": len(response), "preview": response_preview}
                    )
                    
                    # Cleanup
                    self.client.agents.delete_thread(thread.id)
                    return True
            
            self.add_result(
                f"Test {role}",
                ValidationStatus.FAILED,
                f"Run ended with status: {run.status}"
            )
            self.client.agents.delete_thread(thread.id)
            return False
            
        except Exception as e:
            self.add_result(
                f"Test {role}",
                ValidationStatus.FAILED,
                f"Error: {str(e)[:100]}"
            )
            return False
    
    def generate_config_template(self):
        """Generate a .env template with agent IDs."""
        print("\n" + "=" * 60)
        print("CONFIGURATION TEMPLATE")
        print("=" * 60 + "\n")
        
        print("Add these to your .env file:")
        print("-" * 40)
        print("""
# Azure AI Foundry Connection
AZURE_AI_PROJECT_CONNECTION_STRING=<your-connection-string>

# Agent IDs (copy from AI Foundry portal)
# Go to: AI Foundry → Your Project → Agents → Click each agent → Copy ID

AGENT_ORCHESTRATOR_ID=<orchestrator-agent-id>
AGENT_DATA_RETRIEVAL_ID=<data-retrieval-agent-id>
AGENT_HYPOTHESIS_ID=<hypothesis-generator-agent-id>
AGENT_RCA_ANALYST_ID=<rca-analyst-agent-id>
AGENT_VALIDATOR_ID=<validator-agent-id>
AGENT_INSIGHT_SYNTHESIZER_ID=<insight-synthesizer-agent-id>
AGENT_REPORT_GENERATOR_ID=<report-generator-agent-id>

# Fabric Configuration
FABRIC_SQL_ENDPOINT=<your-workspace>.datawarehouse.fabric.microsoft.com
FABRIC_DATABASE_NAME=<your-lakehouse-name>
FABRIC_TENANT_ID=<your-tenant-id>
FABRIC_CLIENT_ID=<your-service-principal-client-id>
FABRIC_CLIENT_SECRET=<your-service-principal-secret>
FABRIC_TABLE_PREFIX=adventureworks_
""")
    
    def print_summary(self):
        """Print validation summary."""
        print("\n" + "=" * 60)
        print("VALIDATION SUMMARY")
        print("=" * 60 + "\n")
        
        passed = sum(1 for r in self.results if r.status == ValidationStatus.PASSED)
        failed = sum(1 for r in self.results if r.status == ValidationStatus.FAILED)
        warnings = sum(1 for r in self.results if r.status == ValidationStatus.WARNING)
        
        print(f"   ✅ Passed:   {passed}")
        print(f"   ❌ Failed:   {failed}")
        print(f"   ⚠️  Warnings: {warnings}")
        print()
        
        if failed == 0:
            print("🎉 All validations passed! Your agents are ready.")
        else:
            print("❌ Some validations failed. Please fix the issues above.")
            self.generate_config_template()
        
        return failed == 0


def main():
    parser = argparse.ArgumentParser(
        description="Validate Azure AI Foundry agent setup",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed output"
    )
    
    parser.add_argument(
        "--test-agent", "-t",
        choices=["orchestrator", "data_retrieval", "hypothesis_generator", 
                 "rca_analyst", "validator", "insight_synthesizer", "report_generator"],
        help="Test a specific agent"
    )
    
    parser.add_argument(
        "--test-all",
        action="store_true",
        help="Test all configured agents"
    )
    
    parser.add_argument(
        "--show-template",
        action="store_true",
        help="Show .env template"
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("🔍 Multi-Agent RCA System - Validation")
    print("=" * 60)
    
    if args.show_template:
        validator = AgentValidator()
        validator.generate_config_template()
        return
    
    validator = AgentValidator(verbose=args.verbose)
    
    # Run validations
    if not validator.validate_environment():
        validator.print_summary()
        sys.exit(1)
    
    if not validator.validate_connection():
        validator.print_summary()
        sys.exit(1)
    
    if not validator.validate_agents():
        validator.print_summary()
        sys.exit(1)
    
    # Test specific agent or all
    if args.test_agent:
        validator.test_agent(args.test_agent)
    elif args.test_all:
        for role in validator.agents_found.keys():
            validator.test_agent(role)
    
    # Print summary
    success = validator.print_summary()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
