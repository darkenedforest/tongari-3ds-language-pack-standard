# Game 4 surface map

The right column describes the pinned [Italian v1.9 project](https://github.com/chokercrave/mahou-no-machi-patch/tree/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2), not paths to upload. See upstream [architecture](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/docs/en/architecture.md) and [text database](https://github.com/chokercrave/mahou-no-machi-patch/blob/b6187bc5ede2a368a6de0d75f51cc5da47b71cf2/scripts/textdb.py).

| Surface | What to look for in the local dump | Pinned upstream reference |
|---|---|---|
| Dialogue | RomFS `message/message.tarc`, entries `message.rdbt` and `message.rndx` | `work/trad/batches/bNNN*.tsv`, `mNNN*.tsv`; `scripts/textdb.py` |
| One-line messages | Same archive, entries `onemsg.rdbt` and `onemsg.rndx` | Same text DB; give this namespace its own coverage |
| Events and choices | RomFS `script.tarc` → `evscript.rdbt/.rndx` and `actscript.rdbt/.rndx`; both released patches change the `evscript` pair; inspect `script_start.tarc` separately | `scripts/evsc.py`, `scripts/build_text.py` |
| Objects, products, spells | Text blobs inside archives; check individual member and record | `work/trad/batches/iNNN*.tsv`, `scripts/blob_texts.py` |
| NPC profiles and names | `npc.tarc` → `NpcDataOfs.rdbt/.rndx` with `NpcData.npdt`, `NpcDataVlg.npvdt` and name/trigger references | `work/glossary/npc_it.tsv`, `scripts/build_npc.py` |
| Menus, shops, bag strings | UTF-16 string tables inside `common.tarc` | `work/trad/tables/`, `scripts/strtable.py` |
| Layout UI and hard limits | DARC (.arc) / BCLYT text panes; preserve named parts | `work/trad/ui_trad.json`, `scripts/build_ui.py`, `work/trad/short_limits.json` |
| 2D art | BCLIM and other textures in local UI/layout/map assets: buttons, names, tabs, title, recipes, licenses, magazines, tutorial boards, credits | `work/img/labels/`, `scripts/ui_specs.py`, `scripts/mag_texts.py`, `scripts/tut_specs_*.py`, `scripts/build_images.py` |
| More graphical text | Signs on CGFX models; inspect labels, context and mip/alpha layout | `scripts/make_signs.py`, `scripts/cgfx.py` |
| Fonts | `ui/menu_font.tarc`: `LC.bcfnt`, `DF_kyougeki.bcfnt` and `DF_shm_gothic.bcfnt`; check glyph coverage, advances and icons; record missing glyphs via QA | `scripts/build_fonts.py`, `scripts/font_patch.py` |
| Hard-coded text | ExeFS `code.bin`; pin game version and identify a logical text target | `work/trad/code_it.tsv`, `scripts/build_code.py`, `work/v11/funcmap.tsv` |
| Shared features | ExeFS code, event instructions and paired text; keep outside locale-owned files logically | `scripts/options.py`, `scripts/fast_travel.py`, `scripts/patch_relationships.py`, `scripts/patch_shop_hours.py` |

The Italian batch export is a not-yet-covered, de-duplicated work list, not the full source corpus. Batch IDs can change on regeneration. A French batch import requires the exact upstream revision and unit map. Map back to canonical game records first, including passages served by DS translation memory, manual rewrites, items, and NPC entries. Do not copy the Italian or English translation as a fallback for new contributors unless it has been cleared for that purpose. Obtain stable logical IDs from a pinned catalog rather than treating `bNNN` line order or ARM addresses as universal.

[English v1.5 and Italian v1.9 source links and fingerprints](https://darkenedforest.github.io/tongari-boushi-to-oshare-na-mahou-tsukai-archive/patches/#3ds). This is a fan contribution standard and is not affiliated with the game's rights holders.
