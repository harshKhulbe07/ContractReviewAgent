# Contract Review Agent

A multi-agent contract review platform. Upload a contract (PDF/DOCX/TXT) and a
pipeline of agents extracts it, splits it into clauses, classifies each clause
against the **41 CUAD labels** using RAG + an LLM, routes each clause to the
**legal / compliance / financial** agents (run in parallel), flags risks with a
severity score against your company's policy, and produces an **executive
summary**. Every agent's activity streams live to the UI, and you can chat with
the contract. All agent calls are traced in **Langfuse**.

```
upload ─► extract (dots.ocr / local) ─► split into clauses
      ─► clause-extraction agent (CUAD RAG top-5 ─► confidence gate ─► LLM label)
      ─► route by label ─► [ legal ‖ compliance ‖ financial ]  (parallel)
      ─► template match (embedding similarity vs standard contracts) ─► missing clauses
      ─► merge findings ─► executive summary  ─► chat
```

## Architecture

| Layer | Tech |
|------|------|
| Backend | FastAPI (Python 3.11), SQLAlchemy + SQLite |
| LLM | **OpenAI-compatible** gateway, **Groq**, **Gemini**, optional **Ollama** with failover |
| OCR | **dots.ocr** HTTP adapter, with a local PyMuPDF / python-docx fallback |
| RAG | `sentence-transformers` embeddings + **ChromaDB**, seeded with CUAD clauses |
| Observability | **Langfuse** (self-hosted via docker-compose) |
| Frontend | React + Vite + Tailwind |
| Streaming | Server-Sent Events for live agent "thoughts" and chat |

### The agents
- **Clause-extraction agent** — RAG-searches each clause against the CUAD store,
  takes the top-5. If the top-1 similarity ≥ `RAG_CONFIDENCE_THRESHOLD` (0.60),
  it sends the 5 candidates + clause to the LLM to pick the right label
  (`rag+llm`); otherwise it asks the LLM to classify against the full taxonomy
  (`llm-direct`). Clauses matching nothing become `Unclassified`.
- **Legal / Compliance / Financial agents** — each analyses its routed clauses
  against the company's submitted policy section and returns `is_risk`,
  `severity` (critical/high/medium/low), rationale, policy reference, and a
  recommendation. They run **in parallel**.
- **Executive summary agent** — merges all findings into a decision-ready summary.
- **Template match agent** — embeds upload clauses, matches the closest standard
  contract template (8 builtins seeded from contract_classifier), and flags
  **missing clauses** via three-band embedding similarity (high / gray+LLM / low)
  plus optional weak-coverage findings.
- **Contract chat agent** — answers questions grounded only on the uploaded
  contract and its findings.

Label → agent routing is defined in [`backend/app/core/labels.py`](backend/app/core/labels.py).

---

## Prerequisites
- Python 3.11 (the project pins to 3.11 for ML wheel support — `py -3.11`)
- Node.js 18+
- (Optional) Docker, for Langfuse
- A **Groq** and/or **Gemini** API key (the app runs without one in a stub mode,
  but real analysis needs at least one)

---

## 1. Backend

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set at least one cloud key (or enable local Ollama):

```ini
LLM_PRIMARY=openai
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://openaiqc.gep.com/summerintern/openai/v1
OPENAI_MODEL=gpt-5.2

# Or cloud fallbacks:
# LLM_PRIMARY=groq
# GROQ_API_KEY=gsk_...
# GEMINI_API_KEY=...
```

Start the API:

```powershell
.\.venv\Scripts\python.exe -m app
```

This is the recommended dev command. It enables reload on `app/` only and excludes
`.venv` and `data` using absolute paths (fixes endless reload loops on Windows /
OneDrive). Equivalent: `.\run_dev.ps1`

Options: `--port 8090`, `--host 0.0.0.0`, `--no-reload` (stable, no file watching).

Production-style (no reload) via uvicorn directly also works:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> **Note:** plain `uvicorn ... --reload` without the excludes above may reload
> constantly when `.venv` or OneDrive touches dependency files. Prefer `python -m app`.

> **Port note:** if `8000` is already in use on your machine, pick another
> (`--port 8090`) and set `VITE_API_TARGET` for the frontend (see below).

First run downloads the embedding model (~90 MB) and seeds the CUAD vector
store automatically. On corporate networks with TLS inspection this is handled
by `truststore` (uses the OS certificate store).

## 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server proxies `/api` to
`http://localhost:8000`. If your backend runs on a different port, start the
frontend with the target overridden:

```powershell
$env:VITE_API_TARGET="http://localhost:8090"; npm run dev
```

## 3. Langfuse (optional, for tracing)

```powershell
docker compose -f docker-compose.langfuse.yml up -d
```

Open http://localhost:3000, create an account + project, copy the **public** and
**secret** API keys into `backend/.env`:

```ini
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=http://localhost:3000
```

Restart the backend. The dashboard is embedded in the app's **Observability**
page, and every LLM call is logged as a generation under a per-contract trace.

## 4. dots.ocr (optional)

By default the app extracts PDFs/DOCX locally (PyMuPDF / python-docx). To use a
self-hosted dots.ocr server, set in `backend/.env`:

```ini
DOTS_OCR_URL=http://localhost:8000   # your dots.ocr server base URL
```

The adapter POSTs to `{DOTS_OCR_URL}/v1/ocr` and falls back to local extraction
if the server is unreachable.

---

## Using it
1. **Sign up** a company → you're taken to the **Policy Portal**.
2. Fill the **legal / compliance / financial** template sections and configure
   **Required clauses by contract type** (use general clauses or upload a custom
   standard). **Submit** when ready.
3. Go to **Contracts**, **Upload** a contract, and watch the agents work live.
4. Review the **Executive Summary**, **Clauses**, and **Findings** (including
   **Missing clauses** from template matching), and **Chat** with the contract.

### Missing-clause demo
On startup the backend seeds 8 builtin standard templates from
`backend/samples/general_clauses/` (ported from contract_classifier).

1. Policy Portal → NDA → **Use general clauses** ON → Submit.
2. Upload `backend/samples/general_clauses/standard_nda.txt` → expect contract
   type **NDA** and few/no missing clauses.
3. Upload the same file with the "Return of Materials" section removed → expect
   a **Missing clause** finding with the expected standard text in
   `standard_reference`.
4. Compare a one-sided MSA against `standard_msa.txt` to see multiple missing
   structural gaps.

Run unit tests: `cd backend && .\.venv\Scripts\python.exe -m pytest tests/test_templates.py -q`

## Configuration reference
All settings live in `backend/.env` (see `.env.example`): provider keys/models,
`LLM_PRIMARY`, `OLLAMA`, `TEMPLATE_MISSING_THRESHOLD_HIGH`, `TEMPLATE_MISSING_THRESHOLD_LOW`,
`TEMPLATE_LLM_CONFIRM`, `RAG_TOP_K`, `RAG_CONFIDENCE_THRESHOLD`, `EMBEDDING_MODEL`,
`TEMPLATE_MATCHING_ENABLED`, `TEMPLATE_MISSING_THRESHOLD`, `TEMPLATE_HYBRID_CONFIRM`,
`DOTS_OCR_URL`, and the Langfuse keys.

## Design decisions (decision log)
Why the system is built the way it is:

| Decision | Why |
|----------|-----|
| **Multi-agent, not one prompt** | Separate legal / compliance / financial agents mirror a real review team and run in parallel. The merged report surfaces cross-domain risk that a single generic pass misses (see the comparison below). |
| **RAG + LLM clause classification** | Retrieval against the 41 CUAD labels grounds each label in real examples. A 0.60 similarity gate decides `rag+llm` vs `llm-direct`; anything matching nothing becomes `Unclassified`. |
| **Label-based routing** (`core/labels.py`) | Each clause only reaches the agents that own its label, which is efficient and keeps each agent focused. Unclassified clauses fan out to all three so nothing is dropped. |
| **One LLM gateway** (`llm/client.py`) | All model calls go through a single abstraction with OpenAI / Groq / Gemini / Ollama failover. No raw SDK calls are scattered across the code. |
| **Determinism** (temperature 0, seed 42) | The same clause and policy produce the same finding on every run, so reviews are repeatable and defensible. |
| **Template matching for missing clauses** | Three-band embedding similarity (high = present, gray = confirmed by an LLM, low = missing) detects what is *absent*, not just what is present. |
| **Every finding cites its source** | Findings link to a specific clause and carry severity, rationale, policy reference and recommendation, so results are explainable and auditable. |
| **Langfuse + persisted events** | Every LLM call is traced per contract; agent activity is saved as `ContractEvent` so the live thought stream can be replayed. |
| **SQLite + SQLAlchemy** | Simple, local-first storage that needs no external service for a proof-of-concept. |

## Evaluating multi-agent vs single-agent
A read-only harness shows why the merged review beats a single generic pass on
the **same** contract. It loads a contract you have already analysed (the real
multi-agent findings from the database) and runs one generic "review the whole
contract" call through the same LLM gateway, then prints a side-by-side
comparison.

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.eval.single_vs_multi --latest
# or: --contract-id 12   (a specific contract)
#     --md report.md      (also write a markdown report)
#     --json              (machine-readable output)
```

It never invokes or changes the pipeline, so running it cannot affect how the
tool behaves. Typical result: the multi-agent side separates risk by domain,
flags missing clauses the single pass cannot find, and grounds every finding in
a specific clause, while the single agent returns one flat, unattributed list.

## Known limitations
- **Findings are only as good as the policy.** Where a policy section is empty,
  the agent records "policy silent" and will not flag domain risks there.
- **Cost and latency grow with contract size** — one classification call per
  clause plus the domain calls, so very large contracts take longer and cost more.
- **OCR quality varies** on scanned or complex-layout PDFs. dots.ocr is optional;
  the local PyMuPDF / python-docx fallback is plainer.
- **Missing-clause detection needs a standard template** for the contract type;
  coverage depends on the seeded or uploaded templates.
- **Classification is English and CUAD-centric** (41 labels). Unusual or
  non-English contracts are less well covered, and anything matching no label
  becomes `Unclassified` and is sent to all agents.
- **Risk findings have no numeric confidence yet** — they carry severity,
  rationale and evidence, but only clause classification reports a confidence score.
- **Determinism is best-effort.** Temperature 0 and a fixed seed reduce variance,
  but changing the model or provider can change outputs.
- **This is decision support, not legal advice.** A human should review the output.

## Project layout
```
backend/app
  core/        labels (CUAD routing), templates, contract_types, observability
  llm/         provider client (Ollama optional, Groq+Gemini failover) + prompts
  ocr/         dots.ocr adapter + local fallback
  rag/         CUAD seed corpus + Chroma store
  templates/   Chroma-backed standard contracts + match_and_detect
  pipeline/    splitter, clause agent, domain agents, executive, orchestrator, events
  routers/     auth, policies, templates, contracts (upload+SSE), chat, observability
frontend/src
  pages/       Login, Dashboard, Analysis, PolicyEditor, Observability
  components/  ThoughtStream, ChatPanel, ui primitives
```
