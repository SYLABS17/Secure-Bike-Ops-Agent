"""
RCA Agent - Streamlit Application
==================================

Clean, simple Streamlit interface for running RCA investigations.
"""

import streamlit as st
import asyncio
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Import our modules
from src.config import settings
from src.clients import AzureAIClient
from src.agents import RCAOrchestrator, AgentRegistry, Phase

# Page config
st.set_page_config(
    page_title="RCA Agent",
    page_icon="🔍",
    layout="wide"
)


def check_configuration() -> tuple[bool, list[str]]:
    """Check if required configuration is present."""
    errors = []
    
    if not settings.azure_ai.endpoint:
        errors.append("AZURE_AI_ENDPOINT not set")
    if not settings.azure_ai.api_key:
        errors.append("AZURE_AI_API_KEY not set")
    if not settings.azure_ai.model_deployment:
        errors.append("AZURE_AI_MODEL_DEPLOYMENT not set")
        
    return len(errors) == 0, errors


def init_session_state():
    """Initialize session state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "current_phase" not in st.session_state:
        st.session_state.current_phase = None
    if "investigation_result" not in st.session_state:
        st.session_state.investigation_result = None
    if "agents_discovered" not in st.session_state:
        st.session_state.agents_discovered = False


def discover_agents():
    """Discover available agents."""
    with st.spinner("Discovering agents..."):
        client = AzureAIClient()
        registry = AgentRegistry(client=client)
        registry.discover()
        
        st.session_state.agent_registry = registry
        st.session_state.agents_discovered = True
        
        return registry


def run_investigation(question: str, status_placeholder, result_placeholder):
    """Run the RCA investigation."""
    
    # Phase updates
    def on_phase_update(phase: Phase, message: str):
        st.session_state.current_phase = phase
        status_placeholder.info(f"📊 **{phase.value.replace('_', ' ').title()}**: {message}")
    
    # Create orchestrator
    orchestrator = RCAOrchestrator(
        on_phase_update=on_phase_update
    )
    
    # Run investigation
    result = asyncio.run(orchestrator.investigate(question))
    
    st.session_state.investigation_result = result
    st.session_state.current_phase = Phase.COMPLETE
    
    return result


def display_result(result):
    """Display investigation result."""
    
    if result.status == "failed":
        st.error(f"Investigation failed: {', '.join(result.errors)}")
        return
    
    # Executive Report
    st.success("✅ Investigation Complete!")
    
    with st.expander("📋 Executive Report", expanded=True):
        st.markdown(result.report)
    
    # Phase Details
    col1, col2 = st.columns(2)
    
    with col1:
        with st.expander("📊 Data Summary"):
            st.markdown(result.data_summary)
        
        with st.expander("💡 Hypotheses"):
            st.markdown(result.hypotheses)
        
        with st.expander("🔬 Analysis"):
            st.markdown(result.analysis)
    
    with col2:
        with st.expander("✓ Validation"):
            st.markdown(result.validation or "Not performed")
        
        with st.expander("🧠 Insights"):
            st.markdown(result.insights or "Not performed")
    
    # Timing
    with st.expander("⏱️ Phase Timings"):
        for phase, ms in result.phase_timings.items():
            st.write(f"- {phase.replace('_', ' ').title()}: {ms}ms")


def main():
    """Main application."""
    
    st.title("🔍 RCA Agent")
    st.markdown("*Root Cause Analysis powered by AI Agents*")
    
    # Initialize
    init_session_state()
    
    # Check configuration
    is_valid, errors = check_configuration()
    
    if not is_valid:
        st.error("⚠️ Configuration Error")
        for error in errors:
            st.warning(error)
        
        st.markdown("""
        ### Setup Required
        
        Create a `.env` file with:
        ```
        AZURE_AI_ENDPOINT=https://your-resource.services.ai.azure.com/api/projects/your-project
        AZURE_AI_API_KEY=your-api-key
        AZURE_AI_MODEL_DEPLOYMENT=gpt-4
        ```
        
        See **REPLICATION_GUIDE.md** for full setup instructions.
        """)
        return
    
    # Sidebar - Configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Show endpoint (masked)
        endpoint = settings.azure_ai.endpoint or ""
        if endpoint:
            parts = endpoint.split("/")
            masked = f"...{parts[-1]}" if len(parts) > 1 else "configured"
            st.success(f"✅ Endpoint: {masked}")
        
        st.divider()
        
        # Agent Discovery
        st.subheader("🤖 Agents")
        
        if st.button("🔄 Discover Agents"):
            registry = discover_agents()
            st.success(f"Found {len(registry.agents)} agents")
        
        # Show discovered agents
        if st.session_state.agents_discovered and hasattr(st.session_state, 'agent_registry'):
            registry = st.session_state.agent_registry
            for role, agent_id in registry.agents.items():
                st.write(f"• {role.replace('_', ' ').title()}")
        
        st.divider()
        
        # Databricks integration
        if settings.databricks.workspace_id and settings.databricks.agent_id:
            st.subheader("🔗 Databricks Integration")
            st.success("✅ Databricks SQL configured")
            st.caption(f"Agent: {settings.databricks.agent_id[:8]}...")
    
    # Main content
    st.header("🔬 New Investigation")
    
    # Sample questions
    examples = [
        "Why did revenue decrease by 15% this quarter?",
        "What caused the spike in customer churn last month?",
        "Why are sales lower in the Northeast region?",
        "What factors contributed to the profit margin decline?"
    ]
    
    st.markdown("**Example questions:**")
    cols = st.columns(2)
    for i, example in enumerate(examples):
        with cols[i % 2]:
            if st.button(example, key=f"example_{i}"):
                st.session_state.selected_question = example
    
    # Question input
    question = st.text_area(
        "Enter your business question:",
        value=st.session_state.get("selected_question", ""),
        height=100,
        placeholder="e.g., Why did revenue decrease by 15% this quarter?"
    )
    
    # Run button
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        run_clicked = st.button("🚀 Investigate", type="primary", disabled=not question.strip())
    
    with col2:
        if st.button("🗑️ Clear"):
            st.session_state.investigation_result = None
            st.session_state.current_phase = None
            st.rerun()
    
    st.divider()
    
    # Results area
    status_placeholder = st.empty()
    result_placeholder = st.container()
    
    # Run investigation
    if run_clicked and question.strip():
        status_placeholder.info("🔄 Starting investigation...")
        
        try:
            result = run_investigation(question, status_placeholder, result_placeholder)
            status_placeholder.empty()
            
            with result_placeholder:
                display_result(result)
                
        except Exception as e:
            status_placeholder.error(f"❌ Error: {str(e)}")
            st.exception(e)
    
    # Show previous result
    elif st.session_state.investigation_result:
        with result_placeholder:
            display_result(st.session_state.investigation_result)


if __name__ == "__main__":
    main()
