"""Product discovery, comparison and content generation."""
import json
import re

import commerce
from . import llm, search


def product_text(p):
    return f"{p['name']}. {p['category']}. {p['description']}"


def max_price_in(query):
    """Find 'under 10,000' / 'below Rs 500' in a sentence."""
    m = re.search(r"(?:under|below|less than|within|budget(?: of)?)\s*(?:rs\.?|inr|₹)?\s*([\d,]+)", query, re.I)
    return int(m.group(1).replace(",", "")) if m and m.group(1).strip(",") else None


def find_products(query, top_k=4):
    limit = max_price_in(query)
    items = [p for p in commerce.products() if limit is None or p["price"] <= limit]
    if not items:
        return []
    ranked = search.rank(query, [product_text(p) for p in items], top_k)
    return [dict(items[i], score=score) for i, score in ranked]


def compare(skus):
    items = [commerce.get_product(s) for s in skus]
    if len(items) < 2 or not all(items):
        raise commerce.OrderError("Give two or more valid product codes.")
    fields = sorted({k for p in items for k in p["specs"]})
    table = [["Feature"] + [p["sku"] for p in items],
             ["Name"] + [p["name"] for p in items],
             ["Price (Rs)"] + [p["price"] for p in items],
             ["In stock"] + [p["total_stock"] for p in items]]
    table += [[f] + [p["specs"].get(f, "not listed") for p in items] for f in fields]
    advice = llm.ask("Compare these industrial products for a buyer in under 80 words. "
                     "Use ONLY this data and do not invent specifications.\n" + json.dumps(items))
    if not advice:
        cheapest = min(items, key=lambda p: p["price"])
        advice = f"{cheapest['sku']} is the lowest priced option. Check the table for the specification differences."
    return {"table": table, "advice": advice}


def describe(sku):
    """Merchandising: product description + SEO title, built from catalog data only."""
    p = commerce.get_product(sku)
    if not p:
        raise commerce.OrderError("Unknown product code.")
    facts = {k: p[k] for k in ("name", "category", "description", "specs")}
    result = llm.ask("Write e-commerce content from ONLY these facts. Return JSON with keys "
                     "description (max 60 words), seo_title (max 60 characters), keywords (list of 5).\n"
                     + json.dumps(facts), as_json=True)
    if result and {"description", "seo_title", "keywords"} <= result.keys():
        return result
    specs = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in p["specs"].items())
    return {"description": f"{p['name']}. {p['description']} Key specifications: {specs}.",
            "seo_title": f"{p['name']} | {p['category']}"[:60],
            "keywords": [p["category"].lower(), p["name"].lower(), p["sku"].lower()]}
