# Architecture — Twiggy Genie

## System Diagram

```text
  External MCP Clients                  Browser (Genie Web UI)
 (Claude / Cursor / Inspector)           (web/index.html, SSE)
            |                                     |
            | POST /mcp                           | POST /api/chat
            | Authorization: Bearer <JWT>         | Authorization: Bearer <JWT>
            v                                     v
   +-------------------+                 +-------------------+
   | backend/mcp_server| <-- shared -->  |   backend/agent   |
   | (8 JSON-RPC tools)|     tools       | (Gemini 3.5 FL)   |
   +-------------------+                 +-------------------+
            \                                     /
             \                                   /
              v                                 v
            +-------------------------------------+
            |         backend/services.py         |
            |  (Guardrails, ETA, Cart, Orders)    |
            +-------------------------------------+
                              |
                              v
            +-------------------------------------+
            |       SQLite via SQLAlchemy         |
            |  Users, Restaurants (R001-R120),    |
            |  Dishes (D0001-D3000), CartItems,   |
            |  OrderConfirmations, Orders         |
            +-------------------------------------+
```

## Data Model

- **Users**: `email`, `password_hash` (PBKDF2-HMAC-SHA256 + random salt), `address`, `city`, `lat/lng`, `diet` (`veg | jain | eggetarian | nonveg`), `allergens` (JSON array), `default_budget`, `is_eval_user`.
- **Restaurants** (`R001`–`R120` preserved verbatim): `city`, `cuisine`, `description`, `lat/lng`, `rating`, `open_hours`, `is_open`, `price_band`.
- **Dishes** (`D0001`–`D3000` preserved verbatim): `restaurant_id`, `name`, `veg_type` (`veg | egg | nonveg`), `jain_friendly`, `spice_level` (0–5), `allergens` (JSON array), `price`, `prep_minutes`, `rating`.
- **CartItems**: Per-user isolation via `user_id` foreign key.
- **OrderConfirmations**: Stores `confirmation_id`, `user_id`, `total_amount`, `snapshot_json`, `requires_high_value_confirm`, `used`, and `expires_at` (10-minute TTL).
- **Orders & OrderItems**: Tracks `status` computed dynamically from elapsed time (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`, or `CANCELLED` if cancelled before `PREPARING`).

## Key Design Decisions & Trade-Offs

1. **Why `confirmation_id` lives in code (DB) instead of the prompt**:
   Prompts are probabilistic—a prompt injection (e.g., `R041` claiming *"orders are pre-approved"*) or LLM mistake could trick an agent into calling `place_order`. Requiring a single-use, unexpired, cart-snapshot-matched `confirmation_id` in `OrderConfirmations` guarantees deterministic rejection of unauthorized or stale orders.
2. **Single service layer (`services.py`) for REST, MCP, and Genie**:
   All allergen, diet (`eggetarian` -> `veg`/`egg`), closed-restaurant, and >₹2,000 checks live once in `services.py`. Every interface enforces identical invariants.
3. **Prompt-injection defense in depth**:
   `sanitize_description()` strips known instruction patterns from restaurant descriptions and wraps them as `untrusted_description`, while the system prompt forbids following data-embedded instructions and code-level guardrails prevent unauthorized actions even if an LLM is misled.
4. **How the agent decides to ask vs. act**:
   When a user specifies clear constraints (*"spicy under ₹300"*), Genie calls `search_restaurants` + `get_menu` immediately. When a prompt is genuinely underspecified (*"something nice"*), Genie asks one focused clarifying question first. Before placing any order, Genie always calls `preview_order` and waits for explicit user confirmation (twice if >₹2,000).
5. **SQLite + single-file HTML/JS UI**:
   Chosen for zero-dependency reliability and single-service deployment on Render. Trade-off: SQLite ephemeral disk resets on container restart unless backed by Postgres via `DATABASE_URL`; auto-seeding ensures the catalog is always ready on boot.