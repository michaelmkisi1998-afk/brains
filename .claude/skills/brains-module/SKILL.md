---
name: brains-module
description: "Checklist for adding or changing a BRAINS API module or service. Use before writing code in api/modules/ or api/core/."
---

# A BRAINS module

Sources: `docs/ARCHITECTURE.md` 4 to 8, `docs/process.md` "Folders and files".

1. Find the module that already owns this. Do not make a second one.
2. Fix the contract first: request, reply, errors, who may call it.
3. Write a failing test in the module's folder. Work out the expected value by hand.
4. Put rules in `rules.py` and work in `service.py`. Keep `routes.py` thin.
5. Give the service a checked project, never a bare ID.
6. Call other modules through `service.py` only, downward or sideways, never in a circle.
7. Send changes to research content through `solutions/`.
8. Write the audit event in the same transaction. IDs only.
9. Move slow work to a job that is safe to repeat, and return `202`.
10. Use the approved error shape, in plain words.

**Done when**
- [ ] Ruff, Pyright and the module's tests pass.
- [ ] Another person's account, an enumerator and a signed-out visitor are refused.
- [ ] A repeated request makes nothing twice.
- [ ] No answers, chapter text, names or tokens appear in the logs.
- [ ] The TypeScript client was generated again.
