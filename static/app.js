// Frontend: calls the REST APIs and shows the results. (React would do the same job.)
const $ = (id) => document.getElementById(id);
let cart = [], city = "Jaipur";

// Makes an element. Text is added safely (no innerHTML), so user text cannot inject code.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

async function api(path, data) {
  const options = {};
  if (data instanceof FormData) Object.assign(options, { method: "POST", body: data });
  else if (data !== undefined) Object.assign(options, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  const response = await fetch(path, options);
  const result = await response.json().catch(() => ({ error: "Server error. Look at the terminal." }));
  if (!response.ok) throw new Error(result.error);
  return result;
}

// Show errors on screen instead of failing silently.
const safe = (fn) => async (...args) => { try { await fn(...args); } catch (e) { alert(e.message); } };

const button = (label, onclick) => el("button", { type: "button", textContent: label, onclick: safe(onclick) });

function table(rows) {
  return el("div", { className: "scroll" }, el("table", {}, ...rows.map((r) => el("tr", {}, ...r.map((c) => el("td", { textContent: c }))))));
}

function productCard(p, withContent) {
  return el("div", { className: "card" },
    el("strong", { textContent: p.name }),
    el("div", { className: "tag", textContent: `${p.sku} · ${p.category} · stock ${p.total_stock}` }),
    el("p", { textContent: p.description }),
    el("div", { className: "row" },
      el("b", { textContent: `Rs ${p.price}` }),
      button("Add", async () => addLines([{ sku: p.sku, qty: 1 }])),
      withContent ? button("Write content", async () => {
        const c = await api("/api/describe", { sku: p.sku });
        $("content").hidden = false;
        $("content").textContent = `SEO title: ${c.seo_title}\n\n${c.description}\n\nKeywords: ${c.keywords.join(", ")}`;
        $("content").scrollIntoView();
      }) : null));
}

async function addLines(lines) {
  for (const line of lines) {
    const found = cart.find((c) => c.sku === line.sku);
    if (found) found.qty += line.qty; else cart.push({ sku: line.sku, qty: line.qty });
  }
  await showDraft();
}

async function showDraft() {
  const box = $("draft");
  box.hidden = cart.length === 0;
  if (!cart.length) return;
  const q = await api("/api/quote", { lines: cart, city });
  const items = q.lines.map((l) => {
    const qty = el("input", { type: "number", min: 1, value: l.qty, style: "width:90px", ariaLabel: `Quantity of ${l.sku}` });
    qty.onchange = safe(async () => {
      const value = Number(qty.value);
      if (!Number.isInteger(value) || value < 1 || value > 10000) { qty.value = l.qty; return; }
      cart.find((c) => c.sku === l.sku).qty = value; await showDraft();
    });
    const drop = async () => { cart = cart.filter((c) => c.sku !== l.sku); await showDraft(); };
    const info = l.ok
      ? el("div", { className: "tag", textContent: l.fulfilment.map((f) => `${f.qty} from ${f.warehouse} (${f.days} days)`).join(" + ") })
      : el("div", { className: "bad" }, el("div", { textContent: l.problem }),
          ...l.alternatives.map((a) => button(`Use ${a.sku} (Rs ${a.price})`, async () => {
            cart = cart.filter((c) => c.sku !== l.sku); await addLines([{ sku: a.sku, qty: l.qty }]);
          })));
    return el("div", { className: "card" },
      el("strong", { textContent: `${l.sku} · ${l.name}` }),
      el("div", { className: "row" }, qty, el("span", { textContent: `Rs ${l.amount} (${l.discount_pct}% off)` }), button("Remove", drop)),
      info);
  });
  const select = el("select", { ariaLabel: "Delivery city" }, ...["Jaipur", "Pune"].map((c) => el("option", { textContent: c, selected: c === city })));
  select.onchange = safe(async () => { city = select.value; await showDraft(); });
  const customer = el("input", { id: "customer", placeholder: "Company name", value: $("customer")?.value || "" });
  const confirm = button("Confirm order", async () => {
    const order = await api("/api/orders", { customer: customer.value, lines: cart, city });
    cart = []; await showDraft(); await loadProducts(); await loadOrders();
    alert(`Order ${order.order_no} placed.`);
  });
  confirm.disabled = !q.can_order;
  box.replaceChildren(el("h3", { textContent: "Draft order (needs your confirmation)" }), ...items,
    el("p", { textContent: `Subtotal Rs ${q.subtotal} + GST Rs ${q.tax} = Total Rs ${q.total}` }),
    el("div", { className: "row" }, customer, select, confirm));
}

async function useDraft(draft, target) {
  if (draft.city) city = draft.city;
  for (const u of draft.unmatched) {
    target.append(el("div", { className: "bad", textContent: `Not sure about "${u.phrase}" (qty ${u.qty}). Maybe: ${u.suggestions.join(", ") || "no suggestion"}. Add it from the Catalog.` }));
  }
  if (draft.lines.length) { cart = []; await addLines(draft.lines); }
}

$("chatForm").onsubmit = safe(async (event) => {
  event.preventDefault();
  const message = $("message").value.trim();
  if (!message) return;
  $("message").value = "";
  $("log").append(el("div", { className: "msg me", textContent: message }));
  const r = await api("/api/chat", { message });
  const box = el("div", { className: "msg" }, el("div", { className: "tag", textContent: `tool used: ${r.tool}` }), el("div", { textContent: r.reply }));
  if (r.sources?.length) box.append(el("div", { className: "tag", textContent: `Source: ${r.sources.join(", ")}` }));
  if (r.table) box.append(table(r.table));
  if (r.products?.length) box.append(el("div", { className: "grid" }, ...r.products.map((p) => productCard(p))));
  $("log").append(box);
  if (r.draft) await useDraft(r.draft, box);
  box.scrollIntoView({ block: "nearest" });
});

document.querySelectorAll(".chips button").forEach((b) => b.onclick = () => { $("message").value = b.textContent; $("chatForm").requestSubmit(); });

$("extract").onclick = safe(async () => {
  let payload = { text: $("email").value };
  if ($("file").files[0]) { payload = new FormData(); payload.append("file", $("file").files[0]); }
  const draft = await api("/api/extract-order", payload);
  $("file").value = "";
  const out = $("extracted");
  out.replaceChildren(el("p", { textContent: `Extracted by: ${draft.engine}` }));
  if (draft.lines.length) out.append(table([["Buyer wrote", "Matched code", "Qty", "Matched by"], ...draft.lines.map((l) => [l.asked_for, l.sku, l.qty, l.matched_by])]));
  else out.append(el("p", { textContent: "No order lines found." }));
  await useDraft(draft, out);
});

$("triage").onclick = safe(async () => {
  const t = await api("/api/ticket", { text: $("ticket").value });
  $("triageResult").hidden = false;
  $("triageResult").textContent = `Category: ${t.category}\nPriority: ${t.priority}\nSummary: ${t.summary}`;
});

async function loadProducts() {
  $("products").replaceChildren(...(await api("/api/products")).map((p) => productCard(p, true)));
}

async function loadOrders() {
  const orders = await api("/api/orders");
  $("orderList").replaceChildren(...(orders.length ? orders.map((o) => el("div", { className: "card" },
    el("strong", { textContent: `${o.order_no} · ${o.customer} · ${o.status}` }),
    el("div", { textContent: `${o.lines.map((l) => `${l.qty} × ${l.sku}`).join(", ")} · Rs ${o.total}` }),
    o.status === "DELIVERED" ? null : button("Move to next status (simulate warehouse)", async () => { await api(`/api/orders/${o.id}/advance`, {}); await loadOrders(); })))
    : [el("p", { textContent: "No orders yet." })]));
}

document.querySelectorAll("nav button").forEach((b) => b.onclick = () => {
  document.querySelectorAll("nav button, .tab").forEach((n) => n.classList.remove("active"));
  b.classList.add("active"); $(b.dataset.tab).classList.add("active");
});

safe(async () => {
  const h = await api("/health");
  $("mode").textContent = h.ai_mode === "gemini" ? "Gemini key set" : "offline mode (no API key)";
  await loadProducts(); await loadOrders();
})();
