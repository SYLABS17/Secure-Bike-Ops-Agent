#!/usr/bin/env python3
"""
Multi-Agent RCA System - Main Entry Point
Run this script to start an RCA investigation
"""

import asyncio
import argparse
import json
import logging
import os
import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv()

from src.agent.orchestrator import MultiAgentOrchestrator
from src.tools.sql_query_tool import execute_sql_query, get_table_schema, list_available_tables
from src.tools.analysis_tool import analyze_pareto, analyze_contribution, detect_anomalies
from src.tools.fabric_data_agent_tool import query_fabric_data_agent


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def setup_tool_handlers():
    """Set up all tool handler functions."""
    return {
        # SQL Query Tools
        "execute_sql_query": execute_sql_query,
        "get_table_schema": get_table_schema,
        "list_available_tables": list_available_tables,
        
        # Analysis Tools
        "analyze_pareto": analyze_pareto,
        "analyze_contribution": analyze_contribution,
        "detect_anomalies": detect_anomalies,
        
        # Fabric Data Agent (if configured)
        "query_fabric_data_agent": query_fabric_data_agent,
    }


async def run_investigation(
    question: str,
    metric: str = None,
    baseline_period: str = None,
    comparison_period: str = None,
    verbose: bool = True,
    output_file: str = None
):
    """
    Run a full RCA investigation.
    
    Args:
        question: Business question to investigate
        metric: Primary metric (optional)
        baseline_period: Baseline period (optional)
        comparison_period: Comparison period (optional)
        verbose: Show progress
        output_file: Save results to file (optional)
    """
    # Get connection string
    connection_string = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
    
    if not connection_string:
        print("❌ Error: AZURE_AI_PROJECT_CONNECTION_STRING not set")
        print("   Please set this in your .env file")
        return None
    
    # Create orchestrator
    orchestrator = MultiAgentOrchestrator(
        project_connection_string=connection_string,
        enable_observability=True
    )
    
    # Register tool handlers
    tool_handlers = setup_tool_handlers()
    for name, handler in tool_handlers.items():
        orchestrator.register_tool_handler(name, handler)
    
    try:
        # Run investigation
        result = await orchestrator.investigate(
            question=question,
            metric=metric,
            baseline_period=baseline_period,
            comparison_period=comparison_period,
            verbose=verbose
        )
        
        # Save to file if requested
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            print(f"\n📄 Results saved to: {output_file}")
        
        # Print report
        if result.get("status") == "completed":
            print("\n" + "=" * 60)
            print("📊 INVESTIGATION REPORT")
            print("=" * 60)
            print(result.get("report", "No report generated"))
            
            if result.get("insights"):
                print("\n" + "-" * 60)
                print("💡 KEY INSIGHTS")
                print("-" * 60)
                print(result.get("insights"))
        else:
            print(f"\n❌ Investigation failed: {result.get('error', 'Unknown error')}")
        
        # Print metrics
        metrics = orchestrator.get_metrics_summary()
        print("\n" + "-" * 60)
        print("📈 PERFORMANCE METRICS")
        print("-" * 60)
        print(f"   Total Duration: {result.get('metadata', {}).get('total_duration_ms', 0)}ms")
        print(f"   Hypotheses Generated: {result.get('metadata', {}).get('hypotheses_generated', 0)}")
        print(f"   Analyses Performed: {result.get('metadata', {}).get('analyses_performed', 0)}")
        
        return result
        
    finally:
        orchestrator.cleanup()


async def interactive_mode():
    """Run in interactive mode - ask questions continuously."""
    print("\n" + "=" * 60)
    print("🔍 Multi-Agent RCA System - Interactive Mode")
    print("=" * 60)
    print("\nType your business questions and I'll investigate them.")
    print("Commands: 'quit' to exit, 'help' for examples\n")
    
    # Get connection string
    connection_string = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
    
    if not connection_string:
        print("❌ Error: AZURE_AI_PROJECT_CONNECTION_STRING not set")
        return
    
    # Create orchestrator once
    orchestrator = MultiAgentOrchestrator(
        project_connection_string=connection_string,
        enable_observability=True
    )
    
    # Register tools
    tool_handlers = setup_tool_handlers()
    for name, handler in tool_handlers.items():
        orchestrator.register_tool_handler(name, handler)
    
    example_questions = [
        "Which territories drive the most revenue?",
        "What products are underperforming?",
        "Why might sales have dropped last quarter?",
        "Compare revenue by product category",
        "Which customers have unusual purchasing patterns?"
    ]
    
    try:
        while True:
            try:
                question = input("\n🔍 Your question: ").strip()
                
                if not question:
                    continue
                    
                if question.lower() == 'quit':
                    print("\nGoodbye! 👋")
                    break
                    
                if question.lower() == 'help':
                    print("\n📚 Example questions you can ask:")
                    for i, q in enumerate(example_questions, 1):
                        print(f"   {i}. {q}")
                    continue
                
                # Run investigation
                result = await orchestrator.investigate(
                    question=question,
                    verbose=True
                )
                
                if result.get("status") == "completed":
                    print("\n" + "=" * 60)
                    print("📊 REPORT")
                    print("=" * 60)
                    print(result.get("report", ""))
                    
            except KeyboardInterrupt:
                print("\n\nInterrupted. Type 'quit' to exit.")
                continue
                
    finally:
        orchestrator.cleanup()


def main():
    """Main entry point with argument parsing."""
    parser = argparse.ArgumentParser(
        description="Multi-Agent Root Cause Analysis System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run a single investigation
  python run_multi_agent.py "Why did revenue drop last quarter?"
  
  # With time periods
  python run_multi_agent.py "Compare Q3 vs Q4 sales" --baseline "2024-07-01:2024-09-30" --comparison "2024-10-01:2024-12-31"
  
  # Interactive mode
  python run_multi_agent.py --interactive
  
  # Save results to file
  python run_multi_agent.py "Analyze product performance" --output results.json
        """
    )
    
    parser.add_argument(
        "question",
        nargs="?",
        help="Business question to investigate"
    )
    
    parser.add_argument(
        "--metric",
        "-m",
        help="Primary metric to analyze (e.g., revenue, orders)"
    )
    
    parser.add_argument(
        "--baseline",
        "-b",
        help="Baseline period (e.g., '2024-01-01:2024-03-31' or 'Q1 2024')"
    )
    
    parser.add_argument(
        "--comparison",
        "-c",
        help="Comparison period"
    )
    
    parser.add_argument(
        "--output",
        "-o",
        help="Output file for results (JSON)"
    )
    
    parser.add_argument(
        "--interactive",
        "-i",
        action="store_true",
        help="Run in interactive mode"
    )
    
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Suppress progress output"
    )
    
    parser.add_argument(
        "--debug",
        "-d",
        action="store_true",
        help="Enable debug logging"
    )
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Run appropriate mode
    if args.interactive:
        asyncio.run(interactive_mode())
    elif args.question:
        result = asyncio.run(run_investigation(
            question=args.question,
            metric=args.metric,
            baseline_period=args.baseline,
            comparison_period=args.comparison,
            verbose=not args.quiet,
            output_file=args.output
        ))
        
        # Exit with appropriate code
        if result and result.get("status") == "completed":
            sys.exit(0)
        else:
            sys.exit(1)
    else:
        # No arguments - show help
        parser.print_help()
        print("\n💡 Quick start:")
        print('   python run_multi_agent.py "Why did revenue drop last quarter?"')
        print('   python run_multi_agent.py --interactive')


if __name__ == "__main__":
    main()
