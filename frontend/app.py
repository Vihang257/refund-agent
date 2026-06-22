# frontend/app.py
import streamlit as st
import requests

# Configuration
BACKEND_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="AI Refund Agent Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# 1. State Initialization Helpers
# ==========================================
def initialize_session():
    """Calls FastAPI to register a fresh, unique session ID."""
    try:
        response = requests.post(f"{BACKEND_URL}/session", timeout=10)
        if response.status_code == 200:
            return response.json()["session_id"]
    except requests.exceptions.ConnectionError:
        return None
    return None

# Manage persistent Streamlit states across reruns
if "session_id" not in st.session_state:
    st.session_state.session_id = initialize_session()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "logs" not in st.session_state:
    st.session_state.logs = []

# ==========================================
# 2. Sidebar Configuration
# ==========================================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/4712/4712035.png", width=80)
    st.title("Admin Controls")
    st.markdown("Use this panel to monitor active customer sessions and reset test scenarios.")
    
    st.markdown("---")
    
    # Show active session indicators
    if st.session_state.session_id:
        st.success("API Connection: Connected")
        st.info(f"**Active Session ID:**\n`{st.session_state.session_id}`")
    else:
        st.error("API Connection: Offline")
        st.warning("Please verify that your FastAPI backend is running on port 8000.")
        
    st.markdown("---")
    
    # Session Reset button
    if st.button("🔄 Clear Chat & Start New Session", use_container_width=True):
        new_id = initialize_session()
        if new_id:
            st.session_state.session_id = new_id
            st.session_state.messages = []
            st.session_state.logs = []
            st.rerun()

# ==========================================
# 3. Main Dual-Pane Dashboard Layout
# ==========================================
st.markdown("# 🤖 AI Customer Support Agent")
st.markdown("Test the agent's behavior by pasting standard or policy-violating refund requests.")

# Split UI 50/50 between Chat and Admin dashboard
chat_col, log_col = st.columns(2)

# ------------------------------------------
# COLUMN 1: Customer Chat Interface
# ------------------------------------------
with chat_col:
    st.subheader("💬 Customer Chat Interface")
    
    # Render historical chat messages
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            
    # Capture user chat input
    if user_input := st.chat_input("Type your support request..."):
        if not st.session_state.session_id:
            st.error("Cannot send message. Backend API is offline.")
        else:
            # Display user message instantly
            with st.chat_message("user"):
                st.write(user_input)
                
            # Append local state so it renders correctly on reload
            st.session_state.messages.append({"role": "user", "content": user_input})
            
            # Send message to FastAPI agent
            with st.spinner("Agent is evaluating request against policies..."):
                try:
                    payload = {
                        "session_id": st.session_state.session_id,
                        "message": user_input
                    }
                    response = requests.post(f"{BACKEND_URL}/chat", json=payload, timeout=90
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        
                        # Update session state with authoritative backend messages and logs
                        st.session_state.messages = data["messages"]
                        st.session_state.logs = data["logs"]
                        
                        # Force refresh UI to render the agent's new response and updated logs
                        st.rerun()
                    else:
                        st.error(f"Error calling backend: {response.json().get('detail', 'Unknown error')}")
                except Exception as e:
                    st.error(f"Failed to communicate with API server: {str(e)}")

# ------------------------------------------
# COLUMN 2: Admin Dashboard & Reasoning Logs
# ------------------------------------------
with log_col:
    st.subheader("⚙️ Agent Reasoning Logs (Real-time)")
    st.markdown("Observe how the LangGraph agent utilizes database lookup tools and evaluates rule constraints.")
    
    if not st.session_state.logs:
        st.info("Waiting for customer interaction... Logs will populate dynamically.")
    else:
        # Formulate a structured log feed
        logs_text = ""
        for log in st.session_state.logs:
            # Highlighting steps with some emoji tags for professional visualization
            if "[AGENT THINKING]" in log:
                logs_text += f"🧠 {log}"
            elif "[TOOL EXECUTED]" in log:
                logs_text += f"🛠️ {log}"
            elif "[AGENT RESPONDING]" in log:
                logs_text += f"💬 {log}"
            else:
                logs_text += f"ℹ️ {log}"
            logs_text += "\n"
            
        # Display logs in a code/pre-formatted block to look like a terminal trace
        st.code(logs_text, language="log", line_numbers=True)