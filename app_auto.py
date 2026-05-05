"""
Auto-Discovery RCA App
======================

Streamlit app that auto-discovers all configuration from your
Azure AI Foundry project. Just provide the connection string!

Run with: streamlit run app_auto.py
"""

import streamlit as st
import asyncio
import os
from datetime import datetime
from typing import Dict, Any, Optional
import plotly.express as px
import pandas as pd

from dotenv import load_dotenv
load_dotenv()

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.agent.auto_discovery_orchestrator import (
    AutoDiscoveryOrchestrator,
    ConfigDiscovery,
    Phase,
    discover_config
)

# ============================================================================
# PAGE CONFIG
# ============================================================================

st.set_page_config(
    page_title="RCA Multi-Agent System",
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
    }
    .subtitle {
        font-size: 1.2rem;
        color: #666;
    }
    .agent-card {
        background: #f8f9fa;
        border-radius: 10px;
        padding: 10px;
        margin: 5px 0;
        border-left: 4px solid #667eea;
    }
    .phase-active {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 10px;
        border-radius: 10px;
        text-align: center;
    }
    .phase-complete {
        background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
        color: white;
        padding: 10px;
        border-radius: 10px;
        text-align: center;
    }
    .phase-pending {
        background: #eee;
        color: #666;
        padding: 10px;
        border-radius: 10px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# SESSION STATE
# ============================================================================

if 'config_discovered' not in st.session_state:
    st.session_state.config_discovered = False
if 'discovered_config' not in st.session_state:
    st.session_state.discovered_config = None
if 'investigation_running' not in st.session_state:
    st.session_state.investigation_running = False
if 'current_phase' not in st.session_state:
    st.session_state.current_phase = None
if 'results' not in st.session_state:
    st.session_state.results = None
if 'history' not in st.session_state:
    st.session_state.history = []

# ============================================================================
# CONSTANTS
# ============================================================================

PHASE_ICONS = {
    Phase.INITIALIZATION: "🚀",
    Phase.DATA_RETRIEVAL: "📊",
    Phase.HYPOTHESIS_GENERATION: "💡",
    Phase.ANALYSIS: "📈",
    Phase.VALIDATION: "✅",
    Phase.SYNTHESIS: "🔮",
    Phase.REPORTING: "📝",
    Phase.COMPLETE: "🎉"
}

AGENT_ICONS = {
    "orchestrator": "🎯",
    "data_retrieval": "📊",
    "hypothesis_generator": "💡",
    "rca_analyst": "📈",
    "validator": "✅",
    "insight_synthesizer": "🔮",
    "report_generator": "📝"
}

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def discover_configuration(create_missing: bool = False):
    """Discover configuration from AI Foundry."""
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING", "")
    if not conn_str:
        return None
    
    try:
        config = discover_config(conn_str, create_missing=create_missing)
        return config
    except Exception as e:
        st.error(f"Discovery failed: {e}")
        return None

def render_discovered_config(config):
    """Render discovered configuration in sidebar."""
    st.sidebar.markdown("### 📋 Discovered Configuration")
    
    # Project info
    st.sidebar.markdown(f"**Project:** {config.project_name}")
    st.sidebar.markdown(f"**Region:** {config.region}")
    
    # Agents
    st.sidebar.markdown("---")
    st.sidebar.markdown(f"### 🤖 Agents ({len(config.agents)})")
    
    # List all expected agents and their status
    expected_agents = ["orchestrator", "data_retrieval", "hypothesis_generator", "rca_analyst", "validator", "insight_synthesizer", "report_generator"]
    
    for role in expected_agents:
        icon = AGENT_ICONS.get(role, "🤖")
        if role in config.agents:
            st.sidebar.success(f"{icon} {role.replace('_', ' ').title()}")
        else:
            st.sidebar.warning(f"{icon} {role.replace('_', ' ').title()} (missing)")
    
    # Check for missing agents
    missing = [a for a in expected_agents if a not in config.agents]
    if missing:
        st.sidebar.markdown("---")
        st.sidebar.warning(f"⚠️ {len(missing)} agents missing")
        if st.sidebar.button("🔧 Create Missing Agents", use_container_width=True):
            with st.spinner("Creating agents..."):
                config = discover_configuration(create_missing=True)
                if config:
                    st.session_state.discovered_config = config
                    st.rerun()
    else:
        st.sidebar.success("✅ All 7 agents available!")
    
    # Databricks status
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📊 Databricks SQL")
    if config.databricks_server_hostname and config.databricks_http_path:
        st.sidebar.success("✅ Connected")
    else:
        st.sidebar.warning("⚠️ Not configured")
        st.sidebar.caption("Set DATABRICKS_SERVER_HOSTNAME and DATABRICKS_HTTP_PATH")

def render_phase_timeline(current_phase: Optional[Phase], timings: Dict[str, int]):
    """Render investigation phase timeline."""
    phases = [
        Phase.DATA_RETRIEVAL,
        Phase.HYPOTHESIS_GENERATION,
        Phase.ANALYSIS,
        Phase.VALIDATION,
        Phase.SYNTHESIS,
        Phase.REPORTING
    ]
    
    cols = st.columns(len(phases))
    
    for i, phase in enumerate(phases):
        with cols[i]:
            icon = PHASE_ICONS.get(phase, "⏳")
            name = phase.value.replace("_", " ").title()
            timing = timings.get(phase.value, 0)
            
            if current_phase and phase.value == current_phase.value:
                st.markdown(f'<div class="phase-active"><div style="font-size:24px">{icon}</div><div style="font-size:11px;font-weight:bold">{name}</div><div style="font-size:10px">Running...</div></div>', unsafe_allow_html=True)
            elif timing > 0:
                st.markdown(f'<div class="phase-complete"><div style="font-size:24px">{icon}</div><div style="font-size:11px;font-weight:bold">{name}</div><div style="font-size:10px">{timing}ms</div></div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="phase-pending"><div style="font-size:24px">{icon}</div><div style="font-size:11px;font-weight:bold">{name}</div><div style="font-size:10px">Pending</div></div>', unsafe_allow_html=True)

def render_results(results: Dict[str, Any]):
    """Render investigation results."""
    if not results:
        return
    
    if results.get("status") == "failed":
        st.error(f"❌ Investigation failed: {results.get('error', 'Unknown error')}")
        if results.get("phase_failed"):
            st.warning(f"Failed at phase: {results['phase_failed']}")
        return
    
    # Stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("⏱️ Total Time", f"{results.get('total_time_ms', 0) / 1000:.1f}s")
    with col2:
        st.metric("📊 Data Queries", results.get("data_queries", 0))
    with col3:
        st.metric("🤖 Agents Used", len(results.get("agents_used", [])))
    with col4:
        st.metric("📋 Phases", len(results.get("phase_timings", {})))
    
    # Report
    st.markdown("---")
    st.markdown("## 📊 Investigation Report")
    st.markdown(results.get("report", "No report generated"))
    
    # Expandable sections
    with st.expander("💡 Hypotheses", expanded=False):
        st.markdown(results.get("hypotheses", "N/A"))
    
    with st.expander("📈 Detailed Analysis", expanded=False):
        st.markdown(results.get("analysis", "N/A"))
    
    if results.get("insights"):
        with st.expander("🔮 Synthesized Insights", expanded=False):
            st.markdown(results.get("insights", "N/A"))
    
    if results.get("validation"):
        with st.expander("✅ Validation Results", expanded=False):
            st.markdown(results.get("validation", "N/A"))
    
    # Performance chart
    st.markdown("---")
    st.markdown("## ⏱️ Performance by Phase")
    timings = results.get("phase_timings", {})
    if timings:
        df = pd.DataFrame([
            {"Phase": k.replace("_", " ").title(), "Time (ms)": v}
            for k, v in timings.items()
        ])
        fig = px.bar(df, x="Phase", y="Time (ms)", color="Time (ms)",
                     color_continuous_scale="Viridis")
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

async def run_investigation_async(question: str, progress_container, auto_create: bool = True):
    """Run investigation with live updates."""
    
    def on_phase(phase: Phase, message: str):
        st.session_state.current_phase = phase
        with progress_container:
            st.markdown(f"**{PHASE_ICONS.get(phase, '⏳')} {phase.value.replace('_', ' ').title()}**: {message}")
    
    def on_response(agent: str, response: str):
        icon = AGENT_ICONS.get(agent, "🤖")
        with progress_container:
            with st.expander(f"{icon} {agent.replace('_', ' ').title()}", expanded=False):
                st.markdown(response[:800] + "..." if len(response) > 800 else response)
    
    def on_data(source: str, data: str):
        with progress_container:
            with st.expander(f"📊 Data: {source}", expanded=False):
                st.markdown(data[:600] + "..." if len(data) > 600 else data)
    
    orchestrator = AutoDiscoveryOrchestrator(
        on_phase_update=on_phase,
        on_agent_response=on_response,
        on_data_retrieved=on_data,
        auto_create_agents=auto_create
    )
    
    try:
        result = await orchestrator.investigate(question)
        return result
    except Exception as e:
        return {"status": "failed", "error": str(e)}

# ============================================================================
# MAIN APP
# ============================================================================

def main():
    # Header
    st.markdown('<h1 class="main-header">🔍 Multi-Agent RCA System</h1>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">Auto-Discovery • 7 Specialized Agents • Databricks SQL Integration</p>', unsafe_allow_html=True)
    
    # Check connection string
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING", "")
    
    if not conn_str:
        st.error("⚠️ **AZURE_AI_PROJECT_CONNECTION_STRING** not set")
        st.markdown("""
        ### 🔧 Setup Required
        
        1. Set your AI Foundry connection string in `.env`:
        ```
        AZURE_AI_PROJECT_CONNECTION_STRING=https://eastus.api.azureml.ms;sub-id;rg;project
        ```
        
        2. (Optional) Set Databricks SQL:
        ```
        DATABRICKS_SERVER_HOSTNAME=your-workspace-id
        DATABRICKS_HTTP_PATH=your-agent-id
        ```
        
        3. Restart the app
        """)
        return
    
    # Sidebar - Discovery
    st.sidebar.markdown("## ⚙️ Configuration")
    
    col1, col2 = st.sidebar.columns(2)
    with col1:
        if st.button("🔄 Discover", use_container_width=True):
            with st.spinner("Discovering..."):
                config = discover_configuration(create_missing=False)
                if config:
                    st.session_state.discovered_config = config
                    st.session_state.config_discovered = True
                    st.sidebar.success("✅ Discovery complete!")
    with col2:
        if st.button("🔧 Auto-Create", use_container_width=True):
            with st.spinner("Creating agents..."):
                config = discover_configuration(create_missing=True)
                if config:
                    st.session_state.discovered_config = config
                    st.session_state.config_discovered = True
                    st.sidebar.success("✅ Agents created!")
    
    # Auto-discover on first load
    if not st.session_state.config_discovered:
        with st.spinner("Auto-discovering configuration..."):
            config = discover_configuration()
            if config:
                st.session_state.discovered_config = config
                st.session_state.config_discovered = True
    
    # Show discovered config
    if st.session_state.discovered_config:
        render_discovered_config(st.session_state.discovered_config)
    
    # Main content tabs
    tab1, tab2, tab3 = st.tabs(["🔍 Investigation", "📜 History", "ℹ️ Architecture"])
    
    with tab1:
        st.markdown("### 💬 Ask a Business Question")
        
        examples = [
            "Why did revenue drop 15% in Q4 compared to Q3?",
            "Which territories are underperforming and why?",
            "What products are driving the most revenue growth?",
            "Analyze customer purchasing patterns and identify anomalies",
            "Compare performance by product category"
        ]
        
        selected = st.selectbox("Select example or type your own:", ["Custom..."] + examples)
        
        if selected == "Custom...":
            question = st.text_area("Your question:", placeholder="Enter your business question...", height=100)
        else:
            question = st.text_area("Your question:", value=selected, height=100)
        
        # Options
        with st.expander("⚙️ Options"):
            col1, col2, col3 = st.columns(3)
            with col1:
                skip_validation = st.checkbox("Skip Validation")
            with col2:
                skip_synthesis = st.checkbox("Skip Synthesis")
            with col3:
                auto_create = st.checkbox("Auto-create Agents", value=True, help="Automatically create missing agents")
        
        # Run button
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            run_btn = st.button(
                "🚀 Start Investigation",
                type="primary",
                use_container_width=True,
                disabled=st.session_state.investigation_running or not question
            )
        
        # Run investigation
        if run_btn and question:
            st.session_state.investigation_running = True
            st.session_state.current_phase = Phase.INITIALIZATION
            st.session_state.results = None
            
            st.markdown("---")
            st.markdown("### 📊 Investigation Progress")
            
            timeline = st.empty()
            with timeline:
                render_phase_timeline(st.session_state.current_phase, {})
            
            progress = st.container()
            
            with st.spinner("Running multi-agent investigation..."):
                try:
                    result = asyncio.run(run_investigation_async(question, progress, auto_create=auto_create))
                    
                    st.session_state.results = result
                    st.session_state.investigation_running = False
                    
                    st.session_state.history.append({
                        "question": question,
                        "result": result,
                        "timestamp": datetime.now().isoformat()
                    })
                    
                    with timeline:
                        render_phase_timeline(None, result.get("phase_timings", {}))
                    
                except Exception as e:
                    st.error(f"❌ Error: {e}")
                    st.session_state.investigation_running = False
        
        # Results
        if st.session_state.results:
            st.markdown("---")
            render_results(st.session_state.results)
    
    with tab2:
        st.markdown("### 📜 Investigation History")
        if not st.session_state.history:
            st.info("No investigations yet.")
        else:
            for i, item in enumerate(reversed(st.session_state.history[-10:])):
                with st.expander(f"🔍 {item['question'][:60]}... ({item['timestamp'][:16]})", expanded=(i==0)):
                    st.markdown(f"**Status:** {item['result'].get('status', 'unknown')}")
                    if item['result'].get('report'):
                        st.markdown(item['result']['report'][:2000])
    
    with tab3:
        st.markdown("### 🏗️ Multi-Agent Architecture")
        st.markdown("""
        This system uses **7 specialized agents** following your architecture:
        
        | Agent | Role | Responsibility |
        |-------|------|----------------|
        | 🎯 **Orchestrator** | Coordinator | Plans workflow, routes tasks |
        | 📊 **Data Retrieval** | Data Fetcher | Queries Databricks SQL |
        | 💡 **Hypothesis Generator** | Idea Generator | Creates testable hypotheses |
        | 📈 **RCA Analyst** | Statistician | Pareto, contribution, anomaly analysis |
        | ✅ **Validator** | Quality Checker | Validates findings |
        | 🔮 **Insight Synthesizer** | Dot Connector | Surfaces themes & implications |
        | 📝 **Report Generator** | Communicator | Creates executive reports |
        
        ### 📊 Data Flow
        ```
        User Question → Orchestrator → Data Retrieval (Databricks SQL)
                                     → Hypothesis Generator
                                     → RCA Analyst
                                     → Validator
                                     → Insight Synthesizer
                                     → Report Generator → Final Report
        ```
        """)


if __name__ == "__main__":
    main()
