# Bug reports and tests

For each 3DS report record game update, language, translation release, device/emulator version, screen or NPC, repeatable steps, expected behavior, and whether the clean Japanese version behaves identically. Keep reports on the 3DS track rather than conflating them with the preceding DS title.

Reproduce on the old EN and IT patches where applicable, then resolve a stable target and expected input hash. Compare decoded records before fixing; title, text and layout issues can have different causes. If a report shows repeated dialogue, determine whether the game itself repeats it before adjusting any global term. If one control glyph is showing literally, check adjacent states and preserve true page or line controls. Reproduce clipping with the exact pane, string, font, and real hardware where possible. For changed artwork or UI, capture before/after and check the same screen in the other locale.

A static data correction is a candidate; mark it verified only after the agreed reproduction passes. Keep private reports, screenshots, original game text and unreleased patch artifacts out of this public repo.
