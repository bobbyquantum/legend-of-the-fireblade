# Credits and licences

Legend of the Fireblade is by **Bobby Quantum**, made with Claude (Anthropic), which wrote most of the code, the tools
and the music under his direction.

| What | Licence |
|---|---|
| Code: `game/`, `amiga/`, `a1200/`, `a500/`, `neogeo/`, `godot/` (scripts, scenes, shaders, web page), `tools/`, `.github/` | [MIT](LICENSE) |
| Art, music, sound effects, levels, story and docs: `art/`, `audio/`, `levels/`, `docs/`, and their converted copies in `godot/shared/` | [CC BY 4.0](LICENSE-ASSETS) |
| The third-party material below | Its own licence |

To credit the art, music or levels: *"Legend of the Fireblade by Bobby Quantum, CC BY 4.0"*, with a link to this
repository, and say if you changed them.

## How the art was made

Most of the art is AI-generated and then worked on: Kaela, the enemies and bosses, the backdrops, houses, gates, story
pictures and HUD icons started as pictures from OpenAI's GPT Image, most of them through ElevenLabs, made from Bobby's
concepts and prompts. Scripts in `tools/` cut them into frames, reduce them to the Amiga's palettes and fit them
together. The concept art in `docs/concept/` was partly made with ChatGPT and other image generators. Many source pictures still carry their
Content Credentials (C2PA) metadata, which says so.

The law on copyright in AI-generated pictures differs between countries and isn't settled. The licence above covers
whatever rights there are; where there are none, there is nothing to license.

The tilesets, the effects and the font sheet are made by code in `tools/`.

## Sound

- **Music**: written for the game, as ProTracker modules made by `tools/audio/make_mods.py`.
- **Sound effects**: synthesised from scratch by `tools/audio/synth_sfx.py`.
- **Recorded instruments** in the music: VS Chamber Orchestra 2 Community Edition and the Versilian Community Sample
  Library, by Versilian Studios, both [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
  [`audio/samples/CREDITS.md`](audio/samples/CREDITS.md) lists every one.

## Other people's work

- **Font**: the X11 `misc-fixed` 8x13 bold font, public domain.
- **Godot Engine** (MIT) is inside the web and Android builds. Its licence and the notices of everything it contains are
  in [`godot/shared/licences.txt`](godot/shared/licences.txt), which ships inside those builds.
- **libgcc** is linked into the Amiga build, under the GPL with the GCC Runtime Library Exception, which lets programs
  built with GCC use any licence.

## Not included

The game needs an Amiga Kickstart ROM to run in an emulator. Kickstart is copyrighted and isn't in this repository or
its releases: use your own, or the free AROS ROM that FS-UAE has built in.

The arcade version uses no SNK file: its system ROM (`neogeo/system/`) is written for this game.

Amiga, Kickstart, Neo Geo and the names of other games mentioned in these docs belong to their owners. This project isn't
connected with them.
