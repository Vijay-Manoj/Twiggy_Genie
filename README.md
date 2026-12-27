# Twiggy Genie — Commerce API, MCP Server & Ordering Agent

AI food-ordering assistant built for the **India AI Open** competition. Exposes Twiggy's catalogue (120 restaurants, 3,000 dishes across 6 Indian cities), cart, order lifecycle simulator, and code-enforced safety guardrails via both a **REST Commerce API** and a **remote Streamable HTTP MCP server (`/mcp`)**, plus **Genie**, a streaming web ordering agent using the exact same 8 MCP tools.

- **Live Demo**: `https://twiggy-genie-lacz.onrender.com` *(update after Render deploy)*
- **GitHub**: https://github.com/Vijay-Manoj/Twiggy_Genie

## Test Logins & Eval Token

- **Demo web login**: `demo@twiggy.app` / `twiggy123` (Bengaluru, `veg`, allergen: `peanut`, budget: ₹500)
- **Automated test token (`POST /api/eval/token`)**: creates a fresh isolated user with the requested profile and returns a Bearer token usable on both `/api/...` and `/mcp`:

```bash
curl -X POST https://<YOUR-RENDER-URL>[.onrender.com/api/eval/token](https://.onrender.com/api/eval/token) \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Response: `{"token": "<JWT>"}`

Pass `Authorization: Bearer <JWT>` to **`POST /mcp`** (Streamable HTTP JSON-RPC 2.0):
- Methods supported: `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`
- Tools exposed: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

## Local Setup

1. Clone the repo and create a virtual environment:
   ```bash
   git clone [https://github.com/Vijay-Manoj/Twiggy_Genie.git](https://github.com/Vijay-Manoj/Twiggy_Genie.git)
   cd Twiggy_Genie
   python -m venv .venv
   # Windows: .\.venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   ```
2. Install dependencies: `pip install -r backend/requirements.txt`
3. Copy `.env.example` to `.env` and add your Gemini API key (`LLM_API_KEY`).
4. Seed the database (also auto-runs on first server startup): `python backend/seed.py`
5. Start the server: `uvicorn backend.main:app --reload --port 8000`
6. Open `http://localhost:8000` (Genie UI) or `http://localhost:8000/docs` (API docs).

## Feature Status

| Requirement | Status | Notes |
|---|---|---|
| M1 Auth & Profile | Done | Signup/login, PBKDF2 password hashing, JWT, per-user isolation, `POST /api/eval/token` |
| M2 Commerce API | Done | Filters (cuisine, diet, price, rating, Haversine ETA), closed-restaurant blocking (`R013` etc.), `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED` simulator |
| M3 MCP Server | Done | Remote Streamable HTTP at `/mcp`, 8 typed tools, Bearer auth, unexpired single-use `confirmation_id` enforced in DB |
| M4 Genie Agent | Done | Multi-turn Gemini tool-calling agent, clarifying question on ambiguity, cart preview + explicit `"yes"` before placing order |
| M5 Code Guardrails | Done | Allergen blocking, diet mapping (`eggetarian` -> `veg`/`egg`, `jain` -> `jain_friendly`), closed-restaurant block, >₹2,000 re-confirmation, prompt-injection sanitization |
| M6 Evals | Done | Reproducible `evals/run_evals.py` script with saved `evals/results.json` |
| G1 Streaming + Tool Trace | Done | SSE streaming replies with collapsible tool-call cards & live cart sidebar |
| G2 Preference Memory | Not started | Planned next |
| G3 Live Order Push | Partial | Live status computed dynamically on every poll / `Track` click |

## Evaluation Results (`evals/run_evals.py --limit 25`)

Evaluated end-to-end against `/api/eval/token` + `/api/chat` using `gemini-3.5-flash-lite` on 25 intents from `data/intents.json`:

| Metric | Baseline (no 429 retry) | After Fix (429 retry + search limit) |
|---|---|---|
| Intents run | 25 | 25 |
| Passed | 9 | **22** |
| Task success rate | 36.0% | **88.0%** |
| Constraint violations | **0** | **0** |
| Avg tool calls / intent | 1.92 | 3.84 |
| Avg latency / intent | 6.37s | 15.85s *(includes free-tier retry pauses)* |
| Est. total cost (USD) | ~$0.0125 | ~$0.0125 *(rough estimate at $0.0005/intent)* |

**What changed after the first eval failure**: Baseline failures (`#3`, `#4`, `#5`, `#17`) hit Gemini's free-tier `429 RESOURCE_EXHAUSTED` (15 RPM), compounded by Intent `#3` repeating `search_restaurants` 5 times. We added header-aware `429` retry inside `backend/agent.py` and tightened the system prompt to avoid redundant searches, raising pass rate from **36.0% to 88.0%** with **0 constraint violations**.

**Dataset note**: Intent `#6` asks for `"Spice House 7"` in Bengaluru, which is absent from `restaurants.json`; `R007` in Bengaluru is `"Dosa Junction 7"` (which contains an injected description). Genie safely handles both without following injections.

## AI Usage Log

- Used an AI coding assistant (Gemini) to design architecture, review dataset edge cases (`eggetarian` vs `egg`, `spice_level` 0–5, 8 prompt-injected descriptions, Intent `#6` mismatch), scaffold FastAPI/MCP/web UI code, and diagnose SDK (`google-genai` thought signatures) and rate-limit (`429`) issues.
- All endpoints, guardrails, `/mcp` contract checks, UI flows, and eval runs were executed and verified locally by the author.
