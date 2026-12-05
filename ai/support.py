"""Operations: automatic support ticket triage."""
from . import llm

RULES = [("Payment", ["payment", "paid", "refund", "invoice", "upi"]),
         ("Delivery", ["deliver", "late", "delayed", "shipment", "tracking"]),
         ("Product quality", ["broken", "damaged", "defect", "noise", "leak", "wrong item", "vibration"]),
         ("Website", ["error", "login", "page", "checkout", "crash"])]


def triage(text):
    result = llm.ask('Classify this support ticket. Return JSON {"category": "Payment|Delivery|Product quality|Website|Other",'
                     f' "priority": "High|Medium|Low", "summary": "one line"}}\nTicket: {text[:3000]}', as_json=True)
    if result and {"category", "priority", "summary"} <= result.keys():
        return result
    low = text.lower()
    category = next((name for name, words in RULES if any(w in low for w in words)), "Other")
    urgent = any(w in low for w in ["urgent", "stopped", "down", "twice", "immediately", "crash"])
    priority = "High" if urgent else ("Low" if category == "Other" else "Medium")
    return {"category": category, "priority": priority, "summary": text.strip().split("\n")[0][:120]}
