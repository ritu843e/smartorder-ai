"""Web server: exposes everything as REST APIs and serves the web page."""
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

import commerce
from ai import agent, catalog, llm, order_parser, rag, support


def load_env_file(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")):
    """Read KEY=value lines from .env so you do not have to type them each time."""
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                if "=" in line and not line.lstrip().startswith("#"):
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip().strip('"'))


load_env_file()
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB uploads
commerce.init_db()


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise commerce.OrderError("Send a JSON object.")
    return data


def required_text(data, key):
    value = str(data.get(key) or "").strip()
    if not value:
        raise commerce.OrderError(f"'{key}' is required.")
    return value[:8000]


@app.errorhandler(commerce.OrderError)
def business_error(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(HTTPException)
def http_error(error):
    return jsonify(error=error.description), error.code


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    return jsonify(status="ok", ai_mode="gemini" if llm.enabled() else "offline")


@app.get("/api/products")
def api_products():
    return jsonify(commerce.products())


@app.get("/api/search")
def api_search():
    return jsonify(catalog.find_products(required_text(request.args, "q")))


@app.post("/api/chat")
def api_chat():
    return jsonify(agent.handle(required_text(body(), "message")))


@app.post("/api/compare")
def api_compare():
    skus = body().get("skus")
    if not isinstance(skus, list):
        raise commerce.OrderError("'skus' must be a list.")
    return jsonify(catalog.compare(skus))


@app.post("/api/extract-order")
def api_extract():
    upload = request.files.get("file")
    if upload:
        text = order_parser.read_file(upload.filename or "", upload.read())
    else:
        text = required_text(body(), "text")
    return jsonify(order_parser.parse(text))


@app.post("/api/quote")
def api_quote():
    data = body()
    return jsonify(commerce.quote(data.get("lines"), data.get("city", "Jaipur")))


@app.post("/api/orders")
def api_create_order():
    data = body()
    return jsonify(commerce.create_order(data.get("customer"), data.get("lines"), data.get("city", "Jaipur"))), 201


@app.get("/api/orders")
def api_orders():
    return jsonify(commerce.list_orders())


@app.post("/api/orders/<int:order_id>/advance")
def api_advance(order_id):
    return jsonify(commerce.advance_order(order_id))


@app.post("/api/policy")
def api_policy():
    return jsonify(rag.answer(required_text(body(), "question")))


@app.post("/api/describe")
def api_describe():
    return jsonify(catalog.describe(required_text(body(), "sku")))


@app.post("/api/ticket")
def api_ticket():
    return jsonify(support.triage(required_text(body(), "text")))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
