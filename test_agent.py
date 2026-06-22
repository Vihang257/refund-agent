# test_agent.py
import os
from langchain_core.messages import HumanMessage
from backend.agent import agent_graph

# Make sure you have your key exported in your environment terminal:
# export GEMINI_API_KEY="AIzaSy..."
if not os.getenv("GEMINI_API_KEY"):
    raise ValueError("Please set the GEMINI_API_KEY environment variable before running.")

def test_run():
    # Bob (ORD-1002) was delivered on April 15, 2026. Today is June 20, 2026 (over 30 days).
    # The agent should call lookup_order, determine it violates policy, and politely deny.
    initial_state = {
        "messages": [
            HumanMessage(content="Hello, I would like to get a refund for order ORD-1002 please.")
        ],
        "logs": []
    }
    
    print("--- Running Refund Agent via Gemini ---")
    final_state = agent_graph.invoke(initial_state)
    
    print("\n--- AGENT RESPONDED ---")
    print(final_state["messages"][-1].content)
    
    print("\n--- ADMIN REASONING LOGS ---")
    for log in final_state["logs"]:
        print(log.strip())

if __name__ == "__main__":
    test_run()