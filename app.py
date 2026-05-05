"""
Multi-Agent RCA System - Streamlit Web App
==========================================

A beautiful demo/presentation interface for the RCA system.

Run with: streamlit run app.py
"""

import streamlit as st
import asyncio
import json
import os
import time
from datetime import datetime
from typing import Dict, Any, Optional
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from dotenv import load_dotenv
load_dotenv()

# Import orchestrator
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.manual_orchestrator import ManualAgentOrchestrator, Phase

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
    /* Main header */
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    
    /* Subtitle */
    .subtitle {
        font-size: 1.2rem;
        color: #666;
        margin-top: 0;
    }
    
    /* Phase cards */
    .phase-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 10px;
        padding: 15px 20px;
        color: white;
        margin: 10px 0;
    }
    
    .phase-card.active {
        animation: pulse 2s infinite;
    }
    
    .phase-card.completed {
        background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
    }
    
    .phase-card.pending {
        background: #ddd;
        color: #666;
    }
    
    @keyframes pulse {
        0% { box-shadow: 0 0 0 0 rgba(102, 126, 234, 0.4); }
        70% { box-shadow: 0 0 0 10px rgba(102, 126, 234, 0); }
        100% { box-shadow: 0 0 0 0 rgba(102, 126, 234, 0); }
    }
    
    /* Agent avatars */
    .agent-avatar {
        width: 50px;
        height: 50px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 24px;
        margin-right: 10px;
    }
    
    /* Stats cards */
    .stat-card {
        background: white;
        border-radius: 10px;
        padding: 20px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        text-align: center;
    }
    
    .stat-value {
        font-size: 2rem;
        font-weight: 700;
        color: #667eea;
    }
    
    .stat-label {
        color: #666;
        font-size: 0.9rem;
    }
    
    /* Report section */
    .report-section {
        background: #f8f9fa;
        border-left: 4px solid #667eea;
        padding: 15px 20px;
        margin: 10px 0;
        border-radius: 0 10px 10px 0;
    }
    
    /* Timeline */
    .timeline-item {
        position: relative;
        padding-left: 30px;
        padding-bottom: 20px;
        border-left: 2px solid #667eea;
    }
    
    .timeline-item::before {
        content: '';
        position: absolute;
        left: -6px;
        top: 0;
        width: 10px;
        height: 10px;
        border-radius: 50%;
        background: #667eea;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# ============================================================================
# SESSION STATE
# ============================================================================

if 'investigation_running' not in st.session_state:
    st.session_state.investigation_running = False
if 'current_phase' not in st.session_state:
    st.session_state.current_phase = None
if 'phase_messages' not in st.session_state:
    st.session_state.phase_messages = []
if 'results' not in st.session_state:
    st.session_state.results = None
if 'history' not in st.session_state:
    st.session_state.history = []

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

AGENT_ICONS = {
    "orchestrator": "🎯",
    "data_retrieval": "📊",
    "hypothesis_generator": "💡",
    "rca_analyst": "📈",
    "validator": "✅",
    "insight_synthesizer": "🔮",
    "report_generator": "📝"
}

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

def get_configured_agents() -> Dict[str, str]:
    """Get configured HTTP paths from environment."""
    return {
        "orchestrator": os.getenv("AGENT_ORCHESTRATOR_ID", ""),
        "data_retrieval": os.getenv("AGENT_DATA_RETRIEVAL_ID", ""),
        "hypothesis_generator": os.getenv("AGENT_HYPOTHESIS_ID", ""),
        "rca_analyst": os.getenv("AGENT_RCA_ANALYST_ID", ""),
        "validator": os.getenv("AGENT_VALIDATOR_ID", ""),
        "insight_synthesizer": os.getenv("AGENT_INSIGHT_SYNTHESIZER_ID", ""),
        "report_generator": os.getenv("AGENT_REPORT_GENERATOR_ID", ""),
    }

def render_agent_status():
    """Render agent configuration status in sidebar."""
    st.sidebar.markdown("### 🤖 Agent Status")
    
    agents = get_configured_agents()
    
    for role, agent_id in agents.items():
        icon = AGENT_ICONS.get(role, "🤖")
        name = role.replace("_", " ").title()
        
        if agent_id:
            st.sidebar.success(f"{icon} {name}")
        else:
            st.sidebar.warning(f"{icon} {name} (not configured)")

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
                # Active
                st.markdown(f"""
                <div style="text-align: center; padding: 10px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 10px; color: white;">
                    <div style="font-size: 24px;">{icon}</div>
                    <div style="font-size: 12px; font-weight: bold;">{name}</div>
                    <div style="font-size: 10px;">Running...</div>
                </div>
                """, unsafe_allow_html=True)
            elif timing > 0:
                # Completed
                st.markdown(f"""
                <div style="text-align: center; padding: 10px; background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); border-radius: 10px; color: white;">
                    <div style="font-size: 24px;">{icon}</div>
                    <div style="font-size: 12px; font-weight: bold;">{name}</div>
                    <div style="font-size: 10px;">{timing}ms</div>
                </div>
                """, unsafe_allow_html=True)
            else:
                # Pending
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
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Time", f"{results.get('total_time_ms', 0) / 1000:.1f}s")
    with col2:
        st.metric("Hypotheses", results.get("hypotheses_count", 0))
    with col3:
        st.metric("Analyses", results.get("analysis_count", 0))
    with col4:
        st.metric("Phases", len(results.get("phase_timings", {})))
    
    # Report
    st.markdown("---")
    st.markdown("## 📊 Investigation Report")
    
    report = results.get("report", "")
    if report:
        st.markdown(report)
    
    # Insights
    insights = results.get("insights", "")
    if insights:
        st.markdown("---")
        st.markdown("## 💡 Key Insights")
        st.markdown(insights)
    
    # Phase Timings Chart
    st.markdown("---")
    st.markdown("## ⏱️ Performance")
    
    timings = results.get("phase_timings", {})
    if timings:
        df = pd.DataFrame([
            {"Phase": k.replace("_", " ").title(), "Time (ms)": v}
            for k, v in timings.items()
        ])
        
        fig = px.bar(
            df,
            x="Phase",
            y="Time (ms)",
            color="Time (ms)",
            color_continuous_scale="Viridis"
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

async def run_investigation_async(question: str, progress_container):
    """Run investigation with live updates."""
    
    timings = {}
    
    def on_phase(phase: Phase, message: str):
        st.session_state.current_phase = phase
        st.session_state.phase_messages.append({
            "phase": phase.value,
            "message": message,
            "time": datetime.now().isoformat()
        })
        
        with progress_container:
            st.markdown(f"**{PHASE_ICONS.get(phase, '⏳')} {phase.value.replace('_', ' ').title()}**: {message}")
    
    def on_response(agent: str, response: str):
        icon = AGENT_ICONS.get(agent, "🤖")
        with progress_container:
            with st.expander(f"{icon} {agent.replace('_', ' ').title()} Response", expanded=False):
                st.markdown(response[:500] + "..." if len(response) > 500 else response)
    
    orchestrator = ManualAgentOrchestrator(
        on_phase_update=on_phase,
        on_agent_response=on_response
    )
    
    try:
        result = await orchestrator.investigate(question)
        return result
    finally:
        orchestrator.cleanup()

# ============================================================================
# MAIN APP
# ============================================================================

def main():
    # Header
    st.markdown('<h1 class="main-header">🔍 Multi-Agent RCA System</h1>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle">Intelligent Root Cause Analysis powered by Azure AI Foundry</p>', unsafe_allow_html=True)
    
    # Sidebar
    st.sidebar.markdown("## ⚙️ Configuration")
    
    # Check connection
    conn_str = os.getenv("AZURE_AI_PROJECT_CONNECTION_STRING")
    if conn_str:
        st.sidebar.success("✅ AI Foundry Connected")
    else:
        st.sidebar.error("❌ AI Foundry Not Connected")
        st.sidebar.markdown("Set `AZURE_AI_PROJECT_CONNECTION_STRING` in `.env`")
    
    render_agent_status()
    
    # Main content
    tab1, tab2, tab3 = st.tabs(["🔍 Investigation", "📜 History", "ℹ️ About"])
    
    with tab1:
        # Question input
        st.markdown("### Ask a Business Question")
        
        # Example questions
        examples = [
            "Why did revenue drop 15% last quarter compared to the previous quarter?",
            "Which territories are underperforming and why?",
            "What products are driving the most revenue growth?",
            "Analyze customer purchasing patterns and identify anomalies",
            "Compare Q3 vs Q4 performance by product category"
        ]
        
        selected_example = st.selectbox(
            "Select an example question or type your own:",
            ["Custom question..."] + examples
        )
        
        if selected_example == "Custom question...":
            question = st.text_area(
                "Your question:",
                placeholder="Enter your business question here...",
                height=100
            )
        else:
            question = st.text_area(
                "Your question:",
                value=selected_example,
                height=100
            )
        
        # Advanced options
        with st.expander("⚙️ Advanced Options"):
            col1, col2 = st.columns(2)
            with col1:
                skip_validation = st.checkbox("Skip Validation Phase")
            with col2:
                skip_synthesis = st.checkbox("Skip Synthesis Phase")
        
        # Run button
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            run_button = st.button(
                "🚀 Start Investigation",
                type="primary",
                use_container_width=True,
                disabled=st.session_state.investigation_running or not question
            )
        
        # Progress section
        if run_button and question:
            st.session_state.investigation_running = True
            st.session_state.current_phase = Phase.INITIALIZATION
            st.session_state.phase_messages = []
            st.session_state.results = None
            
            st.markdown("---")
            st.markdown("### 📊 Investigation Progress")
            
            # Phase timeline
            timeline_container = st.empty()
            with timeline_container:
                render_phase_timeline(st.session_state.current_phase, {})
            
            # Progress messages
            progress_container = st.container()
            
            with st.spinner("Running investigation..."):
                try:
                    # Run async investigation
                    result = asyncio.run(run_investigation_async(question, progress_container))
                    
                    st.session_state.results = result
                    st.session_state.investigation_running = False
                    
                    # Add to history
                    st.session_state.history.append({
                        "question": question,
                        "result": result,
                        "timestamp": datetime.now().isoformat()
                    })
                    
                    # Update timeline
                    with timeline_container:
                        render_phase_timeline(None, result.get("phase_timings", {}))
                    
                except Exception as e:
                    st.error(f"Investigation failed: {e}")
                    st.session_state.investigation_running = False
        
        # Results section
        if st.session_state.results:
            st.markdown("---")
            render_results(st.session_state.results)
    
    with tab2:
        st.markdown("### 📜 Investigation History")
        
        if not st.session_state.history:
            st.info("No investigations yet. Run an investigation to see history.")
        else:
            for i, item in enumerate(reversed(st.session_state.history)):
                with st.expander(f"🔍 {item['question'][:50]}... ({item['timestamp'][:19]})", expanded=(i == 0)):
                    st.markdown(f"**Question:** {item['question']}")
                    st.markdown(f"**Status:** {item['result'].get('status', 'unknown')}")
                    st.markdown(f"**Time:** {item['result'].get('total_time_ms', 0) / 1000:.1f}s")
                    
                    if item['result'].get('report'):
                        st.markdown("---")
                        st.markdown(item['result']['report'])
    
    with tab3:
        st.markdown("### ℹ️ About This System")
        
        st.markdown("""
        This is a **Multi-Agent Root Cause Analysis System** built with:
        
        - 🤖 **Azure AI Foundry** - Agent orchestration and LLM inference
        - 📊 **Azure Databricks** - Data storage and semantic models
        - 🐍 **Python** - Backend orchestration
        - 🎨 **Streamlit** - Web interface
        
        ### Agent Architecture
        
        The system uses 7 specialized agents:
        
        | Agent | Role |
        |-------|------|
        | 🎯 Orchestrator | Coordinates all agents and synthesizes results |
        | 📊 Data Retrieval | Queries Databricks for business data |
        | 💡 Hypothesis Generator | Creates testable hypotheses |
        | 📈 RCA Analyst | Performs statistical analysis |
        | ✅ Validator | Validates findings quality |
        | 🔮 Insight Synthesizer | Connects dots across analyses |
        | 📝 Report Generator | Creates executive summaries |
        
        ### How It Works
        
        1. **Question** - User asks a business question
        2. **Data Retrieval** - System fetches relevant data
        3. **Hypothesis Generation** - Potential causes are identified
        4. **Analysis** - Statistical tests quantify each hypothesis
        5. **Validation** - Findings are validated for quality
        6. **Synthesis** - Insights are connected
        7. **Report** - Executive summary is generated
        """)
        
        st.markdown("---")
        st.markdown("Built by **Sameep** | Microsoft AI Solution Architect")


if __name__ == "__main__":
    main()
