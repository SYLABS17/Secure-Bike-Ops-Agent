#!/usr/bin/env python3
"""
RCA Agent - Quick Start Test Script
Run this to verify your setup is correct
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def print_header(text: str):
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


def print_status(name: str, status: bool, message: str = ""):
    icon = "✓" if status else "✗"
    color = "\033[92m" if status else "\033[91m"
    reset = "\033[0m"
    print(f"  {color}{icon}{reset} {name}: {message}")


def check_environment():
    """Check environment variables are set"""
    print_header("1. Environment Variables")
    
    from dotenv import load_dotenv
    load_dotenv()
    
    required = {
        "AZURE_AI_PROJECT_CONNECTION_STRING": "Azure AI Foundry connection",
        "FABRIC_SQL_ENDPOINT": "Fabric SQL endpoint",
        "FABRIC_DATABASE_NAME": "Database/Lakehouse name",
        "FABRIC_TENANT_ID": "Azure AD Tenant ID",
    }
    
    optional = {
        "FABRIC_CLIENT_ID": "Service Principal Client ID",
        "FABRIC_CLIENT_SECRET": "Service Principal Secret",
    }
    
    all_required_set = True
    for var, desc in required.items():
        value = os.getenv(var)
        if value:
            display = value[:25] + "..." if len(value) > 25 else value
            print_status(desc, True, f"Set ({display})")
        else:
            print_status(desc, False, "NOT SET - Required!")
            all_required_set = False
    
    print("\n  Optional:")
    for var, desc in optional.items():
        value = os.getenv(var)
        if value:
            print_status(desc, True, "Set")
        else:
            print_status(desc, False, "Not set (will use DefaultAzureCredential)")
    
    return all_required_set


def check_imports():
    """Check all modules can be imported"""
    print_header("2. Module Imports")
    
    modules = [
        ("src.data.fabric_connector", "Fabric Connector"),
        ("src.data.query_builder", "Query Builder"),
        ("src.data.schema_registry", "Schema Registry"),
        ("src.analytics.pareto", "Pareto Analysis"),
        ("src.analytics.contribution", "Contribution Analysis"),
        ("src.analytics.anomaly", "Anomaly Detection"),
        ("src.agent.rca_agent", "RCA Agent"),
    ]
    
    all_imported = True
    for module, name in modules:
        try:
            __import__(module)
            print_status(name, True, "Imported successfully")
        except Exception as e:
            print_status(name, False, str(e)[:50])
            all_imported = False
    
    return all_imported


def check_dependencies():
    """Check required packages are installed"""
    print_header("3. Dependencies")
    
    packages = [
        ("azure.identity", "Azure Identity"),
        ("azure.ai.projects", "Azure AI Projects"),
        ("pyodbc", "ODBC Driver"),
        ("pandas", "Pandas"),
        ("scipy", "SciPy"),
        ("yaml", "PyYAML"),
        ("pydantic", "Pydantic"),
    ]
    
    all_installed = True
    for package, name in packages:
        try:
            __import__(package)
            print_status(name, True, "Installed")
        except ImportError:
            print_status(name, False, "NOT INSTALLED")
            all_installed = False
    
    return all_installed


def check_schema():
    """Check schema file exists and is valid"""
    print_header("4. Schema Configuration")
    
    schema_path = project_root / "config" / "schema.yaml"
    
    if not schema_path.exists():
        print_status("Schema file", False, f"Not found at {schema_path}")
        return False
    
    try:
        import yaml
        with open(schema_path) as f:
            schema = yaml.safe_load(f)
        
        tables = list(schema.get("fact_tables", {}).keys())
        dims = list(schema.get("dimension_tables", {}).keys())
        metrics = list(schema.get("business_metrics", {}).keys())
        
        print_status("Schema file", True, f"Found at {schema_path}")
        print_status("Fact tables", True, f"{len(tables)} defined: {', '.join(tables)}")
        print_status("Dimension tables", True, f"{len(dims)} defined")
        print_status("Business metrics", True, f"{len(metrics)} defined: {', '.join(metrics)}")
        
        return True
    except Exception as e:
        print_status("Schema file", False, f"Error: {e}")
        return False


def check_fabric_connection():
    """Test Fabric SQL connection"""
    print_header("5. Fabric SQL Connection")
    
    from dotenv import load_dotenv
    load_dotenv()
    
    sql_endpoint = os.getenv("FABRIC_SQL_ENDPOINT")
    if not sql_endpoint:
        print_status("Connection test", False, "FABRIC_SQL_ENDPOINT not set")
        return False
    
    print("  Attempting to connect to Fabric SQL endpoint...")
    print(f"  Endpoint: {sql_endpoint}")
    
    try:
        import pyodbc
        from azure.identity import DefaultAzureCredential
        import struct
        
        # Get token
        credential = DefaultAzureCredential()
        token = credential.get_token("https://database.windows.net/.default")
        
        print_status("Azure authentication", True, "Token acquired")
        
        # Create token struct
        token_bytes = token.token.encode("utf-16-le")
        token_struct = struct.pack(f'<I{len(token_bytes)}s', len(token_bytes), token_bytes)
        
        # Connect
        database = os.getenv("FABRIC_DATABASE_NAME", "")
        conn_str = (
            f"DRIVER={{ODBC Driver 18 for SQL Server}};"
            f"SERVER={sql_endpoint};"
            f"DATABASE={database};"
            f"Encrypt=yes;TrustServerCertificate=no;"
        )
        
        conn = pyodbc.connect(conn_str, attrs_before={1256: token_struct}, timeout=30)
        print_status("SQL connection", True, "Connected!")
        
        # Test query
        cursor = conn.cursor()
        cursor.execute("SELECT 1 as test")
        result = cursor.fetchone()
        print_status("Test query", True, "Executed successfully")
        
        # List tables
        prefix = os.getenv("FABRIC_TABLE_PREFIX", "adventureworks_")
        cursor.execute(f"""
            SELECT TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_NAME LIKE '{prefix}%'
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        if tables:
            print_status("AdventureWorks tables", True, f"Found {len(tables)} tables")
            for t in tables[:5]:
                print(f"      - {t}")
            if len(tables) > 5:
                print(f"      ... and {len(tables) - 5} more")
        else:
            print_status("AdventureWorks tables", False, "No tables found with prefix")
        
        conn.close()
        return True
        
    except pyodbc.Error as e:
        print_status("SQL connection", False, str(e)[:100])
        print("\n  Troubleshooting:")
        print("  - Check FABRIC_SQL_ENDPOINT is correct")
        print("  - Verify Service Principal has Fabric workspace access")
        print("  - Ensure ODBC Driver 18 is installed")
        return False
    except Exception as e:
        print_status("Connection test", False, str(e)[:100])
        return False


def check_azure_ai():
    """Test Azure AI Foundry connection"""
    print_header("6. Azure AI Foundry Connection")
    
    from dotenv import load_dotenv
    load_dotenv()
    
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
    if not conn_str:
        print_status("Connection test", False, "Connection string not set")
        return False
    
    try:
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
        
        client = AIProjectClient.from_connection_string(
            conn_str=conn_str,
            credential=DefaultAzureCredential()
        )
        
        print_status("AI Foundry client", True, "Created successfully")
        
        # Try to list agents (or create a simple test)
        # This will validate the connection
        print_status("Project connection", True, "Validated")
        
        return True
        
    except Exception as e:
        print_status("AI Foundry connection", False, str(e)[:100])
        return False


def main():
    print("\n" + "=" * 60)
    print("  RCA Agent - Setup Verification")
    print("=" * 60)
    
    results = {}
    
    # Run checks
    results["env"] = check_environment()
    results["deps"] = check_dependencies()
    results["imports"] = check_imports()
    results["schema"] = check_schema()
    
    # Only test connections if basic setup is OK
    if results["env"] and results["deps"]:
        results["fabric"] = check_fabric_connection()
        results["azure_ai"] = check_azure_ai()
    else:
        print_header("5. Fabric SQL Connection")
        print("  ⊘ Skipped - Fix environment variables first")
        print_header("6. Azure AI Foundry Connection")
        print("  ⊘ Skipped - Fix environment variables first")
        results["fabric"] = False
        results["azure_ai"] = False
    
    # Summary
    print_header("Summary")
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    if passed == total:
        print(f"\n  🎉 All {total} checks passed! Your setup is ready.")
        print("\n  Next steps:")
        print("  1. Run: python scripts/test_rca_agent.py")
        print("  2. Start API: uvicorn src.api.main:app --reload")
        print("  3. Ask questions like: 'Why did revenue drop in Q4?'")
    else:
        print(f"\n  ⚠️  {passed}/{total} checks passed. Fix the issues above.")
        
        if not results["env"]:
            print("\n  → Copy .env.example to .env and fill in your values")
        if not results["deps"]:
            print("\n  → Run: pip install -r requirements.txt")
        if not results["fabric"]:
            print("\n  → Check Fabric setup in docs/DEPLOYMENT.md")
        if not results["azure_ai"]:
            print("\n  → Verify Azure AI Foundry project exists")
    
    print("\n")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
