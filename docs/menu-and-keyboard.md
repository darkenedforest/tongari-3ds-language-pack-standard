# Menu labels, fonts and keyboard input

New submissions use manifest schema 2. The generated files are private working assets. The same compiler applies these changes to a solo preview and to the installed language in the master ROM.

## What to translate

| Field or target | Where it appears |
| --- | --- |
| manifest.displayName | Teal button for the language’s own name, such as English, Italiano, 日本語 or Русский. |
| menuText.language | Blue button under Other. |
| menuText.more | Advances the language list when five or more packs are installed. Four languages fit directly. With five or more there are three language entries per page, More, and Return. |
| menuText.saved, menuText.saveError | Result of saving the language preference. Use short captions that fit a native button. |
| menuText.reginald | Town Magic in the dorm head’s dialogue and all eight expanded teacher shortcuts. The validator checks the fourth caption in msg.32082.4 against this value. Preserve its choice destination. |
| menuText.expandedReginald | Localized installer caption for the optional Reginald feature group. The English archive interface calls it “Expanded Reginald menu.” |
| reginald-worklist.tsv | A private index of dorm, shop, teacher schedule and lesson groups. Edit the corresponding IDs in pack/strings.tsv. The index includes context around the feature messages. |

English title captions include Language and More. The English dialogue caption is Town Magic. Japanese uses 言語, 次へ, and 町の魔法. The Japanese NPC name is テツ. Italian uses Lingua, Altre, and Opzioni. The starter seeds metadata for these languages and Russian. Review every caption in the intended language. Return uses the active title archive’s existing button art. For other native button pictures, locate the texture in catalog.json and supply replacement normal/highlight PNGs through pack/art.

Run the menu proof before submitting. It builds the actual rounded button textures, preserves their normal/highlight states and 46-pixel three-row anchors, and checks native label width. Shorten an overlong caption. Avoid changing the size of one word to force a fit.

    python author.py proof --locale ru --out private/ru-proofs

The resulting menu-buttons.png shows the compiled artwork. keyboard.png is an inspection sheet of the upper and lower keyboard layers drawn with the compiled game font. Use the ROM preview to test the interactive screens.

## Which characters a player can enter

pack/input.json has four working fields besides its schema version:

- **alphabet** lists the characters a player must be able to type. Include lowercase, uppercase and language-specific letters, such as ё and Ё.
- **displayOnly** covers additional signs or characters needed in dialogue and artwork.
- **keyboard** selects inherit or custom. A custom ABC layout has five rows of ten single UTF-16 units in upper and lower. Spaces can be used for blank cells. Keep action keys outside these arrays. For an alphabet without a starter preset, supply --alphabet when starting the pack.
- **glyphs** supplies metadata for original PNG masks when the cartridge lacks a suitable donor. Each key is U followed by four uppercase hex digits, such as U0416. Each entry has integer left, width and advance metrics. Put its 11×11 RGBA alpha mask in pack/glyphs/U0416.png. Actual ink must be present for a non-space glyph.

    python author.py input --locale ru
    python author.py input --locale ru --templates private/glyph-templates
    python author.py check --locale ru

The validator compares the declared alphabet to the keys. A missing letter produces “No input key for …”. It also checks title labels, key outputs, declared display characters and new codepoints introduced by edited text against the reference font maps. A character missing from the cartridge donor requires original mask artwork. The templates command writes blank canvases outside the pack for the required codepoints. Draw the glyph, copy the finished PNG into pack/glyphs, and declare its metrics. For example, a ten-pixel-wide character can use left 0, width 10 and advance 11. Test proportional spacing, pairs, accents, clipping and baseline at native resolution.

## Native resources and verified behavior

The font archive is romfs/ui/menu_font.tarc. LC, DF_kyougeki and DF_shm_gothic have separate CMAP Unicode maps, CWDH bearings/advances, and TGLP image sheets. For each requested missing glyph the compiler looks for a local cartridge donor in menu_acceptable_use_policy.tarc / LC_full.bcfnt. It transfers the mask into the target cell, aligns its baseline, adjusts its advance, updates the coverage tables, rebuilds the archive and reparses the saved glyph. Existing glyphs keep their original metrics and mapping. The pinned font tools are bcfnt.py and font_patch.py in addition to the codec scripts listed in the engine guide. Offline button proofs also use ui_font.py and tools/fonts/Grandstander.ttf from the same pinned upstream revision. Place them in TONGARI_ART_CODECS by basename. The normal online workflow downloads and verifies them automatically.

The English common engine’s keyboard data starts at virtual address 0x59BED8. The upper ABC table is page 2 and lowercase is page 10. Each page has 66 pointers. An ordinary grid key uses column × 6 + row. The compiler clones the tables, maps a key to a NUL-terminated UTF-16 string and selects the installed locale’s table for both key labels and key presses. The original tables remain in use for restricted ASCII-capital/kana and numeric fields. Typing a Cyrillic character in the ordinary name field inserts the Cyrillic Unicode value. A font alias by itself changes only appearance.

In the Japanese and English releases, none of the three ordinary UI fonts maps the 66 Russian letters. The cartridge’s full LC donor maps all 66. A Russian test pack rebuilt all three fonts and both ABC layers. Upper- and lowercase key insertion was checked in the compiled preview and multilingual executables. The Italian 1.9 release provides a different example. Its three font maps draw à, è, é, ì, ò and ù in place of six punctuation symbols on the ABC keys; its original ABC key tables still contain those punctuation codepoints. New custom layouts can store the actual accented letters.

A font can list a character whose pixel cell is empty. The input checker uses ink coverage as well as the character map. For example, the cartridge’s full donor lists «, », Š and € with empty cells. Add these characters to `displayOnly` or the typing alphabet when your language uses them. Running `author.py input --locale fr --templates private/glyph-templates` identifies the missing cells and prepares masks for you to paint. Supply a visible RGBA mask and metrics for each missing character. The compiler preserves the mappings of neighboring characters when replacing an empty cell. The kit includes pixel fallbacks for the en dash, em dash and middle dot used in the English reference.

Before a release, type a representative name, save it, restart, and check the name in dialogue, the profile and another input screen. Check backspace, case switching, restricted fields and the title menu. Physical-device testing and additional IMEs, shaping or alphabets beyond the two 50-key ABC layers need separate qualification. The current adapter targets the verified Game 4 name/text keyboard; check custom design, magic-word and other specialized input screens independently.

[Upstream Italian font builder](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/scripts/build_fonts.py) · [Reference coverage data](input-reference.json) · [Input profile schema](../schemas/input.schema.json)

Maintainer verification can use Unicorn and `python tools/check-keyboard.py CODE.BIN PACK/input.json` on an extracted solo preview, or add `--active N` for its installed locale index in the multilingual build. It exercises both table lookups, the actual key-loading and text-insertion instructions, and the restricted-mode routing.
