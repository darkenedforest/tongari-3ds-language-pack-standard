# Tongari Boushi 3DS Language Pack Standard

**Draft v0.1** for *Tongari Boushi to Mahou no Machi* (game 4, Nintendo 3DS, Japanese title ID `00040000000B4A00`). This is a contributor format, not a playable patch. Nothing here requires publishing a ROM, game extraction, scripts from the game, or another team's translations.

A deliverable is a directory with `manifest.json`, `strings.tsv`, and, when applicable, `art/<id>.png`. You translate against a separately obtained, locally extracted reference and a catalog whose SHA-256 is pinned by the pack. The project maintainer supplies or generates that target catalog for a known game/profile. A passing validation check means the pack is structurally ready for integration, not that it has been tested in game.

## Start here

1. Read [the contribution instructions](AGENTS.md) and [file map](docs/game-file-map.md).
2. Start with [the synthetic example](examples/valid). It has placeholder dialogue only. Do not reuse its IDs, catalog hash, or values in a real pack.
3. Run `node validate.mjs examples/valid examples/catalog.synthetic.json` (Node 20+). The real command takes your pack folder and the maintainer's matching catalog.
4. Run `node --test test/validator.test.mjs` to run the local checks.
5. Submit only the validated pack and a short credits/provenance note through the integration maintainer's agreed channel. Do not attach a full dump, rebuilt archive or executable. Public issues are for proposing spec changes, not sharing game data.

See [format and integration rules](docs/format.md). The verified upstream resource locations are documented; the game-wide canonical catalog and game runtime adapter are not shipped by this draft.

See the [qualification gates](docs/qualification.md) for moving from draft to stable.

See [terminology QA](docs/terminology-qa.md) and [bug intake](docs/bug-intake.md) before certifying a language pack.

Maintainers: [catalog production](docs/catalog-production.md), [manifest schema](schemas/manifest.schema.json), [catalog schema](schemas/catalog.schema.json).
