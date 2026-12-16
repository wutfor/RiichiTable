# 清澄高校麻將社 · Single-player riichi mahjong

One human (P1) plays an East-only match against three bots. All four seats start at 12,000 points. The three entry points share one engine. Entering the same seed and making the same decisions reproduces a game across all three interfaces.

## Run

Extract the entire ZIP to a folder. Open a terminal in the folder containing `requirements.txt`. With desktop Python 3.11 or later installed, run:

```sh
python -m pip install -r requirements.txt
python v3_gui.py
```

| Version | Command | Controls |
| --- | --- | --- |
| Assignment table | `python v1_terminal.py` | Type a tile code to discard. At a claim prompt, enter its menu number or press Enter to pass. |
| Four-seat terminal | `python v2_grid.py` | Same inputs. Use a monospace terminal at least 85 columns wide. P1 sits at the bottom. Opponents’ hands are concealed. |
| Traditional Chinese GUI | `python v3_gui.py` | Click a tile to discard. Click 立直, then a highlighted eligible tile to declare. Choose 吃, 碰, 槓, 榮和, 自摸 or 跳過 when offered. |

The graphical version uses Python's Tkinter and the included PNGs. The only pip dependency is `mahjong`, which evaluates hand shapes and scores. On Linux, the system package for Tkinter may need to be installed separately.

The terminal asks for a seed. Press Enter for a random deal. The GUI opens a random deal and shows its seed in the header. Choose **新對局** to enter another seed, or launch any version with a seed argument, for example `python v3_gui.py 2026`. A new match replaces the current one. In the terminal enter `q` at any prompt during play to leave.

## Tile names and table markings

At the end of a hand, **儲存戰績** in the GUI or `s` in the terminal exports the seed, results and score changes for all completed hands to a UTF-8 text file.

| Codes | Tiles |
| --- | --- |
| 1M–9M, 1P–9P, 1S–9S | Characters (萬), circles (筒), bamboo (索) |
| 0M, 0P, 0S | Red fives, one per suit |
| Ew, Sw, Ww, Nw | East, south, west, north |
| Wt, Ht, Ct | White, green, red dragon |

Terminal input ignores tile-code case and also accepts the assignment's M1/S1/T1, WE/WS/WW/WN and C1/C2/C3 codes. Type the exact action shown for a special move, for example `立直 2S`. In the grid, `[]` is a concealed tile, `[+]` is a separate opponent draw, and `*` marks a riichi discard. Called discards move from their river to the caller's melds. Their history still counts for furiten. The GUI rotates riichi discards and shows dora **indicators** in the centre. Your newly drawn tile sits apart on the right.

## Rules used here

- The live wall starts at 70 tiles after dealing and the dead wall holds 14. Chi is available only on the preceding player's discard. Pon and open kan take priority over chi. A winning claim takes priority over all three. Multiple ron claims use head-bump (nearest winner in turn order).
- The game supports riichi, temporary and permanent furiten, closed/open/added kan, replacement draws, robbing an added kan, dora, ura-dora, red fives, open tanyao, and the discard restrictions immediately after calling. A complete hand needs a yaku to win. Wait hints describe the hand before the current draw, or after a discard.
- The scoring library supplies yaku names, han, fu and payments. The engine settles payments, riichi sticks, 300 points per repeat, and the 3,000-point exhaustive-draw exchange. The dealer repeats after a win or a tenpai draw. The match ends after East 4 passes the dealer or a score falls below zero. Unclaimed sticks go to the leader at match end, breaking ties by initial seat order.
- Classroom simplifications: the game omits abortive draws, nagashi mangan, liability payments, and kan declarations after riichi. Only added kan can be robbed. A fourth kan can be played and further kans are disabled.

## How the code fits together

Start with `v1_terminal.py` and follow `play()` in `terminal.py`. A hand moves through four phases: draw, discard, claim, and over. The GUI advances those same phases with Tk timers so you can see each bot's draw and discard.

| File | Purpose |
| --- | --- |
| `game.py` | Player state, wall, legal actions, claim priority, scoring, match progression |
| `tiles.py` | Tile IDs, display codes, input aliases, shanten and waits |
| `bots.py` and `strategy.json` | P2 ranks shapes using editable lookup weights. P3 also checks opponents' discards, prioritizing safety against riichi. P4 minimizes shanten and breaks ties using shape value. The lookup weights are a heuristic, not a solved best-move database. |
| `terminal.py` | Both terminal layouts and their shared input loop |
| `v3_gui.py` | Tkinter board, actions, event log and clickable hand |
| `assets/` | 37 individually named faces cropped from your tile sheet, a matching tile back, and a small atlas for rotated table tiles |

### Follow the first turn in Python

Open a Python prompt in the folder containing `game.py` and try this example. It follows the same path as a real P1 discard. You can change the seed and run it again.

```python
from game import Game
from tiles import code

game = Game("lesson")
you = game.players[0]                  # P1 is seat 0 in the code.
print(game.phase, len(you.hand))       # draw 13

game.draw()
print(game.phase, len(you.hand))       # discard 14
print("You drew", code(game.drawn))

for action in game.moves():
    if action.kind == "打" and action.tiles[0] == game.drawn:
        game.act(action)               # Discard the tile we just drew.
        break

print(game.phase, len(you.hand))       # claim 13
print("Latest discard", code(game.last))
game.resolve()                        # Give the three bots a chance to claim it.
print("Next phase", game.phase, "Current player", game.turn + 1)
```

`you` refers to the same `Player` object stored in `game.players[0]`. That is why `len(you.hand)` changes when you call a method on `game`. After `resolve()`, an unclaimed discard leads to the next player's draw. A successful pon gives the caller a discard immediately. The phase tells the interface what to do next.

### How the program remembers a tile

There are 34 tile faces and four physical copies of each. The code assigns each physical tile an integer from 0 to 135. For example, IDs 16, 17, 18 and 19 are the four copies of 五萬. Try these expressions in the same Python prompt:

```python
from tiles import code, counts

print(code(16), code(17))        # 0M 5M (red five, ordinary five)
print(16 // 4, 17 // 4)         # 4 4 (the same face index)
print(counts([16, 17])[4])       # 2 copies of that face
```

`//` means integer division. The engine uses the face index to find matching tiles for a pon and the physical ID to remember whether you used your red five. The terminal prints `code(17)` as `5M`. The GUI can use that same code to look up the tile image or use `tile_name(17)` to write 五萬 on a button.

### Follow a 碰五萬 from the button to the table

Suppose P4 discards tile 17 and P1 holds tiles 18 and 19. All three are ordinary five-man tiles.

1. **Record the discard.** `Game.act()` removes 17 from P4's hand, adds it to P4's river, sets `game.last` to 17 and switches to the claim phase. P4 also keeps the face index in `discards`, a history used for furiten.
2. **Build the choice.** `Game.choices(0)` finds the two matching tiles in P1's hand and offers `Action("碰", (18, 19))`. An `Action` stores a move and the exact tiles it uses. The discarded tile is already available as `game.last`.
3. **Label the button.** `Table.refresh()` passes the action and tile 17 to `action_name()`, which returns **碰五萬**. Clicking it calls `Table.submit()`, which passes the selected action to `Game.resolve()`. If you prefer the terminal, `select()` returns the same action when you enter its menu number.
4. **Apply the winning claim.** `resolve()` checks all three opponents' responses. If P1's pon takes priority, it removes the visible discard from P4's river and removes 18 and 19 from P1's concealed hand. It stores all three IDs together in a `Meld` in P1's `melds` list. P1 becomes the current player and must discard.
5. **Show the result.** The terminal's `grid()` reads that meld and prints `[5M 5M 5M]`. The GUI's `paint()` calls `meld_row()` to draw the three tile images in P1's bottom-right corner. Both displays read the same list, so the rule for forming a pon lives in one place.

### How each bot picks a discard

Start in `Game.bot_move()`. The bot takes a win or kan if offered, then considers riichi discards if available. For an ordinary discard, it passes the legal candidates to `choose_discard()` in `bots.py`. The last line, `min(legal, key=rank)`, means “try the ranking function on each legal tile and return the tile with the lowest rank.”

| Bot | What its rank measures |
| --- | --- |
| P2 | How useful the tile is to keep. A pair and nearby suited tiles increase its value, so an isolated tile often gets discarded first. The numbers come from `strategy.json`. |
| P3 | How many opponents have already discarded that face. If anyone has declared riichi, it considers those opponents first. Its rank starts with the negative of the count, so a tile discarded by more of those opponents ranks lower. Shape value breaks ties. |
| P4 | How far the hand would be from ready after each possible discard. It temporarily subtracts one copy from the face counts, asks `distance()` for the shanten number, and prefers the lowest result. Shape value breaks ties here too. |

**Shanten** measures progress toward a complete hand. A value of 0 means the hand is ready (tenpai), and −1 means the shape is complete. In `tiles.py`, `waits()` tries adding one possible face at a time to a ready hand and lists the faces that complete it. In `game.py`, `value()` also checks scoring conditions such as yaku. This explains how the interface can show a wait even when a particular discard cannot legally win.

### Where to look when changing the project

- **Move something in the terminal grid.** Open `grid()` in `terminal.py`. Its board is a list of 37 rows, each containing 83 characters. `put(y, x, label)` writes text into a row. The first coordinate counts rows down the screen.
- **Move something in the GUI.** Open `Table.paint()` for the board and `Table.meld_row()` for the corner tiles. Tk's canvas takes pixel coordinates in the order `(x, y)`. To change wording such as 碰五萬, edit `tile_name()` or `action_name()`.
- **Change a rule or investigate a score.** In `game.py`, `moves()` lists the current player's options and `choices(seat)` lists another player's responses. For a win, `value()` asks the library for yaku, han, fu and payment amounts. `win()` transfers the points and awards any riichi sticks. `exhaust()` handles an empty wall, and `advance_hand()` starts the next hand when the match continues.

