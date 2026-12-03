# Reference qualification

## What has been tested

The pinned Japanese cartridge, English 1.5 delta and Italian 1.9 delta reconstruct the reference hashes in release-lock.json. The inventory accounts for 730 unchanged files, 173 English-only changes, 35 Italian-only changes and 78 paths changed differently by both releases. All 286 changed paths appear in [the surface ledger](release-surfaces.json). The ledger identifies ownership and the limits of each adapter. The [member inventory](tarc-inventory-verified.json) records the changed members of 112 archives present in all three profiles.

| Real-reference check | Result |
| --- | --- |
| Japanese message replay | 58,555 nonempty records; rebuilt message archive SHA-256 8bc92f1ab0a083dfd3693643f129c33400c3a4347ae292f599dbae25abda7b43 |
| English message replay | 58,730 nonempty records; rebuilt archive SHA-256 5aa1473e61f5418323e53cd040349748a8ab0cc0aa9529d9d7d25d3c0cec82aa |
| Italian message replay | 58,585 nonempty records; rebuilt archive SHA-256 76b2b928f18fca1eece99f3fea85efdc5bf81bfd871ed705a6e3524fd43d265f |
| English author catalog | 99,001 targets. Includes 52,118 grouped dialogue slots, 6,612 one-line slots, 387 common-table fields, 6,637 item fields, 1,830 UCC fields, 398 spell fields, 2,536 NPC fields, 158 executable text targets, 840 layout text fields, 246 downloadable-content text fields and 27,239 texture and mip targets. Multiple fields may belong to one object. |
| Italian reference catalog | 98,156 targets. Includes 26,832 texture and mip targets and 823 layout text targets. The Italian reference uses different feature messages, controls and field contents. |
| Model artwork | Each reference profile contains 20,758 texture-level targets under romfs/model. The scanner opens 87 model archives and 43 loose model and texture files. It indexes 56 archived textures with three, five or seven levels, including alternate models that share a sign. A fresh pack exported a shopping mall escalator mip, replaced it, passed ZIP receipt, and reproduced the edited level in its extracted preview ROM. The earlier 81,998-target catalog also passed a real submission rebuild. |
| Downloadable content | All 172 English-added archives are indexed. The 246 text fields cover every item, shop and mall record. Five shop recommendations have confirmed links to merchandise IDs. A test changed all 246 labels, a shop image and an item texture, rebuilt the records and checked adjacent bytes, stock data and untouched archive members. A deliberately mismatched merchandise name failed validation. A contributor ZIP also installed a translated item, linked recommendation and edited sign in a four-language ROM. The image catalog includes 239 shop and model texture targets. |
| NPC identity | 284 Japanese indexed records correspond to the 284 main-table rows. The village table holds the first 160. English leaves Japanese names in both companion name stores; Italian translates all three. The compiler reads the main table for canonical display names and synchronizes mapped fields for a new locale. |
| Literal terminology | 2,173 links in 1,992 real message slots have aligned three-release evidence. The links cover 265 distinct canonical terms. A further 8,052 candidate pairs need context review. Canonical Japanese names, regional English/Italian names and dynamic substitutions have distinct roles. |
| Executable strings | 157 of 159 upstream rows have verified mappings. They yield 158 editable targets because one suffix has two different English uses. Tests execute the four shop-label paths and verify the complete labels in English, Italian and Japanese. Two extra literal copies remain unverified at 0x54b180 and 0x54b18c. |
| Playtest build and submission | A new locale with changed dialogue, an NPC and a linked mention, an item, a spell, a fixed menu field, a layout pane, an executable label and a replacement image was built into a CCI. A deliberately inconsistent NPC mention failed validation. ZIP creation and receipt were exercised against the assigned catalog. |

Reproducing a legacy message archive preserves its release-specific structure. This test removes every mapped payload before writing the encoded fields back and comparing all bytes. The independent clean-cartridge xdelta check verifies both full published ROMs. A full-game recreation from translator TSV and PNG alone remains unqualified. The old releases also contain independent code changes, textures, layout geometry, fonts, scripts and downloadable content.

## Scope of a contributor release

Contributors can start a new language, build a local preview and send a pack using this repository alone. Work on a complete translation also needs a scene-by-scene pass for source-specific features, non-catalogued text, font coverage and unreviewed terms.

The two unverified executable literals, complex input methods, and additional language-sensitive game-code changes require integration review. The common engine includes locale-specific grammar adapters for the existing Italian pack. Additional grammar rules require explicit implementation. Catalog inclusion proves an addressable surface. It does not establish that every picture has been reviewed for wording, every translated line fits a physical screen, or an unseen language is hardware-qualified.

For each remaining gap, put the exact resource or native ID, affected locale, proposed translation/graphic, reproduction scene, expected behavior and QA status in QA.md. Include a screenshot only if cleared for submission. Maintainers should retain current, explicit evidence for every intentional fallback.

The schema 2 font and keyboard adapter has been qualified with a Russian-script fixture. All 66 Cyrillic letters were present in each of the three compiled font maps. Both cases were tested in the executable’s key loader and UTF-16 name insertion routine. Full multilingual save/restore QA on hardware remains open. See [menu and input qualification](menu-and-keyboard.md).
