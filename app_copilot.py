"""
AI Copilot - Single Column Responsive Design
"""

import streamlit as st
import asyncio
import os
from datetime import datetime
from typing import Dict, Any, List

from dotenv import load_dotenv
load_dotenv()

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.integrations.unified_orchestrator import UnifiedOrchestrator, IntegrationConfig

# ============================================================================
# PAGE CONFIG
# ============================================================================

st.set_page_config(
    page_title="AI Copilot",
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# ============================================================================
# COPILOT-STYLE DARK CSS
# ============================================================================

st.markdown("""
<style>
    /* Hide Streamlit defaults */
    #MainMenu, footer, header, .stDeployButton {display: none !important; visibility: hidden;}
    
    /* Dark theme background */
    .stApp {
        background: linear-gradient(180deg, #0d1117 0%, #161b22 100%);
    }
    
    /* Main container - centered single column */
    .main .block-container {
        padding: 2rem 1rem;
        max-width: 800px;
        margin: 0 auto;
    }
    
    /* Greeting */
    .greeting {
        text-align: center;
        padding: 60px 20px 40px;
    }
    
    .greeting h1 {
        font-size: 1.75rem;
        font-weight: 500;
        color: #e6edf3;
        margin: 0;
    }
    
    /* Input container */
    .input-container {
        background: #21262d;
        border: 1px solid #30363d;
        border-radius: 24px;
        padding: 12px 20px;
        margin: 0 auto 24px;
        max-width: 700px;
    }
    
    /* Suggestion pills */
    .suggestions {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 10px;
        padding: 20px 0;
        max-width: 700px;
        margin: 0 auto;
    }
    
    .pill {
        background: transparent;
        border: 1px solid #30363d;
        border-radius: 20px;
        padding: 10px 18px;
        color: #8b949e;
        font-size: 0.875rem;
        cursor: pointer;
        transition: all 0.2s ease;
    }
    
    .pill:hover {
        background: #21262d;
        border-color: #58a6ff;
        color: #e6edf3;
    }
    
    /* Source toggles */
    .sources {
        display: flex;
        justify-content: center;
        gap: 16px;
        padding: 16px 0;
        border-bottom: 1px solid #21262d;
        margin-bottom: 20px;
    }
    
    .source-pill {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 16px;
        border-radius: 20px;
        font-size: 0.85rem;
        cursor: pointer;
        transition: all 0.2s;
    }
    
    .source-pill.rca { background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); }
    .source-pill.research { background: rgba(59, 130, 246, 0.15); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.3); }
    .source-pill.grafiti { background: rgba(168, 85, 247, 0.15); color: #a78bfa; border: 1px solid rgba(168, 85, 247, 0.3); }
    
    .source-pill.active { border-width: 2px; }
    
    /* Chat messages */
    .chat-area {
        max-width: 700px;
        margin: 0 auto;
        padding: 20px 0;
    }
    
    .message {
        display: flex;
        gap: 12px;
        margin: 16px 0;
        animation: slideIn 0.3s ease;
    }
    
    @keyframes slideIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .message.user {
        flex-direction: row-reverse;
    }
    
    .message .avatar {
        width: 32px;
        height: 32px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 14px;
        flex-shrink: 0;
    }
    
    .message .avatar.ai {
        background: linear-gradient(135deg, #238636 0%, #2ea043 100%);
    }
    
    .message .avatar.user {
        background: #58a6ff;
    }
    
    .message .content {
        max-width: 85%;
        padding: 14px 18px;
        border-radius: 18px;
        line-height: 1.6;
        font-size: 0.95rem;
    }
    
    .message .content.ai {
        background: #21262d;
        color: #e6edf3;
        border-bottom-left-radius: 4px;
    }
    
    .message .content.user {
        background: #238636;
        color: white;
        border-bottom-right-radius: 4px;
    }
    
    /* Results section */
    .results-section {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 16px;
        padding: 20px;
        margin: 20px auto;
        max-width: 700px;
    }
    
    .results-section h3 {
        color: #e6edf3;
        font-size: 1rem;
        font-weight: 600;
        margin: 0 0 16px 0;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    
    .result-item {
        background: #21262d;
        border-radius: 10px;
        padding: 12px 16px;
        margin: 8px 0;
        border-left: 3px solid #58a6ff;
        color: #e6edf3;
        font-size: 0.9rem;
    }
    
    .result-item.cause { border-left-color: #f87171; }
    .result-item.insight { border-left-color: #a78bfa; }
    .result-item.rec { border-left-color: #34d399; }
    
    .result-item .impact {
        float: right;
        font-weight: 600;
        color: #f87171;
    }
    
    /* Streamlit overrides */
    .stTextInput > div > div > input {
        background: #21262d !important;
        border: 1px solid #30363d !important;
        border-radius: 24px !important;
        color: #e6edf3 !important;
        padding: 16px 20px !important;
        font-size: 1rem !important;
    }
    
    .stTextInput > div > div > input::placeholder {
        color: #8b949e !important;
    }
    
    .stTextInput > div > div > input:focus {
        border-color: #58a6ff !important;
        box-shadow: 0 0 0 3px rgba(88, 166, 255, 0.15) !important;
    }
    
    .stTextInput label { display: none !important; }
    
    .stButton > button {
        background: #238636 !important;
        color: white !important;
        border: none !important;
        border-radius: 20px !important;
        padding: 10px 24px !important;
        font-weight: 500 !important;
    }
    
    .stButton > button:hover {
        background: #2ea043 !important;
    }
    
    .stCheckbox label {
        color: #8b949e !important;
    }
    
    .stCheckbox label span {
        font-size: 0.9rem !important;
    }
    
    /* Hide label */
    .stTextInput label, .stCheckbox > label > div:first-child {
        display: none !important;
    }
    
    div[data-testid="stExpander"] {
        background: #161b22;
        border: 1px solid #30363d;
        border-radius: 12px;
    }
    
    div[data-testid="stExpander"] summary {
        color: #8b949e;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================================
# SESSION STATE
# ============================================================================

if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'results' not in st.session_state:
    st.session_state.results = None
if 'processing' not in st.session_state:
    st.session_state.processing = False
if 'integrations' not in st.session_state:
    st.session_state.integrations = {'rca_agent': True, 'deep_research': False, 'grafiti': False}
if 'show_chat' not in st.session_state:
    st.session_state.show_chat = False

# ============================================================================
# CONFIG
# ============================================================================

INTEGRATIONS = {
    'rca_agent': {'name': 'RCA Agent', 'icon': '🔍', 'desc': 'Root cause analysis', 'class': 'rca'},
    'deep_research': {'name': 'Research', 'icon': '📚', 'desc': 'Knowledge discovery', 'class': 'research'},
    'grafiti': {'name': 'Grafiti', 'icon': '🕸️', 'desc': 'Knowledge graphs', 'class': 'grafiti'}
}

SUGGESTIONS = [
    "Analyze revenue drop",
    "Find churn causes",
    "Research market trends",
    "Map business impacts",
    "Investigate metrics",
    "Compare periods",
    "Find anomalies",
    "Get recommendations",
]

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_active() -> List[str]:
    return [k for k, v in st.session_state.integrations.items() if v]

async def process_query(query: str) -> Dict[str, Any]:
    """Process query through enabled integrations."""
    try:
        config = IntegrationConfig(
            enable_rca=st.session_state.integrations.get('rca_agent', False),
            enable_deep_research=st.session_state.integrations.get('deep_research', False),
            enable_grafiti=st.session_state.integrations.get('grafiti', False),
            enable_sharepoint=False
        )
        orchestrator = UnifiedOrchestrator(config)
        return await orchestrator.process(query)
    except Exception as e:
        return {'content': f"Error: {str(e)}", 'error': str(e)}

def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)

# ============================================================================
# UI COMPONENTS
# ============================================================================

def render_welcome():
    """Render welcome screen with centered input."""
    st.markdown("""
    <div class="greeting">
        <h1>Hey, nice to see you. What's new?</h1>
    </div>
    """, unsafe_allow_html=True)

def render_sources():
    """Render source toggles as pills."""
    cols = st.columns([1, 1, 1, 1, 1])
    
    with cols[1]:
        st.session_state.integrations['rca_agent'] = st.checkbox(
            "🔍 RCA Agent",
            value=st.session_state.integrations.get('rca_agent', True),
            key="src_rca"
        )
    
    with cols[2]:
        st.session_state.integrations['deep_research'] = st.checkbox(
            "📚 Research", 
            value=st.session_state.integrations.get('deep_research', False),
            key="src_research"
        )
    
    with cols[3]:
        st.session_state.integrations['grafiti'] = st.checkbox(
            "🕸️ Grafiti",
            value=st.session_state.integrations.get('grafiti', False),
            key="src_grafiti"
        )

def render_suggestions():
    """Render suggestion pills."""
    # Create rows of suggestions
    row1 = st.columns(4)
    row2 = st.columns(4)
    
    selected = None
    for i, suggestion in enumerate(SUGGESTIONS[:4]):
        with row1[i]:
            if st.button(suggestion, key=f"sug_{i}", use_container_width=True):
                selected = suggestion
    
    for i, suggestion in enumerate(SUGGESTIONS[4:8]):
        with row2[i]:
            if st.button(suggestion, key=f"sug_{i+4}", use_container_width=True):
                selected = suggestion
    
    return selected

def render_chat_message(role: str, content: str):
    """Render a single chat message."""
    avatar_class = "ai" if role == "assistant" else "user"
    avatar_icon = "✨" if role == "assistant" else "👤"
    
    st.markdown(f"""
    <div class="message {role}">
        <div class="avatar {avatar_class}">{avatar_icon}</div>
        <div class="content {avatar_class}">{content}</div>
    </div>
    """, unsafe_allow_html=True)

def render_results(results: Dict[str, Any]):
    """Render results in a clean section."""
    if not results:
        return
    
    # Root Causes
    root_causes = results.get('root_causes', [])
    if root_causes:
        st.markdown("""<div class="results-section"><h3>🎯 Root Causes</h3>""", unsafe_allow_html=True)
        for i, rc in enumerate(root_causes[:5], 1):
            impact = rc.get('impact_pct', 0)
            desc = rc.get('description', 'Unknown')
            st.markdown(f"""
            <div class="result-item cause">
                <strong>#{i}</strong> {desc}
                <span class="impact">{impact:.0f}%</span>
            </div>
            """, unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    
    # Insights
    insights = results.get('insights', [])
    if insights:
        st.markdown("""<div class="results-section"><h3>💡 Key Insights</h3>""", unsafe_allow_html=True)
        for insight in insights[:4]:
            st.markdown(f'<div class="result-item insight">{insight}</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    
    # Recommendations
    recs = results.get('recommendations', [])
    if recs:
        st.markdown("""<div class="results-section"><h3>✅ Recommendations</h3>""", unsafe_allow_html=True)
        for rec in recs[:4]:
            st.markdown(f'<div class="result-item rec">{rec}</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

# ============================================================================
# MAIN APP
# ============================================================================

def main():
    # Source toggles at top
    render_sources()
    
    # Check if we have messages (chat mode) or not (welcome mode)
    if not st.session_state.messages and not st.session_state.processing:
        # Welcome screen
        render_welcome()
        
        # Main input
        user_input = st.text_input(
            "Message",
            placeholder="Message Copilot...",
            key="main_input",
            label_visibility="collapsed"
        )
        
        # Suggestion pills
        st.markdown("<br>", unsafe_allow_html=True)
        selected_suggestion = render_suggestions()
        
        # Handle input
        query = None
        if user_input:
            query = user_input
        elif selected_suggestion:
            query = selected_suggestion
        
        if query:
            st.session_state.messages.append({'role': 'user', 'content': query})
            st.session_state.processing = True
            st.rerun()
    
    else:
        # Chat mode
        st.markdown('<div class="chat-area">', unsafe_allow_html=True)
        
        # Render messages
        for msg in st.session_state.messages:
            render_chat_message(msg['role'], msg['content'])
        
        st.markdown('</div>', unsafe_allow_html=True)
        
        # Results
        if st.session_state.results:
            render_results(st.session_state.results)
        
        # Input for follow-up
        st.markdown("<br>", unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns([5, 1, 1])
        
        with col1:
            follow_up = st.text_input(
                "Follow up",
                placeholder="Ask a follow-up question...",
                key="followup_input",
                label_visibility="collapsed"
            )
        
        with col2:
            send_btn = st.button("Send", use_container_width=True)
        
        with col3:
            if st.button("Clear", use_container_width=True):
                st.session_state.messages = []
                st.session_state.results = None
                st.session_state.processing = False
                st.rerun()
        
        # Handle follow-up
        if send_btn and follow_up:
            st.session_state.messages.append({'role': 'user', 'content': follow_up})
            st.session_state.processing = True
            st.rerun()
        
        # Process if needed
        if st.session_state.processing:
            last_user = None
            for msg in reversed(st.session_state.messages):
                if msg['role'] == 'user':
                    last_user = msg['content']
                    break
            
            if last_user:
                with st.spinner("🔍 Analyzing..."):
                    results = run_async(process_query(last_user))
                
                content = results.get('content', 'Analysis complete.')
                st.session_state.messages.append({'role': 'assistant', 'content': content})
                st.session_state.results = results
                st.session_state.processing = False
                st.rerun()

if __name__ == "__main__":
    main()
