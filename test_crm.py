# test_crm.py
from backend.crm import get_customer_by_email, get_order_details

# Test lookup by Email
cust = get_customer_by_email("alice@email.com")
print("Customer lookup matches:", cust["name"] if cust else "Not Found")

# Test lookup by Order ID
ord_detail = get_order_details("ORD-1002")
print("Order lookup item:", ord_detail["item_name"] if ord_detail else "Not Found")