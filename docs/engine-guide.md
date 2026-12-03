# Game 4 engine guide for translation agents

## Cartridge and resource structure

The Japanese Game 4 title ID is 00040000000B4A00. The .3ds/.cci cartridge is NCSD. Partition zero is the game NCCH. ExeFS contains the program, banner and icon. RomFS contains game assets. Most relevant archives use the TBAF container and the .tarc extension. An entry has an identity, stored offset/length, decoded length, and compression state. Game resources include LZ11 members. A byte offset in an extracted release is specific to that build. A contributor identifies a field by the logical ID in the assigned catalog.

The master uses a common gameplay executable. The in-game title menu reads the installed locale list. Other → Language selects the preference for the next launch. The website selects which packs to install. Gameplay options belong to the integration maintainer. Changes to event actions, save flags, code, archives or guessed offsets should never be submitted in pack/.

## Dialogue, choices and one-line messages

RomFS/message/message.tarc contains four members. message.rndx indexes message.rdbt. onemsg.rndx independently indexes onemsg.rdbt. A little-endian index entry is three unsigned 32-bit words: group ID, byte offset, byte length. Inside a RESO message group, the slot count is at +4 and the length/offset pairs start at +16. UTF-16LE slot bodies may share storage. Flat one-line records have a separate onemsg.GROUP.0 identity. The compiler changes offsets and lengths consistently when text grows and preserves unedited native controls.

Use this command on every unfamiliar placeholder or choice:

    python author.py explain msg.32083.16 --profile en

The result contains text, placeholder positions, raw UTF-16 units, decoded command operands, and a description for known commands. The same operation works on the Japanese and Italian profiles. If a group was added by the English feature set, the earlier profiles can report an absent ID.

| Representation | Meaning and editing rule |
| --- | --- |
| <X1>, <X2>, … in a real catalog | Each number indexes a protected sequence in this individual record. The meaning can differ between records. Keep the sequence and position relative to the affected words and choices. Run explain to see the exact original words. |
| Native message command | Many commands begin with UTF-16 U+0024, use operands encoded as U+8000 plus a numeric value, separate operands with U+0027 and terminate with U+003B. The upstream notation [$19'65] describes an opcode and destination operand. The public pack uses a protected placeholder. Never type the command bytes or invent operands in strings.tsv. |
| U+0000 and U+000C | The upstream text pipeline divides pages/fields at NUL and retains a control tail that can contain form feed. Their placeholders carry exact native units through compilation. A record can have several pages before its tail. |
| ▼, U+25BC | The dialogue renderer uses this as a line marker. In the native dialogue compiler the two TSV characters backslash+n also produce this marker. Some single-line labels draw the triangle literally. Check the consuming screen. A known English shop-pricing issue involves this distinction. |
| TSV escapes | A physical line is one ID, one tab, one value. Use two backslashes for one literal backslash. Save UTF-8 without BOM, NFC, with a final newline. Never paste a physical newline into a field. |
| Choice markers | Released scripts use native commands 18 and 19 in choices, with operands linking to reply slots. Command 55 occurs at the start of choice lists. Preserve the number, order, destinations and trailing controls. A menu’s selected position may drive a gameplay variable. Translate the caption in each original position. |
| Dynamic text | Names, control effects and gendered endings can be inserted at runtime. [$500] is a documented name-handler anchor. The Italian extension uses [$599] for o/a and [$598] for i/e. Count the displayed text after expansion when checking fit. An unidentified command remains an opaque placeholder until its behavior is verified. |
| Legacy synthetic examples | The examples exercise <P>, <Xn>, color tags and term forms. The real exporter represents protected sequences with the exact numbered controls declared by each target. |

The tagged Italian renderer uses different constraints for dialogue, letters and short choices. Its choice builder budgets 15 characters in a 16-unit consumer and measures roughly 150 pixels for that particular menu treatment. These are profile-specific observations. Run the preview against the actual pane, proportional glyphs, page breaks, longer player names and both branches of a choice. [Pinned message format](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/scripts/reso.py) · [Pinned layout and choice compiler](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/scripts/build_text.py)

## Event bytecode

RomFS/script.tarc contains EVSC event records and actor scripts. The event and actor record indexes are paired with their own data stores. EVSC3.00 uses eight-byte tokens arranged as prefix expressions. In the upstream disassembler, 0x061 displays a speaker/file/line dialogue, 0x063 is used by one-line prompts, 0x08E writes a variable, 0x08F reads one, and conditional/unconditional jump targets refer to positions inside the event. These instructions select game behavior and message IDs. A dialogue translation changes the referenced record. Preserve reply ordering and action semantics. If a new action is required, record the event ID, source choice and expected result in QA.md for the maintainer. [Tagged EVSC decoder](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/scripts/evsc.py)

## Names, items, spells and fixed UI

- NPCs use 284 records of 176 bytes. The English display catalog comes from NpcData.npdt. Its first record begins at byte 36. The RNDX IDs associate each row with NpcDataOfs.rdbt. NpcDataVlg.npvdt contains the first 160 corresponding village rows after a 12-byte header. The Japanese references align by row across these stores, including byte-identical records that belong to separate IDs. English leaves Japanese names in the two companion stores. Italian localizes all three. The new-locale compiler synchronizes mapped text fields by row while preserving non-text bytes. This relationship is exercised in the playtest build.
- The record’s name starts at UTF-16 unit 6, with 10 units including termination in the ordinary layout. The adjacent pronoun field starts at unit 16 and has 6 units. A released long name can occupy both fields. The catchphrase starts at unit 22 and has 18 units. Six ending fields start at unit 40 and have 6 units each. Catalog limits follow the source record shape. An explicitly empty phonetic/grammatical field is allowed when the catalog marks it allowEmpty. Never truncate a spelling silently.
- Item and product names live in RESO stores inside item/item_common.tarc and ucc/ucc_common.tarc. Spell vocabulary also appears in ui/menu_input_magic.tarc. A slot may contain several strings separated by NUL. term.item, term.ucc and term.spell IDs distinguish the archive member, slot and field. Translate fields in place by ID. Keep related forms in the manifest when the locale needs inflections.
- The three supported common.tarc tables are MenuString, ItemSlotWindowMessageData and GameCoinShop. The table contains a UTF-16 pool and relocated pointers in records. The compiler rebuilds the pool, preserves non-pointer fields, relocates each pointer and updates the table header. table IDs retain the row and field within that table.
- code.ui IDs represent reviewed string loads in the common executable. The preview builder verifies the reference fingerprints and writes the submitted string through the maintainer adapter. Contributors supply text within its limit. The four shop-results strings have independent targets. Mail and player-shop labels include their full prefixes and player identifiers. Keep <X1> in the mail sender caption. It restores the six native placeholder circles. For the unit suffix, check both the empty-caption and character-table contexts. For the two additional literal copies, `author.py lookup code.ui.43e71a25edf5f8a6` and `author.py lookup code.ui.7e6220bb34193dff` report their physical offsets and reference hashes. Their runtime readers are unverified.

## Shared gameplay and the Expanded Reginald menu

The browser offers one gameplay checkbox. Every installed language uses the same event program for the selected build. Contributors translate the associated dialogue, choices and button artwork. They can inspect the English, Italian and cartridge reference profiles independently.

| Surface | Standard build | Expanded Reginald menu |
| --- | --- | --- |
| Dorm menu, schedules and travel | Original menu routes, doors, spells and teacher schedules | Town Magic, lesson help and eight teacher shortcuts. Each of the four teachers offers Town Magic in the staff room and classroom menu. The original schedule choice remains available. Italian 1.9 used unconditional changes to seven door events. The merged option uses the common engine’s conditional doors. |
| Money, bonds, restocking, materials | Original gameplay hooks | Shared convenience hooks and localized menu choices |
| Hold B during dialogue | Original newly pressed input | Holding B requests fast text. The native typewriter input was exercised with held and newly pressed buttons. |
| Classmate conversations | English 1.47 topic eligibility, including 468 student stories, with localized dialogue | Same eligibility |
| Gifts, relationships and the English story edit | Events 105003, 128080 and 159010 use the English release records. The gift and relationship changes are shared with the Italian release. | Same records |
| Built-in downloads | English-added downloadable items, shops and mall are available on the common engine | Same content |

The event comparison covers all 3,811 IDs seen in the pinned releases. There are 3,736 stock events, 61 shared changes, two English-only changes and 12 differences between the translations. The standard output contains 3,778 records. Expanded contains 3,812. One additional teacher event keeps the schedule and town options available separately. Both outputs were re-extracted and compared record by record, along with all companion archive members and 14 native option-hook words. The Japanese-only standard recipe returns the original cartridge and uses its original content. Physical-console playthroughs of individual options remain a separate check.

The invitation bouquet uses event 128080. In both patch policies, `msg.99033.7` asks which relationship the player wants. In `msg.99033.8`, answer 0 means romance and answer 1 means friendship. Preserve those meanings when translating. The Japanese standard cartridge by itself retains its original confirmation dialogue. The integrated Japanese pack supplies the relationship choices used by the merged event.

The compiler reuses the translated Town Magic caption from `msg.32082.4` for all eight teacher shortcuts. Reply slots and event IDs are generated by the builder. The teacher’s options use the current speaker and return to that teacher. The standard policy restores ordinary teacher and dorm menus. The expanded solo preview exercises the same shortcuts as a submitted ZIP.

## Bag clock

Set `clockFormat` in the pack manifest to `12h` or `24h`. You can also pass `--clock-format 24h` to `author.py start`. The English and Japanese references display a 12-hour clock. The Italian release displays 24-hour time. Existing contributor packs without this field use the English reference format.

The builder sets the hour calculation and the seven time panes in `menu_pc_action.tarc` together. The 24-hour layout hides the AM/PM markers and positions the digits using the Italian release geometry. Check noon and an evening time in the bag after switching languages. The gameplay schedule uses the same hours in both formats.

## Recipe menu titles

The last member of `romfs/ucc/ucc_common.tarc` stores 35 recipe-menu rows with 23 distinct title pointers. Entries named `term.ucc.5.<row>.0` edit those titles. Use the first row number that shares the pointer. The builder updates every row that refers to that title and preserves each row’s other fields. The English release keeps an earlier Japanese string pool before its English titles. The builder preserves those earlier bytes.

Recipe titles can differ from the product name, recipe instructions and the words used in dialogue. Review those surfaces together with the glossary. The 35 native rows have the same alias groups in all three release profiles.

## Downloadable items and shops

The English feature profile supplies 147 item archives, 24 shops and one mall under `romfs/content`. The contributor catalog includes 246 fixed text fields in these files. Search for `term.dlc.item.6500.name` to find an item name. The inventory table also has a record numbered 6500 with placeholder wording. Edit the DLC record for the downloadable item.

Each shop has a keeper, shop name, recommendation caption and featured-item line. The mall has a name, hours caption and keeper. Use the **filename’s number** in the catalog ID. For example, `term.dlc.shop.05.name` edits the label in `dlshop_05.tarc`, whose embedded record is numbered 14. Preserve both numbers. Five shop recommendations have a verified merchandise ID and a matching item name. The validator checks the translated name or an approved grammatical form in those five lines. Review the remaining recommendations in context.

The merged release supplies Italian and Japanese names for the bundled downloads. Twenty-three Japanese item names come directly from the cartridge’s pre-download records. The other 124 Japanese item names and all 147 Italian item names are new adaptations of the English release. Shop and mall interface text is localized separately from product and shop artwork. Recommendations use the same installed item names as the inventory. Export the complete set of 246 merged labels from your prepared workspace:

    python author.py download-names --locale ja private/merged-ja-downloads.tsv
    python author.py download-names --locale it private/merged-it-downloads.tsv

These are integration references. The original Italian 1.9 cartridge profile contains its original pre-download data. The Japanese-only standard installer selection preserves the original cartridge byte for byte.

Use the capacity shown by `author.py lookup`. Item names have space for 19 UTF-16 units. Shop keepers have 10, shop names 24 and the two recommendation lines 30 each. Mall labels use the verified extent of each original string. The compiler preserves the terminator, adjacent fields, prices and stock. The catalog also indexes 24 shop images and 215 embedded CGFX texture levels. Search `romfs/content/` in the catalog to find these. The English profile also includes 76 downloadable clothing textures in 38 pairs.

## Art and layouts

1. Search catalog.json for the archive, texture or pane. The image surface includes the RomFS path, TBAF member hash and occurrence, and nested resource path. Duplicate member names exist in real magazine assets.
2. Run author.py image with the exact art ID to decode its PNG locally. For UI, the adapter opens a TBAF member, decompresses it where necessary, traverses the DARC directory and reads BCLIM dimensions/format from the CLIM/imag footer. BCLIM uses tiled image data; ETC1 and ETC1A4 have different alpha handling.
3. Work at the assigned dimensions. Keep the original composition, edges, alpha, typography, borders, active/pressed states and color format. Label artwork may appear in normal, highlighted and animated variants. Supply only the permitted replacement PNGs. A partial delivery should identify inherited graphics in QA.
4. For a model texture, the adapter identifies a CGFX TXOB object and checks its size, native pixel format, dimensions and data bounds. The catalog includes textures in the model archives and individual .bctex and .bcmdl files under romfs/model. A texture with several resolutions has a full-size art ID plus separate /mip1, /mip2 and smaller surfaces. Supply a changed full-size PNG to regenerate its smaller images with a box filter. To control a small sign at a distance, supply a PNG for that level’s own ID. A supplied level takes precedence, including a PNG identical to the reference. Every level retains its native format and byte length. Search the catalog for a texture name such as mall_01 and review each model that uses it, including the escalator and concourse. Preserve UV placement across seams and atlas regions.
5. Rebuild using author.py build. UI pictures are re-encoded into the original native format, including ETC, and retain the original encoded size. BCLYT txt1 panes use bounded UTF-16 storage. The compiler checks writable space, preserves untouched panes and named parts, and reparses the native structures. Game logic may write to these panes at runtime. Verify actual menu transitions, glyph size and tap targets in the game.

For clothing artwork, search for `.tchnk` in the catalog. Both loose files and named archive members have art IDs. The 16-byte header records format, width, height and total byte length. Type 3 uses ETC1A4. Type 5 uses RGBA5551 with one-bit alpha. Export with `author.py image`, paint at native dimensions and place the PNG in `pack/art/<id>.png`.

A garment can have a main texture and a `_r.tchnk` copy. Editing either regenerates both when the companion name is unique in the same directory or archive and its dimensions match. Supply both PNGs for independent edits. Supplying the original PNG for one companion preserves that copy byte for byte. Check opaque and transparent regions in the preview, particularly edges that become one-bit alpha in the alternate copy.

The five codec scripts are retrieved from one pinned upstream commit and checked against SHA-256 before use. For an offline build, point TONGARI_ART_CODECS at a directory containing unmodified tbaf.py, darc.py, bclim.py, bclyt.py and cgfx.py from that revision. Schema 2 uses additional pinned font readers and supports native glyph masks and ABC key mappings. See [menus, fonts and keyboards](menu-and-keyboard.md) for exact offline dependencies and verification. [Tagged art build](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/scripts/build_images.py)
