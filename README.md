# MHTri furnishings

An app for Monster Hunter Tri (Wii, Dolphin) that shows, for each Decor Center genre, **which furnishing you
get at the next collection and whether it is new or a duplicate**, plus the **exact points** of the goods on
offer. It reads Dolphin's memory **live** while you play; when the game isn't running it shows your last save.

![screenshot](app/docs/screenshot.png)

## Usage

1. Download the file for your system from the [*Releases*](../../releases) page and run it (nothing to install).
2. The app finds your Dolphin save by itself. If it can't, or you want to use another one, press
   **Change folder…**: Dolphin's user folder, the `Wii` folder or the folder holding the `data00` files all work.
   If the folder has several saves, pick the one to use. **Choose file…** lets you point at the file directly.
3. On the left, each genre with its points; on the right, the furnishing it gives at 100 points, marked
   NEW, DUPLICATE (already collected at the Decor Center) or ALREADY HAVE IT (obtained another way, e.g.
   from the trader). At the top, your progress towards the furnishings award.
4. Below, the Decor Center offers of each genre, in the same order as in the game, with the exact percentage
   each one adds (the game only shows a range) and any bonus for another genre. They show up once the
   current research is finished.

The next furnishing is drawn when you close the "item received" window. To steer it: when the window appears,
make a Dolphin save state (Shift+F1) and close the window: in live mode the new next furnishing shows up right
away. If it says DUPLICATE, load the state (F1) and close the window a moment earlier or later; when it says
NEW, save in game.

### Decor Center list and award

The game keeps two separate records. The Decor Center's reward list only counts furnishings collected there:
one bought from the trader stays blank in that list, and the Decor Center can still give it to you. The
**furnishings award** instead counts every furnishing you ever obtained, from any source, and needs **20 of
the 24**. The app shows both: per genre, how many come from the Decor Center and how many from elsewhere, and
the award count at the top.

## Live or from the save

When Dolphin is running Monster Hunter Tri, the app reads the emulated RAM and refreshes 4 times per second
(at the top: *● Live from Dolphin*). It never writes to memory. Otherwise it shows the last save and switches to
live reading as soon as you start the game.
With several Dolphins open, it uses the one where the game is moving, not one that is paused or frozen.

| System | How it reads memory | Permissions |
|---|---|---|
| Linux (Flatpak too) | Dolphin's shared memory file, through `/proc/<pid>/fd` | none |
| Windows | `ReadProcessMemory` on the Dolphin process | none |
| macOS | `task_for_pid` | must be started with `sudo` from Terminal; if the system refuses, the save is used |

## Where it looks for the save

| System | Dolphin user folder |
|---|---|
| Windows | path in the registry (`HKCU\Software\Dolphin Emulator`), `%APPDATA%\Dolphin Emulator`, `Documents\Dolphin Emulator` (OneDrive too) |
| macOS | `~/Library/Application Support/Dolphin` |
| Linux | Flatpak `~/.var/app/org.DolphinEmu.dolphin-emu/data/dolphin-emu`, `~/.local/share/dolphin-emu`, `~/.dolphin-emu`, Snap |

It honours `NANDRootPath` in `Dolphin.ini`. For a portable Dolphin (`portable.txt`) use *Change folder…*.
Versions: European RMHP08 (verified in game), American RMHE08 (same save layout, not verified).

## Downloads

| | x86-64 | ARM64 |
|---|---|---|
| Windows 10/11 | `MHTri-furnishings-windows-x64.exe` | `MHTri-furnishings-windows-arm64.exe` |
| Linux (glibc 2.35+) | `MHTri-furnishings-linux-x64.AppImage` | `MHTri-furnishings-linux-arm64.AppImage` |

There is no ready-made macOS build; you can run it from source (see below).
The executables are not signed. On Windows, the first time: *More info* → *Run anyway*.
On Linux: `chmod +x MHTri-furnishings-linux-*.AppImage`, then double-click it (works with Flatpak Dolphin too).

## Command line

`furnishings_portable.py` is the same tool without a window: one file, only Python 3 needed, same results as
the app (live reading included).

    python furnishings_portable.py            next furnishing per genre, research status, Decor Center offers
    python furnishings_portable.py --watch    stays open and updates live while you play

`--help` lists the other options (`--find`, `--save`, `--dolphin`, `--slot`, `--no-live`).

## From source

You need Python 3.8+ with tkinter (on Linux the `python3-tk` package):

    cd app
    python furnishings_app.py

To build the executable for the system you're on: `python -m pip install pyinstaller`, then `python build.py`
(on Linux it downloads `appimagetool` and creates the AppImage). The workflow `.github/workflows/build-app.yml`
builds all four executables (Actions → *Run workflow*, or a `v*` tag, which attaches them to the release).
After changing the app modules, `python make_portable.py` regenerates `furnishings_portable.py`.

The app stores its settings (chosen save, character, language) in `mhtri-tools/furnishings.json`, in the
user's configuration folder.

## How it works

Each genre's next furnishing is decided in advance and stored in the save; a new one is drawn by the random
number generator when you close the "item received" window. The offers and their points come from per-genre
seeds, also in the save. Details, offsets and in-game verification: [research.md](research.md).

Unofficial project, not affiliated with Capcom. Monster Hunter is a trademark of Capcom.
