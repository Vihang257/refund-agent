# backend/crm.py
import json
import os
from typing import Optional, Dict, Any, List

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "crm_db.json")

def load_db() -> List[Dict[str, Any]]:
    """Loads the database from the JSON file."""
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Database file not found at {DB_PATH}")
    with open(DB_PATH, "r") as f:
        return json.load(f)

def save_db(data: List[Dict[str, Any]]) -> None:
    """Saves the database to the JSON file."""
    with open(DB_PATH, "w") as f:
        json.dump(data, f, indent=2)

def get_customer_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Fetches a customer profile using their email address (case-insensitive)."""
    db = load_db()
    for customer in db:
        if customer["email"].strip().lower() == email.strip().lower():
            return customer
    return None

def get_order_details(order_id: str) -> Optional[Dict[str, Any]]:
    """
    Searches across all customer profiles to retrieve a specific order.
    Returns the order dict along with the associated customer's tier, email, and lifetime refunds.
    """
    db = load_db()
    for customer in db:
        for order in customer["orders"]:
            if order["order_id"].strip().upper() == order_id.strip().upper():
                # Return the order details merged with key customer context
                return {
                    **order,
                    "customer_name": customer["name"],
                    "customer_email": customer["email"],
                    "customer_tier": customer["tier"],
                    "lifetime_refunds_claimed": customer["lifetime_refunds"]
                }
    return None

def execute_refund(order_id: str) -> Dict[str, Any]:
    """
    Applies the refund status to the order in the database
    and increments the customer's lifetime refund tracker.
    """
    db = load_db()
    for customer in db:
        for order in customer["orders"]:
            if order["order_id"].strip().upper() == order_id.strip().upper():
                if order["status"] == "refunded":
                    return {"success": False, "message": f"Order {order_id} has already been refunded."}
                
                # Apply changes
                order["status"] = "refunded"
                customer["lifetime_refunds"] += order["price"]
                save_db(db)
                return {
                    "success": True, 
                    "message": f"Successfully processed refund of ${order['price']} for order {order_id}."
                }
    return {"success": False, "message": f"Order {order_id} not found."}