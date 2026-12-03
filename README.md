# Game 4 language packs

This repository contains the contributor tools for *Tongari Boushi to Mahou no Machi* on Nintendo 3DS, title ID `00040000000B4A00`. A translator can prepare their own cartridge, inspect Japanese, English and Italian references, edit a new locale, build a playable preview ROM and deliver one validated ZIP.

**Point your coding agent at [AGENTS.md](AGENTS.md).** It gives the working order, commands and acceptance checks. The [format and engine guide](docs/engine-guide.md) explains the game data and the [qualification record](docs/reference-qualification.md) lists verified coverage and remaining gaps.

## Start a language

Install Python 3.11+, Node 20+ and the Python packages in requirements.txt. The preparation command uses CTRTool 1.1.0 and xdelta3. Building the preview also uses 3dstool 1.2.6. The executables can be on PATH or passed by full path. [CTRTool](https://github.com/3DSGuy/Project_CTR) · [xdelta3](https://github.com/jmacd/xdelta) · [3dstool](https://github.com/dnasdw/3dstool)

```sh
python -m pip install -r requirements.txt
python author.py prepare --rom "path/to/clean.3ds"
python author.py start --locale fr --name "Français" --credit "Your translation team" --rights "Replace this with your actual provenance and permission to submit."
python author.py check --locale fr
```

Translate the required menu captions in `manifest.json` and check `input.json` for the typing alphabet and both keyboard layers. See [menus, fonts and keyboard input](docs/menu-and-keyboard.md).

Edit `private/reference/packs/fr/pack/strings.tsv`. Use the adjacent glossary and catalog to find records, constraints and image targets. The initial strings are reference material. Choose the scope, test scenes and name conventions before translating large batches. Substitute your locale in all commands.

```sh
python author.py explain msg.32083.16
python author.py lookup term.npc.1000.name --profile it
python author.py build --locale fr
python author.py deliver --locale fr --qa "path/to/QA.md"
```

Open the generated `private/reference/packs/fr/preview.cci` in Azahar. The bilingual master uses the title screen’s **Other → Language** menu. The individual contributor preview opens directly in its working locale.

## Send the pack

The deliver command prints one `tongari4-<locale>-<digest>.zip` and its SHA-256. Attach the ZIP to a [Language pack submission](https://github.com/darkenedforest/tongari-3ds-language-pack-standard/issues/new?template=language-pack.yml). For a large ZIP, put it in a release on your fork and paste the download link into the issue. The maintainer can verify and receive it against the assigned catalog with `python submission.py receive PACK.zip catalog.json received-pack`. Keep full ROMs, extracted references, existing translations you lack permission to redistribute and game saves in private storage.

See the [authoring workflow](docs/authoring.md), [catalog contract](docs/format.md), [terminology rules](docs/terminology-qa.md) and [Game 1 language reference](docs/game1-reference.md).
