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
  - Push notifications (events, dedup keys, quiet hours, deep-link data): `backend/app/domain/notifications.py`. The app parses the same payload in `kmp-app/.../push/PushDeepLinkParser.kt`; keep both in step, with `week_number` always in `0..52`.
- **Demo mode** (`kmp-app/.../data/mock/`) is a test double of the backend that runs on the phone. Its content is generated from the backend seed (`python tools/mock/gen_mock_content.py`, checked in CI). When a response shape changes, update `MockApiService.kt` in the same change. Never put product logic there that the backend doesn't have.
- **Languages** (en, he, ar, ru, es, de, fr, it, nl; he and ar are right-to-left):
  - Locale rules and server text live in `backend/app/i18n/`. Regenerate the app copy with `python tools/mock/gen_mock_content.py` (CI checks it) and keep `PluralsTest.kt` in step with `PLURAL_CASES` in `backend/tests/test_i18n.py`.
  - App UI text lives in `kmp-app/.../i18n/Strings*.kt`. Never hard-code user-facing text in a screen: add a field to `Strings`, then a value in every language. Composables read `LocalStrings.current`; view models read `I18n.strings`.
  - Layouts must work right-to-left. Use start/end, `AutoMirrored` icons, and no hard-coded left/right.
  - Curriculum translations are drafted with `python tools/i18n/translate_curriculum.py` and reviewed by native speakers before they're published.
- Evolve the API by adding: new optional fields or new endpoints. Never remove or retype a field the clients use. Check the graph before you edit.
