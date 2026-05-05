"""
Simplified RCA Agent Runner - Uses Databricks SQL
====================================================

This is the simplified entry point that uses your Databricks SQL
for all data queries. No SQL configuration needed!

Run with: streamlit run app_simple.py
"""

import streamlit as st
import asyncio
import json
import os
import time
from datetime import datetime
from typing import Dict, Any, Optional, Callable
import plotly.express as px
import pandas as pd

from dotenv import load_dotenv
load_dotenv()

# Check for simple config, fallback to main config
if not os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING"):
    load_dotenv(".env.simple")

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.agent.databricks_agent_orchestrator import DatabricksAgentOrchestrator, Phase

# ============================================================================
# PAGE CONFIG
# ============================================================================

st.set_page_config(
    page_title="RCA Agent - Databricks SQL",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================================
# CUSTOM CSS
# ============================================================================

st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    .subtitle {
        font-size: 1.2rem;
        color: #666;
        margin-top: 0;
    }
    .config-ok { color: #28a745; font-weight: bold; }
    .config-missing { color: #dc3545; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# SESSION STATE
# ============================================================================

if 'investigation_running' not in st.session_state:
    st.session_state.investigation_running = False
if 'current_phase' not in st.session_state:
    st.session_state.current_phase = None
if 'results' not in st.session_state:
    st.session_state.results = None
if 'history' not in st.session_state:
    st.session_state.history = []

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

PHASE_ICONS = {
    Phase.INITIALIZATION: "🚀",
    Phase.DATA_RETRIEVAL: "📊",
    Phase.HYPOTHESIS_GENERATION: "💡",
    Phase.ANALYSIS: "📈",
    Phase.REPORTING: "📝",
    Phase.COMPLETE: "🎉"
}

def check_configuration() -> Dict[str, bool]:
    """Check which required configs are present."""
    return {
        "AI Foundry": bool(os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")),
        "Databricks Workspace": bool(os.getenv("DATABRICKS_SERVER_HOSTNAME")),
        "Databricks SQL": bool(os.getenv("DATABRICKS_HTTP_PATH")),
        "Databricks Token": bool(os.getenv("DATABRICKS_TOKEN"))
    }

def render_config_status():
    """Render configuration status in sidebar."""
    st.sidebar.markdown("### ⚙️ Configuration Status")
    
    config = check_configuration()
    all_ok = all(config.values())
    
    for name, is_ok in config.items():
        if is_ok:
            st.sidebar.markdown(f"✅ {name}")
        else:
            st.sidebar.markdown(f"❌ {name} - **Missing**")
    
    if all_ok:
        st.sidebar.success("🎉 Ready to run!")
    else:
        st.sidebar.error("⚠️ Please configure missing items in .env")
    
    return all_ok

def render_phase_timeline(current_phase: Optional[Phase], timings: Dict[str, int]):
    """Render investigation phase timeline."""
    phases = [
        Phase.DATA_RETRIEVAL,
        Phase.HYPOTHESIS_GENERATION,
        Phase.ANALYSIS,
        Phase.REPORTING
    ]
    
    cols = st.columns(len(phases))
    
    for i, phase in enumerate(phases):
        with cols[i]:
            icon = PHASE_ICONS.get(phase, "⏳")
            name = phase.value.replace("_", " ").title()
            timing = timings.get(phase.value, 0)
            
            if current_phase and phase.value == current_phase.value:
                st.markdown(f"""
                <div style="text-align: center; padding: 10px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 10px; color: white;">
                    <div style="font-size: 24px;">{icon}</div>
                    <div style="font-size: 12px; font-weight: bold;">{name}</div>
                    <div style="font-size: 10px;">Running...</div>
                </div>
                """, unsafe_allow_html=True)
            elif timing > 0:
                st.markdown(f"""
                <div style="text-align: center; padding: 10px; background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); border-radius: 10px; color: white;">
                    <div style="font-size: 24px;">{icon}</div>
                    <div style="font-size: 12px; font-weight: bold;">{name}</div>
                    <div style="font-size: 10px;">{timing}ms</div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div style="text-align: center; padding: 10px; background: #eee; border-radius: 10px; color: #666;">
                    <div style="font-size: 24px;">{icon}</div>
                    <div style="font-size: 12px; font-weight: bold;">{name}</div>
                    <div style="font-size: 10px;">Pending</div>
                </div>
                """, unsafe_allow_html=True)

def render_results(results: Dict[str, Any]):
    """Render investigation results."""
    if not results:
        return
    
    if results.get("status") == "failed":
        st.error(f"Investigation failed: {results.get('error', 'Unknown error')}")
        return
    
    # Stats row
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Total Time", f"{results.get('total_time_ms', 0) / 1000:.1f}s")
    with col2:
        st.metric("Data Queries", results.get("data_queries", 0))
    with col3:
        st.metric("Phases", len(results.get("phase_timings", {})))
    
    # Report
    st.markdown("---")
    st.markdown("## 📊 Investigation Report")
    
    report = results.get("report", "")
    if report:
        st.markdown(report)
    
    # Data Retrieved
    data_summary = results.get("data_summary", "")
    if data_summary:
        with st.expander("📊 Data Retrieved from Databricks", expanded=False):
            st.markdown(data_summary)

async def run_investigation_async(question: str, progress_container):
    """Run investigation with live updates."""
    
    def on_phase(phase: Phase, message: str):
        st.session_state.current_phase = phase
        with progress_container:
            st.markdown(f"**{PHASE_ICONS.get(phase, '⏳')} {phase.value.replace('_', ' ').title()}**: {message}")
    
    def on_data(source: str, data: str):
        with progress_container:
            with st.expander(f"📊 Data from {source}", expanded=False):
                st.markdown(data[:1000] + "..." if len(data) > 1000 else data)
    
    orchestrator = DatabricksAgentOrchestrator(
        on_phase_update=on_phase,
        on_data_retrieved=on_data
    )
    
    try:
        result = await orchestrator.investigate(question)
        return result
    except Exception as e:
        return {
            "status": "failed",
            "error": str(e)
        }

# ============================================================================
# MAIN APP
# ============================================================================

def main():
    # Header
    st.markdown('<h1 class="main-header">🔍 RCA Agent</h1>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">Root Cause Analysis powered by Azure AI + Databricks SQL</p>', unsafe_allow_html=True)
    
    # Sidebar config check
    is_configured = render_config_status()
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📖 Quick Setup")
    st.sidebar.markdown("""
    1. Copy `.env.simple` to `.env`
    2. Add your **AI Foundry** connection string
    3. Add your **Databricks** workspace & HTTP paths
    4. Run `streamlit run app_simple.py`
    """)
    
    # Main content
    if not is_configured:
        st.warning("⚠️ Please configure the required settings before running investigations.")
        
        st.markdown("### 🔧 Required Configuration")
        st.markdown("""
        You need to provide only **3 things**:
        
        | Setting | Where to Get It |
        |---------|-----------------|
        | `AZURE_AI_PROJECT_CONNECTION_STRING` | Azure AI Foundry → Project → Settings |
        | `DATABRICKS_SERVER_HOSTNAME` | Azure Databricks workspace → Workspace → Settings |
        | `DATABRICKS_HTTP_PATH` | Azure Databricks workspace → Your SQL Warehouse |
        | `DATABRICKS_TOKEN` | Azure Databricks workspace → User Settings → Developer → Access tokens |
        
        Copy `.env.simple` to `.env` and fill in these values.
        """)
        return
    
    # Question input
    st.markdown("### 💬 Ask a Business Question")
    
    examples = [
        "Why did revenue change compared to last period?",
        "Which territories are performing best and why?",
        "What products are driving the most growth?",
        "Show me customer purchasing patterns",
        "Compare performance by product category"
    ]
    
    selected_example = st.selectbox(
        "Select an example or type your own:",
        ["Type your own question..."] + examples
    )
    
    if selected_example == "Type your own question...":
        question = st.text_area(
            "Your question:",
            placeholder="Ask any question about your business data...",
            height=100
        )
    else:
        question = st.text_area(
            "Your question:",
            value=selected_example,
            height=100
        )
    
    # Run button
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        run_button = st.button(
            "🚀 Start Investigation",
            type="primary",
            use_container_width=True,
            disabled=st.session_state.investigation_running or not question
        )
    
    # Run investigation
    if run_button and question:
        st.session_state.investigation_running = True
        st.session_state.current_phase = Phase.INITIALIZATION
        st.session_state.results = None
        
        st.markdown("---")
        st.markdown("### 📊 Investigation Progress")
        
        timeline_container = st.empty()
        with timeline_container:
            render_phase_timeline(st.session_state.current_phase, {})
        
        progress_container = st.container()
        
        with st.spinner("Running investigation using Databricks SQL..."):
            try:
                result = asyncio.run(run_investigation_async(question, progress_container))
                
                st.session_state.results = result
                st.session_state.investigation_running = False
                
                st.session_state.history.append({
                    "question": question,
                    "result": result,
                    "timestamp": datetime.now().isoformat()
                })
                
                with timeline_container:
                    render_phase_timeline(None, result.get("phase_timings", {}))
                
            except Exception as e:
                st.error(f"Investigation failed: {e}")
                st.session_state.investigation_running = False
    
    # Results
    if st.session_state.results:
        st.markdown("---")
        render_results(st.session_state.results)
    
    # History
    if st.session_state.history:
        st.markdown("---")
        with st.expander("📜 Investigation History", expanded=False):
            for item in reversed(st.session_state.history[-5:]):
                st.markdown(f"**Q:** {item['question'][:80]}...")
                st.markdown(f"**Time:** {item['timestamp'][:19]}")
                st.markdown("---")


if __name__ == "__main__":
    main()
