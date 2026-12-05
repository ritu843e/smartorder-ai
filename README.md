# SmartOrder AI: practice project for an AI Commerce hackathon

## 1. Problem statement

> Business buyers of industrial parts send orders as emails, PDFs and spreadsheets, and staff retype them by hand.
> This is slow and causes mistakes. Build an AI assistant that helps a buyer **find products**, **create orders from
> plain language or documents**, **handle exceptions** such as no stock, **track orders** and **answer policy questions**,
> with a human confirming every order.

All products, prices, stock and policies here are **made-up demo data**.

### Other problem statements you can practise with this code

| Problem statement | Start from | What you would add |
|---|---|---|
| Conversational retail sales agent (similar to EY Techathon 6.0, Retail) | `ai/agent.py` | chat memory, recommendation and payment tools |
| Personalised shopping bot, e.g. "vegan snacks under Rs 300" | `ai/catalog.py` | new catalog, user preferences |
| B2B email-to-order intake | `ai/order_parser.py` | real inbox, approval screen, ERP call |
| Support copilot and ticket automation | `ai/rag.py`, `ai/support.py` | more documents, ticket list, routing |
| Catalog enrichment and SEO content | `ai/catalog.py` (`describe`) | bulk CSV processing, review step |
| Smart fulfilment across warehouses | `commerce.py` (`allocate`) | distance, cost, more warehouses |
| Spare-parts ordering from a maintenance alert (suits a mechanical background) | `/api/orders` | map a flagged fault to a part, create a draft |

## 2. How it fits together

```
Browser (static/index.html + app.js)          FRONTEND
        |  REST calls (JSON)
app.py (Flask)                                API LAYER
        |
        +-- ai/agent.py ---- picks a tool ----------------+   AGENT
        |      +-- ai/catalog.py       search, compare, content
        |      +-- ai/order_parser.py  email / PDF / CSV -> order draft
        |      +-- ai/rag.py           policy question answering
        |      +-- order status
        |   ai/support.py              ticket triage (own screen)
        |   ai/search.py               embeddings or TF-IDF
        |   ai/llm.py ------------------> Gemini API (optional)
        |
commerce.py  catalog, pricing, discount, tax, stock, orders   COMMERCE + OMS
        |
data/products.json + SQLite file (smartorder.db)              DATA
```

### Follow one order through the code

Type: `I need 60 BRG-6205 and 10 brass ball valves to Jaipur`

| Step | What happens | File / function |
|---|---|---|
| 1 | Browser sends `POST /api/chat` | `static/app.js` |
| 2 | Flask checks the input | `app.py` `api_chat` |
| 3 | Agent decides the tool is `order` | `ai/agent.py` `choose_tool` |
| 4 | Text becomes (quantity, product) pairs | `ai/order_parser.py` `parse` |
| 5 | Phrases are matched to catalog codes | `match_product` |
| 6 | Browser asks for a price: `POST /api/quote` | `commerce.py` `quote` |
| 7 | Discount, GST, stock check, warehouse split | `discount_rate`, `allocate` |
| 8 | **You** press Confirm: `POST /api/orders` | `create_order` |
| 9 | Server re-checks, reduces stock, saves order | SQLite transaction |
| 10 | "Where is my order?" reads the status | `ai/agent.py` |

Key idea: **the AI only suggests. Normal code checks price and stock. A human confirms.**

## 3. Run it on your computer

You need Python 3.10 or newer (https://www.python.org/downloads/). On Windows tick **Add Python to PATH** while installing.

1. Unzip the folder, for example to `Documents\smartorder-ai`.
2. Open that folder in VS Code, then **Terminal > New Terminal**. Check that `dir` (or `ls`) shows `app.py`.
3. Create a private Python environment and install the libraries.

Windows:
```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

Mac / Linux:
```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

4. Open http://127.0.0.1:5000 in your browser. Keep the terminal open. Press `Ctrl+C` to stop.

Next time you only need the last command.

### Run the tests
```
.venv\Scripts\python -m unittest discover -s tests -v      (Windows)
.venv/bin/python -m unittest discover -s tests -v          (Mac / Linux)
```
The last line should say `OK`.

## 4. Five-minute demo script

| Do this | Concept shown |
|---|---|
| Assistant: `something to measure dimensions` | Product discovery / semantic search |
| `I need 60 BRG-6205 and 10 brass ball valves to Jaipur` | Natural language ordering, bulk discount |
| `order 5 VLV-GT50`, then press **Use VLV-GT50S** | Exception resolution |
| `compare PMP-C100 and PMP-C300` | Product comparison from real catalog data |
| `can I send back a motor?` | RAG with source |
| Order from document: upload `samples/purchase_order.pdf` | Intelligent order capture |
| Confirm the order, open **Orders**, move status, ask `where is my order?` | OMS and order status copilot |
| Catalog: **Write content** | AI content and SEO generation |
| Support: **Analyse ticket** | Support ticket automation |

## 5. Turn on the real AI (optional)

1. Create a key in Google AI Studio (https://aistudio.google.com/apikey). Check the current free limits there.
2. Copy `.env.example` to a new file named `.env` (not `.env.txt`).
3. Write `GEMINI_API_KEY=your_key_here` and save.
4. Stop the app (`Ctrl+C`) and start it again. The header shows **Gemini key set**.

| Feature | Offline mode | With Gemini |
|---|---|---|
| Search | word matching (TF-IDF) + small synonym list; **not true semantic search** | embeddings |
| Choosing a tool | keyword rules | LLM |
| Reading emails | patterns such as `5 units of X` | LLM, handles freer text |
| Policy answers | shows the best matching section | writes an answer from it |
| Content, comparison, tickets | templates and rules | LLM |

If a Gemini call fails, the app falls back to offline logic and prints a warning in the terminal.
"Gemini key set" only means a key was found, so read the terminal to confirm calls succeed.
Model names change: if you see a 404, set `GEMINI_MODEL` in `.env` to a current one from the Gemini docs.
Do not send real or confidential company data to a free API.

## 6. Deploy it on the internet

### A. Put the code on GitHub
1. Create a free account at github.com and an empty repository named `smartorder-ai`.
2. In the project terminal (Git must be installed):
```
git init
git add .
git commit -m "SmartOrder AI"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/smartorder-ai.git
git push -u origin main
```
3. Check on GitHub that `.env` is **not** there. If you upload by drag and drop instead, never upload `.env`.
4. The **Actions** tab runs the tests automatically (that is CI with GitHub Actions).

### B. Host on Render
1. Sign in at render.com with GitHub.
2. **New > Web Service**, choose your repository.
3. Settings:
   - Language: `Python 3`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120`
   - Instance type: Free
4. Optional: add the environment variable `GEMINI_API_KEY`.
5. Deploy, then open `https://YOUR-APP.onrender.com/health`. You should see `"status":"ok"`.

Free plan limits (https://render.com/docs/free): the service sleeps after 15 minutes without traffic and takes about
a minute to wake, and **the SQLite file is erased** on restart or redeploy. Open the site a few minutes before a demo.

This demo has **no login**. Anyone with the link can see and create orders and use your AI quota.
Do not put real data in it, and remove the key or delete the service after the hackathon.

### C. Docker (optional, needs Docker Desktop)
```
docker build -t smartorder .
docker run -p 5000:5000 smartorder
```

## 7. Common errors

| Error | Fix |
|---|---|
| `python is not recognized` | Try `py` instead of `python`, or reinstall with Add to PATH |
| `No module named flask` | Run the install command again and start with the `.venv` python |
| `can't open file ... app.py` | Your terminal is in the wrong folder. `cd` into `smartorder-ai` |
| `Address already in use` | Another copy is running. Close it, or put `PORT=5001` in `.env` and open port 5001 |
| Page looks old after editing | Restart the app, then press `Ctrl+F5` |
| `pip install` fails | Check internet; run `.venv\Scripts\python -m pip install --upgrade pip` and retry |
| Want fresh stock and no orders | Stop the app, delete `smartorder.db`, start again |
| Changed price or product in `products.json` | Prices update on refresh. For stock changes also delete `smartorder.db` |

## 8. Job description to project

| JD item | Here | Real-world version |
|---|---|---|
| HCL Commerce / Adobe Commerce | `commerce.py` (small stand-in) | the commerce platform |
| OMS (Sterling, Fluent, Manhattan) | orders, status, warehouse split | dedicated OMS |
| ERP, CRM, PIM, payment, tax | not built; GST is a fixed demo rate; `products.json` acts like a tiny PIM | separate systems via APIs |
| REST APIs, API-first | `app.py` | same idea |
| GraphQL, microservices | not built (this is one app) | split into services |
| Java / Spring Boot | Python / Flask instead | Java services |
| React / Angular / Next.js | plain HTML, CSS, JavaScript | a framework |
| LLM, prompt engineering | prompts in `ai/*.py` | same |
| RAG, vector database | `ai/rag.py`; vectors kept in memory | pgvector, Pinecone, etc. |
| Agentic AI, MCP | simple tool-picking agent, one tool per message; MCP not built | multi-step agents, MCP servers |
| LangChain, Semantic Kernel | not used, so you can see the raw steps | orchestration frameworks |
| Docker, CI/CD, cloud | `Dockerfile`, `ci.yml`, Render | Kubernetes, Azure, AWS |

## 9. What to learn next (suggested order)

1. **Day 1:** run it, do the demo script, read the "follow one order" table with the code open.
2. **Day 2:** `commerce.py` and `app.py`. Exercise: add a product, then add a third discount level.
3. **Day 3:** `ai/llm.py` and the prompts. Exercise: add your key and improve one prompt.
4. **Day 4:** `ai/search.py` and `ai/rag.py`. Exercise: add a policy section and ask about it.
5. **Day 5:** `ai/agent.py`. Exercise: add a `cancel order` tool that asks for confirmation.
6. **Day 6:** deploy, and rehearse a 3-minute pitch.

If your hackathon is sooner, do Day 1 and Day 6, then read `ai/agent.py`.

## 10. Questions judges may ask

- **How do you stop the AI inventing products or prices?** Codes are checked against the catalog, and prices come only from `commerce.py`.
- **Can the AI place an order alone?** No. It makes a draft; a person confirms.
- **What if the LLM is down?** Offline fallback.
- **What about prompt injection in an email?** The prompt marks it as data, and the model has no ability to order, but the draft must still be reviewed.
- **How would you scale?** Real commerce platform and OMS, PostgreSQL with pgvector, authentication, logging, separate services.
- **What are the limits?** Small demo catalog, no login, no payment, no OCR for scanned PDFs, no chat memory, simple offline matching.
