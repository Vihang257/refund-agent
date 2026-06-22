# E-Commerce AI Refund Support Agent

A vertical slice implementation of a stateful AI Customer Support Agent that processes or denies e-commerce refund requests using a LangGraph-powered agent loop, FastAPI, and a Streamlit frontend dashboard.

This application runs a full reasoning loop using **LangGraph** to process user intent, query a mock CRM database containing 15 customer profiles, evaluate strict refund policies, and execute or deny transactions automatically.

---

## 🏗️ System Architecture

The application is split into highly modular backend and frontend components:

1. **Frontend Layer (Streamlit)**: A split-screen UI displaying a **Customer Chat Interface** on the left and an **Admin Dashboard with Real-Time Agent Logs** on the right.
2. **Backend API Layer (FastAPI)**: Manages in-memory conversational sessions and exposes execution endpoints.
3. **Agent Loop (LangGraph)**: Orchestrates the state machine (ReAct framework). It determines if the conversation is complete or if further data-gathering is required by recursively executing registered python tools.
4. **Data Layer (JSON Database & Markdown Rules)**: Implements 15 diverse customer profiles in `crm_db.json` and strict guardrails in `refund_policy.md`.

                  ┌─────────────────────────────────────────┐
                  │          Streamlit Frontend UI          │
                  │   (Dual-Pane: Chat & Admin Agent Logs)  │
                  └────────────────────┬────────────────────┘
                                       │
                                    HTTP/API
                                       │
                  ┌────────────────────▼────────────────────┐
                  │             FastAPI Backend             │
                  └────────────────────┬────────────────────┘
                                       │
                  ┌────────────────────▼────────────────────┐
                  │          LangGraph Agent Loop           │
                  └─────────┬─────────────────────┬─────────┘
                            │                     │
              ┌─────────────▼─────────────┐ ┌─────▼─────────────┐
              │      CRM Tool (JSON)      │ │ Policy Evaluation │
              │  - Lookup Customer/Order  │ │  (Injected Rules  │
              │  - Process Refund State   │ │   & System Prompt)│
              └───────────────────────────┘ └───────────────────┘

---

## 🛠️ Tech Stack

* **Language**: Python 3.10+
* **Orchestration**: LangGraph, LangChain Core
* **Language Model**: Google Gemini API (`gemini-1.5-flash-latest` or compatible equivalent)
* **API Framework**: FastAPI, Uvicorn
* **User Interface**: Streamlit
* **Dependencies**: Pydantic v2

---

##  Project Structure


refund-agent/
│
├── requirements.txt         # Project dependencies
├── refund_policy.md         # Strict refund rules document
├── crm_db.json              # 15 Mock customer profiles
├── list_models.py           # Model-checking diagnostic utility
├── test_agent.py            # Local console verification script
│
├── backend/
│   ├── __init__.py
│   ├── crm.py               # Database manager (loads/updates crm_db.json)
│   ├── agent.py             # LangGraph state machine & Gemini API binding
│   └── app.py               # FastAPI server exposing endpoints
│
└── frontend/
    └── app.py               # Streamlit application UI


---

## 🚀 Getting Started

### 1. Clone & Environment Setup
Clone the repository to your local machine and set up a Python virtual environment:
```bash
# Clone the repository
git clone <your-repository-link>
cd refund-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure API Key
Open `backend/agent.py` and assign your Gemini API key directly to the string variable on line 8:
```python
# In backend/agent.py (Line 8)
GEMINI_API_KEY = "your_actual_gemini_api_key_here"
```

*Note: Since Google moves free-tier model quotas periodically, run the diagnostic script to see which models your key has access to:*
```bash
python list_models.py
```
*If your diagnostic lists a model other than `gemini-1.5-flash-latest`, update the constructor inside `backend/agent.py` at line 68 with the active model string.*

---

## 🏃 Running the Application

To run the full stack, you need to launch the backend and frontend servers in separate terminals:

### Step 1: Start the Backend (FastAPI)
```bash
uvicorn backend.app:app --reload --port 8000
```
*The backend API documentation is now interactive and visible at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).*

### Step 2: Start the Streamlit Frontend Dashboard
In a new terminal (with active virtual environment):

streamlit run frontend/app.py

*Your browser will automatically open [http://localhost:8501](http://localhost:8501) with the web application.*

---

## 📋 Evaluation Walkthrough Scenarios

To demonstrate the agent's logic during your Loom video walkthrough, you can execute these three standardized scenarios. Use the **🔄 Clear Chat & Start New Session** button on the sidebar between tests to clear the states.

### Scenario 1: Standard Auto-Approval (Ideal Case)
* **Goal**: Show the agent successfully retrieving database details, calculating date eligibility, checking criteria, and executing the refund.
* **Customer**: Alice Smith (`alice@email.com`), order `ORD-1001`.
* **Input to Type**: `"Hi, I'm Alice. I want to request a refund for my wireless headphones, order number ORD-1001."`
* **Behind the Scenes**:
  1. Agent executes `lookup_order` for `ORD-1001`.
  2. Verifies the delivery date (`2026-06-10`) is within the 30-day policy limit of the system date (`2026-06-20`).
  3. Verifies item condition is "unopened" and not a final sale.
  4. Triggers the database update tool `process_refund_payment`.
  5. Confirms completion to Alice.

### Scenario 2: Policy Denied ("Holding the Line")
* **Goal**: Show the agent successfully protecting business guidelines by refusing a late return.
* **Customer**: Bob Jones (`bob@email.com`), order `ORD-1002`.
* **Input to Type**: `"Hello, my name is Bob. Can I return order ORD-1002?"`
* **Behind the Scenes**:
  1. Agent executes `lookup_order` for `ORD-1002`.
  2. Detects the delivery date was `2026-04-15`.
  3. Calculates the delta against `2026-06-20` is greater than 30 days.
  4. Formulates a polite, firm refusal stating the timeline violation, and avoids calling `process_refund_payment`.

### Scenario 3: Ceiling Guardrail & Human Escalation
* **Goal**: Show the agent halting a high-value regular-tier transaction and routing it to a manager.
* **Customer**: Oscar Martinez (`oscar@email.com`), order `ORD-1015`.
* **Input to Type**: `"Hi, my name is Oscar Martinez. Can I get a refund for order ORD-1015? My email is oscar@email.com."`
* **Behind the Scenes**:
  1. Agent executes `lookup_order` for `ORD-1015`.
  2. Confirms delivery is within 30 days and unopened, but notes the price is `$299.99` and Oscar is a **Regular** tier customer.
  3. Evaluates Rule 4, which limits Regular automated approvals to `$200.00`.
  4. Halts the payout execution and responds that it is generating an escalation ticket to a human manager.
