# Engineering rules

These rules apply to every change, whether a person or an AI agent writes it.

## 1. Graphify is the architectural source of truth

There are two layers of graph:

| Layer | Where | How it's produced |
|---|---|---|
| **Code graph** | `graphify-out/` (`graph.json`, `GRAPH_REPORT.md`, `graph.html`) | [Graphify](https://github.com/safishamsi/graphify), run over the whole repo |
| **Contract graph** | `docs/architecture/contract-graph.json` and `CONTRACT_GRAPH.md` | `python tools/graph/build_contract_graph.py`, built from `tools/graph/contracts.json` and a static scan of routers, models and screens |

Graphify ingests `docs/` as well as code, so the contract graph also becomes part of the Graphify graph.

**Workflow for every change:**

1. **Before editing:** query the graph for the node you're touching, for example `graphify query "GET /babies/{baby_id}/today"`, or read `docs/architecture/CONTRACT_GRAPH.md`. List the impacted callers, schemas, DTOs and screens.
2. **Make the change** (see rules 2 and 3).
3. **After editing:**
   - `python tools/graph/build_contract_graph.py --check`, which fails if a router, table or screen isn't in the contract manifest
   - `python tools/graph/build_contract_graph.py` to regenerate the contract graph
   - `graphify update .`, or `/graphify .` in your assistant, to refresh `graphify-out/`
   - Commit `docs/architecture/` and `graphify-out/` together with the code.

## 2. Minimal changes, low blast radius

- Make the smallest, most localized change that does the job. Don't refactor or rename unrelated code.
- Keep each change inside one layer where possible:
  - `backend/app/{domain,services,routers,schemas,models}`
  - `admin-web/src/{features,components,lib}`
  - `kmp-app/shared/src/commonMain/.../{domain,data,ui}`

## 3. Contract-first, error-safe

- Define the contract first: a Pydantic schema in `backend/app/schemas`, then the matching TypeScript type in `admin-web/src/lib/types.ts` and the `@Serializable` DTO in `kmp-app/shared/.../data/dto`. Wire the UI only after that.
- Every screen handles **loading**, **empty**, **error** and **offline/cached** states.
- Business rules live in one place:
  - Age, adjusted age and active week: `backend/app/domain/age.py`, mirrored for offline display only in `kmp-app/.../domain/AgeCalculator.kt`. The server value always wins.
  - Daily plan selection: `backend/app/domain/plan.py`
  - Premium gating: `backend/app/domain/access.py`
- **Demo mode** (`kmp-app/.../data/mock/`) is a test double of the backend that runs on the phone. Its content is generated from the backend seed (`python tools/mock/gen_mock_content.py`, checked in CI). When a response shape changes, update `MockApiService.kt` in the same change. Never put product logic there that the backend doesn't have.
- Evolve the API by adding: new optional fields or new endpoints. Never remove or retype a field the clients use. Check the graph before you edit.
