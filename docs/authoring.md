# Working with an assigned locale

Run commands from this repository. The default reference workspace is private/reference. To keep it elsewhere, place the global option before the action, for example python author.py --workspace D:/Tongari/reference prepare --rom D:/games/clean.3ds. Commands operating on ordinary file paths can be quoted for spaces.

## Prepare and inspect

Preparation reads the supplied decrypted 268,435,456-byte Japanese cartridge, verifies its SHA-256, downloads the pinned English 1.5 and Italian 1.9 deltas, verifies each reconstructed ROM and extracts all three profiles. It also derives a local code-text map from the pinned maintainer table. Temporary reconstructed ROMs are removed after extraction. Allow 2 GiB free. Supply existing files with --en-patch, --it-patch and --code-list for offline preparation. Supply tool paths with --ctrtool and --xdelta3.

    python author.py prepare --rom clean.3ds
    python author.py reference --profile base
    python author.py reference --profile it
    python author.py start --locale fr --name Français --credit "Translator" --rights "Your actual contribution and asset rights"

The start command uses a cached English-core catalog and creates packs/fr under the workspace. The English feature set adds targets absent in Japanese and Italian. A new pack needs those targets for the common engine. Published-release text in the working copy is private seed material. Review every inherited line and keep the scope of any public submission clear.

## Find and edit a target

Use catalog.json to find an ID by field type, archive, native member, layout or named texture. Use glossary.tsv for canonical words. Use author.py lookup ID --profile en to see its current value, catalog limits, and known referring messages. Run author.py explain msg.GROUP.SLOT to inspect each native command in place. Read neighboring slots. A choice’s reply can be in another record. See [engine-guide.md](engine-guide.md).

For artwork, use the real ID from catalog.json.

    python author.py image art.ID "my-reference.png" --profile en

Create a rights-cleared same-size PNG and save it as packs/fr/pack/art/art.ID.png. Inspect dimensions, alpha, accent glyphs and margins. The compiler re-encodes the native format. Translate the six required schema 2 menuText fields and review the expanded-menu worklist. Run author.py input and author.py proof for the keyboard and button artwork. See [the input workflow](menu-and-keyboard.md). displayName is the autonym shown to players. Keep labels short enough for the existing native button.

## Check and playtest

    python author.py check --locale fr
    python author.py build --locale fr --3dstool "path/to/3dstool"

A check reports structural errors and outstanding terminology decisions. The builder writes a single-language preview.cci alongside the pack and refuses to overwrite an existing output. To compare successive test builds supply --output with a new path. The local preview includes compiled dialogue, tables, NPC mirrors, named item/spell fields, supplied art, layout text and the mapped executable UI strings. It preserves the title's other cartridge partitions. No external build service receives the ROM.

Test screen-specific line lengths, player names with the maximum displayed length, selectable choices, dynamic genders and visual labels. Record inherited English artwork, missing glyphs and unresolved terms. See the qualification record for the adapters that still require maintainer work.

## Hand off

Create QA.md next to catalog.json, with the build/profile, translated scope, known fallbacks, test platform and observed results. Then run:

    python author.py deliver --locale fr

The ZIP contains pack/manifest.json, pack/strings.tsv, pack/input.json, optional pack/terminology.tsv, declared glyph masks and changed art, plus QA.md and a file-hash receipt. It excludes the catalog, glossary references, ROM and extracted files. If QA notes are absent, the receipt package identifies runtime QA as unrecorded. Attach the ZIP to the repository’s [submission form](https://github.com/darkenedforest/tongari-3ds-language-pack-standard/issues/new?template=language-pack.yml). The integration maintainer uses the independently generated catalog with the matching SHA-256 to receive it.
