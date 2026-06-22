# backend/agent.py
import os
from typing import TypedDict, Annotated, Sequence, Dict, Any, List
from datetime import datetime

# ==========================================
# CONFIGURATION: Paste your Gemini API Key here
# ==========================================
GEMINI_API_KEY = "GEMINI_API_KEY_HERE" 

# Programmatically set the API keys so they are accessible to the libraries
if GEMINI_API_KEY and GEMINI_API_KEY != "PASTE_YOUR_GEMINI_API_KEY_HERE":
    os.environ["GOOGLE_API_KEY"] = GEMINI_API_KEY
    os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY

from langchain_core.messages import BaseMessage, SystemMessage, AIMessage, ToolMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

# Import our CRM data access layer
from backend.crm import get_customer_by_email, get_order_details, execute_refund

# ==========================================
# 1. State Definition
# ==========================================
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    logs: Annotated[List[str], lambda x, y: x + y]

# ==========================================
# 2. Tool Implementations
# ==========================================
@tool
def lookup_customer(email: str) -> str:
    """Retrieves a customer's CRM profile details (tier, lifetime refund totals) using their email."""
    profile = get_customer_by_email(email)
    if not profile:
        return f"No customer found matching the email: {email}"
    return f"Customer Profile found:\nName: {profile['name']}\nTier: {profile['tier']}\nLifetime refunds claimed: ${profile['lifetime_refunds']}"

@tool
def lookup_order(order_id: str) -> str:
    """Retrieves order details (date, item, price, delivery condition, final sale status, and buyer context)."""
    order = get_order_details(order_id)
    if not order:
        return f"Order ID {order_id} not found."
    return (
        f"Order Details:\n"
        f"ID: {order['order_id']}\n"
        f"Item: {order['item_name']}\n"
        f"Price: ${order['price']}\n"
        f"Delivery Date: {order['delivery_date']}\n"
        f"Status: {order['status']}\n"
        f"Condition: {order['condition']}\n"
        f"Is Final Sale: {order['is_final_sale']}\n"
        f"Customer Email: {order['customer_email']}\n"
        f"Customer Tier: {order['customer_tier']}\n"
        f"Customer Lifetime Refunds Claimed: ${order['lifetime_refunds_claimed']}"
    )

@tool
def process_refund_payment(order_id: str) -> str:
    """Executes the refund action, marking the order refunded and updating the CRM database ledger."""
    result = execute_refund(order_id)
    if result["success"]:
        return f"SUCCESS: {result['message']}"
    return f"FAILED: {result['message']}"

# Bundle our tools together
tools_list = [lookup_customer, lookup_order, process_refund_payment]
tools_by_name = {tool.name: tool for tool in tools_list}

# ==========================================
# 3. Gemini Model Setup with Tool Binding
# ==========================================
# Verify that the API key was successfully set before initializing
if not os.getenv("GOOGLE_API_KEY"):
    raise ValueError(
        "API Key is missing. Please paste your Gemini API key in backend/agent.py "
        "at line 8 or set the GOOGLE_API_KEY environment variable."
    )

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash",
    temperature=0.0
)

# Bind the tools directly to Gemini
llm_with_tools = llm.bind_tools(tools_list)

# ==========================================
# 4. Agent Nodes & Routing Logic
# ==========================================
def agent_node(state: AgentState) -> Dict[str, Any]:
    """Evaluates conversation history and outputs either conversational chat or a tool call request."""
    system_prompt = SystemMessage(content=(
        "You are an expert E-Commerce Customer Support Agent specializing in processing refunds.\n"
        "Your priority is verifying requests strictly against the Refund Policy.\n\n"
        "CURRENT DATE: 2026-06-20\n\n"
        "REFUND POLICY COMPLIANCE INSTRUCTIONS:\n"
        "1. Identify the customer: If you do not have their email or Order ID, ask for them politely.\n"
        "2. Retrieve details: Call 'lookup_order' to investigate purchase timelines and limits.\n"
        "3. Evaluate Rule 1 (Timeframe): Is the delivery date within 30 days of 2026-06-20? If past 30 days, deny the refund.\n"
        "4. Evaluate Rule 2 (Condition): Is the item 'unopened' or 'damaged_on_arrival'? If opened (and not damaged), deny.\n"
        "5. Evaluate Rule 3 (Final Sale): If the order item is marked 'is_final_sale': true, deny the refund immediately.\n"
        "6. Evaluate Rule 4 (Limits):\n"
        "   - VIP Tier: Auto-approve refunds only if order value is under $100.00.\n"
        "   - Regular Tier: Process refunds up to $200.00. If the value is above $200.00, do NOT call 'process_refund_payment'. "
        "Politely state that because of high value, you are escalating their ticket to a human manager.\n"
        "7. Evaluate Rule 5 (Abuse): If the customer's lifetime refund total exceeds $300.00 (or if this refund would push them over $300.00), deny the refund.\n\n"
        "CRITICAL EXECUTION RULE:\n"
        "Never approve or say a refund is complete without first successfully executing the 'process_refund_payment' tool.\n"
        "If policies are violated, hold the line politely but firmly. State the exact policy criteria that failed."
    ))

    messages = [system_prompt] + list(state["messages"])
    response = llm_with_tools.invoke(messages)
    
    log_entry = []
    if response.tool_calls:
        for tc in response.tool_calls:
            log_entry.append(f"[AGENT THINKING] Decided to execute tool '{tc['name']}' with args: {tc['args']}\n")
    else:
        log_entry.append(f"[AGENT RESPONDING] Sending message to customer.\n")
        
    return {
        "messages": [response],
        "logs": log_entry
    }

def tool_executor_node(state: AgentState) -> Dict[str, Any]:
    """Intercepts tool calls generated by Gemini and runs the corresponding python functions."""
    last_message = state["messages"][-1]
    tool_messages = []
    log_entries = []
    
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            
            if tool_name in tools_by_name:
                output = tools_by_name[tool_name].invoke(tool_args)
            else:
                output = f"Error: Tool '{tool_name}' is not registered."
                
            log_entries.append(f"[TOOL EXECUTED] '{tool_name}' returned: {output}\n")
            
            tool_messages.append(ToolMessage(
                content=str(output),
                tool_call_id=tool_call["id"],
                name=tool_name
            ))
            
    return {
        "messages": tool_messages,
        "logs": log_entries
    }

def should_continue(state: AgentState):
    """Decides whether the workflow should route to executing tools or terminate the loop."""
    last_message = state["messages"][-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "__end__"

# ==========================================
# 5. Graph Architecture Assembly
# ==========================================
workflow = StateGraph(AgentState)

workflow.add_node("agent", agent_node)
workflow.add_node("tools", tool_executor_node)

workflow.add_edge(START, "agent")
workflow.add_conditional_edges(
    "agent",
    should_continue,
    {
        "tools": "tools",
        "__end__": END
    }
)
workflow.add_edge("tools", "agent")

agent_graph = workflow.compile()