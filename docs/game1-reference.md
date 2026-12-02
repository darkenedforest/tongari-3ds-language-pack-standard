# Game 1 reference, Game 4 picker

A read-only filesystem inspection of the North American Game 1 DS reference (game code YNNE) found five slot-suffixed sets for title-menu and title-data resources (e, f, g, i, s), with corresponding variants elsewhere. The files prove language-separated resource families; they do not prove which slots this region exposes, how the firmware selects them, or whether a manual in-game picker exists.

For Game 4, verify the original Game 1 display and navigation on an emulator or hardware before claiming a visual recreation. Use native Game 4 menu styling and navigation for any new language option, rather than transplanting DS assets. Isolate locale preference from Reginald feature choices and save state. Audit title, independent 2D resources, font, menu/pane text, dialogue and event messages as one locale switch. Use only versions accepted by the build; report an unsupported locale and a predictable fallback rather than mixing languages silently.
