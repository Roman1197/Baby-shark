# Notes for AI coding agents

Read `CONTRIBUTING.md` first. Its rules are non-negotiable. In short:

1. **Graph before you edit.** If `graphify-out/` exists, query it (`graphify query "..."`) for the node you're changing. Always read `docs/architecture/CONTRACT_GRAPH.md` for cross-layer contracts.
2. **Minimal diffs.** Don't refactor, rename or reformat unrelated code.
3. **Contract-first.** Change `backend/app/schemas` first, then `admin-web/src/lib/types.ts` and `kmp-app/.../data/dto/Dtos.kt`. Make additive changes only.
4. **One home per business rule.** Age, plan, access and progress logic live in `backend/app/domain/`. Never duplicate it in routers, services or UI.
5. **After editing**, run:
   ```bash
   (cd backend && pytest)
   python tools/graph/build_contract_graph.py --check && python tools/graph/build_contract_graph.py
   python tools/mock/gen_mock_content.py   # if backend/app/seed_content.py changed
   ```
   If you change an API response shape, update the demo backend too (`kmp-app/.../data/mock/MockApiService.kt`).
   Then refresh Graphify (`/graphify .` or `graphify update .`) and commit the graph outputs with the code.

**Languages:** the app ships in en, he, ar, ru, es, de, fr, it and nl (he and ar are RTL). Put no user-facing text directly in a screen: add it to `Strings` and to every `Strings*.kt`. Server text and locale rules live in `backend/app/i18n/`. See CONTRIBUTING.md.

Scope is strictly infants in Weeks 0–52. Don't add toddler or older-child flows.
