"""The agent: understands a message, picks a TOOL, runs it, replies.

Safety rule: the agent can search and prepare drafts, but it can never place an
order by itself. Only the buyer's 'Confirm order' button does that.
"""
import json
import re

import commerce
from . import catalog, llm, order_parser, rag

TOOLS = {
    "search": "find or recommend products",
    "order": "buyer wants to order or buy items with quantities",
    "status": "ask where an order is",
    "compare": "compare two product codes",
    "policy": "questions on returns, warranty, delivery, payment, discount, cancellation",
}


def choose_tool_offline(message):
    low = message.lower()
    if re.search(r"\bso-\d+\b", low) or re.search(r"(where|status|track).*order|order.*(status|where)", low):
        return "status"
    if "compare" in low:
        return "compare"
    if re.search(r"return|refund|send back|warranty|guarantee|deliver(y| time)|payment|pay |credit|discount|cancel", low) \
            and not re.search(r"\b(order|buy|need|send)\b\s+\d+", low):
        return "policy"
    if re.search(r"\b(order|buy|need|send|purchase)\b", low) and order_parser.split_requests(message):
        return "order"
    return "search"


def choose_tool(message):
    result = llm.ask("Pick one tool for the user message. Tools: " + json.dumps(TOOLS) +
                     f'\nReturn JSON {{"tool": "name"}}.\nMessage: {message}', as_json=True)
    if result and result.get("tool") in TOOLS:
        return result["tool"]
    return choose_tool_offline(message)


def handle(message):
    tool = choose_tool(message)
    if tool == "status":
        m = re.search(r"so-(\d+)", message, re.I)
        orders = commerce.list_orders()
        if m:
            orders = [o for o in orders if o["order_no"] == f"SO-{m.group(1)}"]
        if not orders:
            return {"tool": tool, "reply": "I could not find that order."}
        o = orders[0]
        return {"tool": tool, "reply": f"{o['order_no']} for {o['customer']} is {o['status']}. Total Rs {o['total']:,.2f}."}
    if tool == "compare":
        skus = [p["sku"] for p in commerce.products()
                if re.search(rf"(?<![\w-]){re.escape(p['sku'])}(?![\w-])", message, re.I)]
        if len(skus) < 2:
            return {"tool": tool, "reply": "Give me two product codes, for example: compare PMP-C100 and PMP-C300"}
        result = catalog.compare(skus)
        return {"tool": tool, "reply": result["advice"], "table": result["table"]}
    if tool == "policy":
        result = rag.answer(message)
        return {"tool": tool, "reply": result["answer"], "sources": result["sources"]}
    if tool == "order":
        draft = order_parser.parse(message)
        if draft["lines"]:
            reply = "I prepared a draft order. Check it, then press Confirm."
        else:
            reply = "I could not match the products. Please use the product codes."
        return {"tool": tool, "reply": reply, "draft": draft}
    found = catalog.find_products(message)
    reply = "Here are the closest products:" if found else "No matching product found. Try other words or a higher budget."
    return {"tool": "search", "reply": reply, "products": found}
