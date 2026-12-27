---
name: brains-screen
description: "Checklist for building or changing any BRAINS web or phone screen. Use before writing interface code."
---

# A BRAINS screen

Sources: `docs/UI_UX.md` for the screen, plus sections 2, 3, 6 and 8 to 14. Mike rejected the robots in `docs/pictures/`; use those pictures for layout only.

1. Is it seen by a respondent? Then it is plain, light, still and silent.
2. Use military words from section 3 only, with the plain meaning always beside them.
3. Put output and explanations in normal English. Output sits on white paper with nothing moving over it.
4. One main action. Every change to work uses the same review screen.
5. Build all states: loading, empty, error, offline, no permission, out of date, disabled, focus.
6. Hide what the server would refuse, by asking the API what is allowed.
7. The page works before the 3D world loads. *Pause battle* and *Hide battle* work.
8. All words go in the translation file.
9. Make no new game art until Mike approves the first robot, soldier and gate picture (6.8).

**Done when**
- [ ] Its browser test passes on desktop and at 360 px, in every language.
- [ ] No sideways scroll with this PC's font and a wider one.
- [ ] It works by keyboard, with visible focus, at 200% text and with reduced motion.
- [ ] Text contrast was measured, including over the scene.
- [ ] Someone looked at the real screen.
