"""RAG: Retrieve the right policy text, then let the LLM answer using only that."""
from pathlib import Path

from . import llm, search

POLICY_FILE = Path(__file__).parent.parent / "data" / "policies.md"


def chunks():
    """Split the document into one chunk per '# heading'."""
    blocks = POLICY_FILE.read_text(encoding="utf-8").split("\n# ")
    return [b.lstrip("# ").strip() for b in blocks if b.strip()]


def answer(question):
    docs = chunks()
    hits = search.rank(question, docs, top_k=2)  # 1. RETRIEVE
    if not hits:
        return {"answer": "I could not find this in the policy documents. Please contact support.", "sources": []}
    context = "\n\n".join(docs[i] for i, _ in hits)  # 2. AUGMENT the prompt
    reply = llm.ask("You are a support assistant. Answer ONLY from the context. "
                    "If the answer is not there, say you do not know.\n\n"
                    f"Context:\n{context}\n\nQuestion: {question}")  # 3. GENERATE
    if not reply:
        title, _, body = docs[hits[0][0]].partition("\n")
        reply = f"{title}: {body.strip()}"
    return {"answer": reply, "sources": [docs[i].split("\n")[0] for i, _ in hits]}
