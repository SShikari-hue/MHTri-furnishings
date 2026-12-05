# How it works: furnishings in Monster Hunter Tri (PAL RMHP08)

Source: the decomp [InusualZ/mhtri-decomp](https://github.com/InusualZ/mhtri-decomp) (USA), "note trade" in
`lobby/lb_quest_screen.cpp`, with the key points verified on the PAL `main.dol` and in game.

## Where the state lives

Everything is in the character block (`Q_UserData`), which is both in the save file (slot base
`0x48 + 0x6000 * slot` in `data00`) and in Dolphin's RAM (pointer at `0x80796D40` on PAL, into MEM2).

| Offset | Size | What |
|---|---|---|
| `+0x5270` | u8 | genre of the research in progress |
| `+0x5271` | u8 | points it will add (pending) |
| `+0x5272` | u8 | genre that receives the bonus points |
| `+0x5273` | u8 | bonus points (pending) |
| `+0x5274` | u16 | `seed04`: seed of the visit bonus |
| `+0x5276` | s8 | online quests left before the research ends |
| `+0x5278` | u8 × 4 | `reward[g]`: index (0-5) of the furnishing genre `g` gives at 100 points |
| `+0x527C` | u8 × 4 | `points[g]`: points collected per genre |
| `+0x5280` | u16 × 4 | `seed10[g]`: seed of the offers per genre |
| `+0x5288` | u32 | furnishings owned: bit `genre * 6 + index` |

Genres: Crafts, Art, Sculpture, Curios; six furnishings each.

## The next furnishing

- `reward[g]` is decided in advance and saved: when genre `g` reaches 100 points you get that furnishing,
  whether you already own it or not.
- A new `reward[g]` is drawn with `ran_suu(1) % 6` on the frame you close the "item received" window.
  `ran_suu` channel 1 advances every frame, so the result depends on the exact moment you close it.
- To steer it: make a Dolphin save state (Shift+F1) while the window is open, close it, check the new
  next furnishing, and reload the state (F1) until it's one you don't own.

## The offers

- Each genre has 6 goods, picked from a list of 39 by the genre's `seed10`; each one has a kind that sets
  how its points vary (a dice table) and, for some kinds, bonus points for another genre.
- The visit bonus (from `seed04`) adds 5 points to some offers: one genre, or one kind of goods.
- The points are fixed when the list is created. The game only shows a range on screen; the tools show the
  exact value.
- After each online quest that isn't abandoned, the research counter drops by one, `seed04` advances 2 steps
  and every `seed10` advances 50 steps: that is why the offers change between visits.

Random number generator: `ran_suu(ch)`: `s = (max(s,1) * 176) % 65363`, four u16 channels.

## In-game verification

- The offers per genre (goods, order and points) matched the game.
- Finishing a research added the predicted points.
- Two predicted furnishings came out as shown: *Mohran Fang Objet* (Crafts) and *Twisted Horn Objet*
  (Crafts), each turning the owned bit on.
- Live reading of Dolphin's RAM (Linux): the next furnishing changes on screen the moment the window closes.

## Not verified

- North American version (RMHE08): the save layout should be the same; the RAM pointer is derived from the
  European one.
- Windows and macOS live reading follow the same approach as Dolphin Memory Engine but haven't been tested.
