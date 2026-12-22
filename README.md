# City Maker 3 × On the Run: English patch

An English translation of the PSP game 街ingメーカー3×逃走中 (Machi-ing Maker 3 x Tousouchuu,
ULJS00242). Dialogue, menus, system messages and interface art are in English, and X is the
confirm button.

This repository contains no game files. You need your own ISO of the original Japanese game.

## What the patch adds

The patch comes in two editions. **Translation only** is the game as it was made, in English.
**Translation + town info** also shows town information the game keeps to itself:

- **Homes:** walk up to one and a second bubble shows how happy the family is, what it still
  requires (road, job, school, police, fire, clinic, shop, quiet), how many residents have a job
  and how many live there.
- **Workplaces:** opening hours, jobs filled, and the distance from the last home you visited,
  out of the 40 squares a resident will travel to work.
- **Job range:** while a home's bubble is open, the workplaces its residents can reach blink green.
- **Town Info:** free homes, open jobs, and residents with and without work.
- **Select Building:** opening hours, and families and residents or jobs, on every row.
- **The Boss's help topics** explain roads, job range and happiness.

In both editions the patched ISO is much smaller (37 MB instead of 181): the disc's firmware
update and its padding are left out.

## Screenshots

| | | |
|---|---|---|
| ![Title screen](screenshots/title.png) | ![The town, with the date, population, popularity and points panel](screenshots/town.png) | ![The town menu](screenshots/menu.png) |
| ![The list of buildings to choose from](screenshots/build-list.png) | ![Details of a building before placing it](screenshots/building.png) | ![A conversation with the Boss](screenshots/dialogue.png) |
| ![The Quarterly Report](screenshots/quarterly-report.png) | ![The On the Run menu with the controls](screenshots/on-the-run-menu.png) | ![The start of an On the Run round](screenshots/on-the-run.png) |

## How to patch your game

1. Open the [Releases page](../../releases/latest) and download two files into the same folder:
   - a translation file (do not unpack it): `mm3t-english-data-plus.zip` for the translation with
     town info, or `mm3t-english-data.zip` for the translation only
   - the patcher for your computer: `windows`, `macos` or `linux` (unpack this one)
2. Give the patcher your ISO:
   - **Windows:** drag the ISO onto `mm3t-english-patcher.exe`. If Windows says it
     "protected your PC", choose *More info*, then *Run anyway* (the program is not signed).
   - **macOS** (Apple-silicon Macs): right-click the program and choose *Open* the first time,
     then drag the ISO into the window and press Enter.
   - **Linux:** `./mm3t-english-patcher /path/to/game.iso`
3. After about a minute the English game appears next to your ISO with `-patched` added to
   its name. Your original file is not changed.

Play the patched ISO in PPSSPP, or copy it to the `ISO` folder of a PSP with custom firmware.

Nothing is installed on your computer. When the translation is updated, you only need the
new translation file. To change edition, patch your original ISO again with the other file.

**If it says the SHA-1 does not match:** your ISO is not the same dump the patch was made for
(SHA-1 `cddb8a7dfba97462f7526a7c79b41ffba41337ff`), or it is already patched.

## Support

The patch is free and always will be. If you enjoy it:

<a href="https://buymeacoffee.com/retrokingarthur"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="41"></a>

## Licence

The tools and the English translation are free software under the GNU General Public License,
version 3 or later (see `LICENSE`). The executable decrypter follows GPL code from PPSSPP and
libkirk.

Not covered by that licence:

- The font in `data/font/` is M PLUS Rounded 1c, under the SIL Open Font License (`data/font/OFL.txt`).
- The game itself, its Japanese text (kept beside the English in `data/text/` so the tools can
  match it) and its artwork belong to their owners. This is an unofficial fan translation, not
  made or supported by the game's publishers.
