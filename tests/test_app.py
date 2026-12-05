import io
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["GEMINI_API_KEY"] = ""  # tests always run offline

import app as web  # noqa: E402
from ai import llm  # noqa: E402


class SmartOrderTests(unittest.TestCase):
    def setUp(self):
        self.client = web.app.test_client()

    def post(self, path, data):
        return self.client.post(path, json=data)

    def test_health_and_home(self):
        self.assertEqual(self.client.get("/health").json["ai_mode"], "offline")
        with self.client.get("/") as r:
            self.assertEqual(r.status_code, 200)

    def test_search_by_meaning_and_budget(self):
        r = self.client.get("/api/search?q=something to measure dimensions").json
        self.assertEqual(r[0]["sku"], "TLS-VC150")
        r = self.client.get("/api/search?q=pump under 10,000").json
        self.assertTrue(r and all(p["price"] <= 10000 for p in r))

    def test_email_extraction(self):
        r = self.post("/api/extract-order", {"text": "Please send 50 units of BRG-6205 and 3 motors 5 HP to Jaipur."}).json
        self.assertEqual([(x["sku"], x["qty"]) for x in r["lines"]], [("BRG-6205", 50), ("MTR-IE3-5", 3)])
        self.assertEqual(r["city"], "Jaipur")

    def test_ambiguous_item_is_not_guessed(self):
        r = self.post("/api/extract-order", {"text": "send 4 bearings"}).json
        self.assertEqual(r["lines"], [])
        self.assertEqual(len(r["unmatched"]), 1)

    def test_sample_files(self):
        for name in ("purchase_order.csv", "purchase_order.pdf", "email_order.txt"):
            with open(os.path.join(ROOT, "samples", name), "rb") as f:
                data = f.read()
            r = self.client.post("/api/extract-order", data={"file": (io.BytesIO(data), name)})
            self.assertEqual(r.status_code, 200, name)
            self.assertGreaterEqual(len(r.json["lines"]), 2, name)
            self.assertEqual(r.json["unmatched"], [], name)

    def test_out_of_stock_gives_alternative(self):
        r = self.post("/api/quote", {"lines": [{"sku": "VLV-GT50", "qty": 5}]}).json
        self.assertFalse(r["can_order"])
        self.assertEqual(r["lines"][0]["alternatives"][0]["sku"], "VLV-GT50S")
        self.assertEqual(self.post("/api/orders", {"customer": "X", "lines": [{"sku": "VLV-GT50", "qty": 5}]}).status_code, 400)

    def test_order_split_stock_and_status(self):
        before = web.commerce.get_product("BRG-6205")["total_stock"]
        r = self.post("/api/orders", {"customer": "Demo Co", "city": "Jaipur", "lines": [{"sku": "BRG-6205", "qty": 150}]})
        self.assertEqual(r.status_code, 201)
        order = r.json
        self.assertEqual(len(order["lines"][0]["fulfilment"]), 2)
        self.assertEqual(order["lines"][0]["discount_pct"], 10)
        self.assertEqual(web.commerce.get_product("BRG-6205")["total_stock"], before - 150)
        self.assertEqual(self.post(f"/api/orders/{order['id']}/advance", {}).json["status"], "PACKED")
        reply = self.post("/api/chat", {"message": f"where is {order['order_no']}?"}).json
        self.assertIn("PACKED", reply["reply"])

    def test_bad_input(self):
        for lines in ([], [{"sku": "BRG-6205", "qty": -1}], [{"sku": "NOPE", "qty": 1}], "abc"):
            self.assertEqual(self.post("/api/quote", {"lines": lines}).status_code, 400)
        self.assertEqual(self.post("/api/chat", {}).status_code, 400)

    def test_agent_tools(self):
        cases = {"can I send back a motor?": "policy", "compare PMP-C100 and PMP-C300": "compare",
                 "I need 60 BRG-6205 and 10 brass ball valves": "order", "show me pumps": "search",
                 "where is my order?": "status"}
        for message, tool in cases.items():
            self.assertEqual(self.post("/api/chat", {"message": message}).json["tool"], tool, message)

    def test_policy_content_and_ticket(self):
        self.assertIn("Returns", self.post("/api/policy", {"question": "can I send back a motor?"}).json["sources"])
        self.assertTrue(self.post("/api/describe", {"sku": "PMP-C100"}).json["seo_title"])
        t = self.post("/api/ticket", {"text": "Urgent: payment deducted twice"}).json
        self.assertEqual((t["category"], t["priority"]), ("Payment", "High"))

    def test_gemini_mode_with_fake_server(self):
        """Checks the request/response handling without calling Google."""
        reply = mock.Mock()
        reply.json.return_value = {"candidates": [{"content": {"parts": [{"text": '{"lines":[{"phrase":"pumps","quantity":2,"sku":"PMP-C100"}]}'}]}}]}
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}), mock.patch.object(llm.requests, "post", return_value=reply):
            r = self.post("/api/extract-order", {"text": "two pumps please"}).json
        self.assertEqual((r["engine"], r["lines"][0]["sku"]), ("llm", "PMP-C100"))

    def test_llm_failure_falls_back(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake"}), \
                mock.patch.object(llm.requests, "post", side_effect=llm.requests.ConnectionError("down")):
            r = self.post("/api/extract-order", {"text": "send 5 BRG-6205"}).json
        self.assertEqual(r["engine"], "offline rules")


if __name__ == "__main__":
    unittest.main()
