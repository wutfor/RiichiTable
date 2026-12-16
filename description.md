# How 清澄高校麻將社 works

When you click a tile, three things happen. The interface identifies the **physical tile** under the pointer. The game engine applies one of the **legal actions** it offered for this turn. The interface reads the updated game and draws the table again. Following those three things through the code explains most of the project.

Use [README.md](README.md) for installation and controls. For a first reading of the source, open [v1_terminal.py](v1_terminal.py), then find `play()` in [terminal.py](terminal.py). Keep [game.py](game.py) open beside it. You can understand a complete turn before reading the drawing code.

| If you want to understand… | Start here |
| --- | --- |
| How the three versions share a game | [Entry points and ownership](#entry-points-and-ownership) |
| Why the five of characters can be 16 or 17 | [Tile identity and hand shape](#tile-identity-and-hand-shape) |
| Where tiles, points and flags live | [Reading a saved moment of play](#reading-a-saved-moment-of-play) |
| Who draws, calls or discards next | [Following one hand](#following-one-hand) |
| Why a choice appears or disappears | [Calls, riichi and furiten](#calls-riichi-and-furiten) |
| How points and dealer changes work | [Scoring and the end of a hand](#scoring-and-the-end-of-a-hand) |
| How the bots choose different tiles | [Three bot strategies](#three-bot-strategies) |
| How the grid, buttons and hovering work | [Terminal interfaces](#terminal-interfaces) and [The graphical interface](#the-graphical-interface) |
| How to follow a turn in a debugger | [Try it in Python or VS Code](#try-it-in-python-or-vs-code) |

## Entry points and ownership

| File | Responsibility |
| --- | --- |
| [v1_terminal.py](v1_terminal.py) and [v2_grid.py](v2_grid.py) | Call `play(classic)` or `play(grid)`. Python can pass a function as an argument. Inside `play`, calling `render(game)` therefore selects the appropriate layout. |
| [terminal.py](terminal.py) | Runs the terminal loop, translates keyboard input into actions, and formats the table. |
| [v3_gui.py](v3_gui.py) | Creates a Tk window, loads images, translates clicks into actions and schedules bot turns. |
| [game.py](game.py) | Owns the match. Deals tiles, generates moves, resolves competing responses, transfers points and records results. |
| [tiles.py](tiles.py) | Converts tile IDs to names and counts, asks for shanten, and finds waiting tiles. |
| [bots.py](bots.py) and [strategy.json](strategy.json) | Rank possible discards using hand shape, public discards and editable weights. |
| [requirements.txt](requirements.txt) | Pins `mahjong==1.4.0`. The project asks this library for shanten and scoring, and uses its `Meld` objects to describe groups. |
| [assets/](assets/) | Individual face PNGs, the tile back and an atlas containing the small faces in four orientations. |

The entry scripts use `if __name__ == "__main__"` so you can import their functions without opening a game. The two terminal versions repeatedly call the engine from a loop. The GUI calls the same engine from mouse events and timers. This is why a scoring change belongs in `game.py` and reaches all three versions.

## Tile identity and hand shape

The game keeps **136 physical IDs**, numbered 0–135. Every four consecutive IDs share a face. Integer division by 4 gives the face index. For example, IDs 16–19 all give index 4, which means 五萬. ID 16 is the red copy. This distinction matters when choosing whether to keep the red tile during a pon.

| Face index | Meaning | Display codes |
| --- | --- | --- |
| 0–8, 9–17, 18–26 | Characters, circles, bamboo | `1M–9M`, `1P–9P`, `1S–9S` |
| 27–30 | East, south, west, north | `Ew Sw Ww Nw` |
| 31–33 | White, green, red dragon | `Wt Ht Ct` |

`FACES` maps a face index to a name. `RED` maps the three special physical IDs to `0M`, `0P` and `0S`. `code(tile)` checks the red mapping first. `parse_code()` handles terminal input, including lowercase text and assignment aliases such as `T1` for `1P` and `C2` for `Ht`. A parsed name still has to match a currently legal action.

`counts(hand)` makes a 34-element list. Each position answers “how many copies of this face do I hold?” This small example is runnable from the project folder.

```python
from tiles import code, counts

hand = [16, 17, 18, 108]                  # Three five-man tiles and east.
print([code(t) for t in hand])             # ['0M', '5M', '5M', 'Ew']
print(counts(hand)[4], counts(hand)[27])   # 3 1
```

**Shanten** measures how far a hand is from ready. Here 0 means tenpai (ready), and −1 means a complete shape. `distance(tuple(shape))` calls the library's shanten calculator. A tuple is an immutable sequence that Python can use as a cache key. `@lru_cache(maxsize=32000)` reuses answers for recently seen shapes. This helps when several identical discards would produce the same face counts.

`waits(hand, melds)` first checks for tenpai. It then tries each of the 34 faces by adding one to its count, testing for −1, and subtracting one before trying the next face. It skips a face when the player already owns all four copies across the hand and melds. The answer describes possible winning **shapes**. It does not count how many winning tiles remain in the wall. Legal ron also depends on yaku and furiten.

## Reading a saved moment of play

`Game` is one match. `Player` is one seat's state during the current hand. `Action` is one possible decision. The latter two are Python dataclasses, so Python supplies their constructors from the named fields. `field(default_factory=list)` gives each player a fresh list. Sharing one list among four players would make a discard appear in everyone's river.

| State | What it means in the source |
| --- | --- |
| `Game.players[0..3]`, `turn`, `dealer` | P1–P4 occupy fixed indices. The turn and dealer fields hold indices. Seat wind rotates relative to the dealer. For example, `(seat - dealer) % 4 == 0` identifies east. |
| `scores`, `honba`, `sticks`, `results` | Persist across hands. Honba counts bonus payments. Each stick represents 1,000 deposited points. Results hold completed-hand summaries. |
| `wall`, `dead`, `kan_count` | Live draws, the 14 reserved tiles, and the number of completed kans this hand. |
| `drawn`, `last`, `upgrade` | Pointers to physical IDs. The drawn tile already belongs to the hand. The last discard is the tile others may claim. A pending added kan sets `upgrade` while opponents can respond. ID 0 is valid, so the code tests `is not None`. |
| `Player.hand`, `melds` | Sorted concealed IDs and declared groups. A meld keeps its type and physical tiles. An open call also records which tile was taken and who discarded it. |
| `river`, `discards`, `sideways` | The river holds visible `(physical_id, discard_number)` pairs. History holds every discarded **face index**, including called tiles. The serial number lets the view mark the riichi discard after earlier tiles have been removed. |
| `riichi`, `double_riichi`, `ippatsu`, `missed` | Per-player flags for a committed declaration, first-turn declaration, one-shot eligibility, and a passed ron opportunity. |
| `blocked`, `declaring`, `rinshan` | Turn-related state for forbidden immediate discards, a declaration awaiting responses, and a replacement draw after a kan. |
| `note`, `result`, `before`, `finished` | Latest event text, current hand outcome, scores at the beginning of the hand, and match completion. `before` is a copy so later transfers do not erase the starting amounts. |

`Action("打", (17,))` means discard physical tile 17. The comma makes `(17,)` a one-element tuple. `Action("自摸")` can omit tiles because `drawn` already identifies the winner's draw. Actions are frozen dataclasses. The interfaces choose from the actions the engine generated. Methods such as `act()` expect that contract when they remove tiles from a hand.

## Following one hand

`Game.__init__()` converts the seed to text and creates a dedicated `random.Random` generator. A blank launch normally generates a seed and displays it. The match starts at 12,000 points per seat with P1 as dealer. `start_hand()` creates four fresh players, shuffles all 136 IDs and reserves the first 14 for the dead wall. It deals one tile to each seat for 13 passes. That leaves **70 live tiles** before the dealer's first draw. Each new hand uses the same generator as it continues through its sequence.

| Phase | Engine call | What changes |
| --- | --- | --- |
| `draw` | `draw()` | Take a tile from the live wall, append it to the current hand, sort and set `drawn`. An empty live wall leads to `exhaust()`. |
| `discard` | `moves()`, then `act(action)` | Generate legal options, then apply the selected one. A discard removes its physical ID from the hand, adds it to the river and history, clears `drawn` and opens a claim window. |
| `claim` | `choices(seat)`, then `resolve(human)` | Check opponents' responses together. A pass by everyone advances the turn with `(turn + 1) % 4`. A winning claim, ordinary call or kan follows its own path. |
| `over` | `end()`, later `advance_hand()` | Store the outcome. If the match continues, apply dealer and honba changes, then deal the next hand. |

**A pon from beginning to end.** Suppose P4 discards ID 17 and P1 holds IDs 18 and 19. `choices(0)` finds two matching faces and offers `Action("碰", (18, 19))`. The GUI button or terminal menu returns that action. If nobody wins the discard, `resolve()` pops 17 from P4's river, removes 18 and 19 from P1's hand and builds one pon with all three IDs. P4's discard history still contains face index 4. P1 now has the turn, `drawn` is empty, and the phase is already `discard`. P1 discards immediately after calling.

This example also explains an important display detail. `own_hand()` and the GUI copy the concealed hand before separating the drawn tile for display. Removing it directly from `Player.hand` during a redraw would lose a real tile.

## Calls, riichi and furiten

**Finding groups.** `choices()` collects matching IDs for pon and open kan. For chi it examines pairs from the next player's hand using `combinations(hand, 2)`. With the discard included, the sorted indices must be consecutive and belong to the same suit. The suit test prevents a sequence from wrapping from 9M to 1P. `setdefault(action.label(), action)` keeps one choice for interchangeable copies and preserves choices involving different red-five usage.

**Immediate discard restrictions.** `forbidden()` blocks discarding the called face straight back. For a chi using two consecutive tiles, it also blocks the other same-suit endpoint that could complete that sequence. For example, after calling 3M using 4M and 5M, the caller cannot immediately discard 3M or 6M. A call is offered only if a permitted discard would remain.

**Priority.** `resolve()` assigns ron priority 3, pon/open kan priority 2, and chi priority 1. It stores `(priority, -offset, seat, action)` for each offer and takes the maximum. For equal priority, the smaller turn distance wins because −1 is larger than −2. This implements the project's single-winner head-bump rule.

**Three forms of kan.** A closed kan takes all four tiles from the concealed hand. An open kan combines three concealed tiles with a discard. An added kan upgrades an existing pon with the fourth tile. The upgrade first opens a ron window for robbing the kan. If it survives, the existing pon is replaced. `finish_kan()` increments the kan count, clears everyone's ippatsu eligibility and calls `draw(True)`. That draw takes the next reserved replacement tile and fills its old slot from the live wall, keeping the dead wall at 14.

**Indicators.** The four replacement slots start at dead-wall index 0. `indicators` selects indices 4, 6, 8, 10 and 12 as kans reveal additional indicators. The alternating slots 5, 7, 9, 11 and 13 supply hidden indicators when scoring a riichi win. Thus one completed kan gives two visible indicators. These are the indicator tiles supplied to the scoring library.

**Riichi is decided in two steps.** `moves()` checks for a closed hand, at least 1,000 points, at least four live tiles and a discard that leaves a wait. It tests each possible discard on a copy. `act()` marks the selected declaration tile. Only after it survives ron does `resolve()` deduct 1,000, add a stick, and set the player's riichi flags. First-discard riichi with no melds on the table qualifies for double riichi here. A call or kan interrupts ippatsu. On later turns a riichi player's only regular discard is the tile just drawn.

**Furiten (振聽).** Suppose your hand waits on 2S and 5S and you previously discarded 2S. The intersection of your waits and discard history is nonempty, so `choices()` withholds ron on **either** wait. A second route is passing an offered ron. This sets `missed`, which clears at your next draw unless you declared riichi. Furiten restricts ron and still permits a qualifying self-draw. `hand_hint()` uses these checks for P1's display and can also report a complete shape with no yaku.

## Scoring and the end of a hand

1. `value()` copies the concealed tiles. For ron it adds the opponent's tile. For tsumo the winning tile is already there. If shanten is not −1, the function returns early.
2. It builds a library `HandConfig` with seat wind, east round wind, win method and applicable bonuses. It accounts for riichi, double riichi, ippatsu, the first uninterrupted draw, replacement draws, robbing an added kan and last-tile conditions. This variant enables open tanyao and red fives.
3. `HandCalculator.estimate_hand_value()` receives the physical tiles, winning tile, melds, indicators and configuration. Its response carries yaku (qualifying patterns), han (scoring units), fu (minipoints) and payment amounts, or an error such as `no_yaku`. `moves()` and `choices()` offer a win only on a successful evaluation.
4. `win()` applies the payments. For ron, the discarder pays the main amount plus 300 per honba. For tsumo each opponent pays their library-calculated share plus 100 per honba. The winner also collects the riichi pot. For example, a 3,900-point ron with one honba and two sticks costs the discarder **4,200** and credits the winner **6,200**. The extra 2,000 was deposited earlier.

On an exhaustive draw, `exhaust()` identifies the tenpai players. If some are ready and some are not, it splits 3,000 points between those groups. With one ready player, that seat gains 3,000 and each other seat loses 1,000. If everyone or nobody is ready, no exchange is needed.

`hand_repeats` records a dealer win or a dealer who was ready at a draw. `advance_hand()` increments honba on a repeat or an exhaustive draw, resets it after a nondealer win, and advances the dealer when the hand does not repeat. `end()` finishes the match if a score is below zero or the fourth dealer passes. At match end, leftover sticks go to the leader, with initial seat order breaking ties. A useful accounting check throughout play is `sum(game.scores) + 1000 * game.sticks == 48000`.

**What is saved.** At each hand end the engine appends the round title, result and score changes to `results`. `save_results(path)` writes the seed and completed results as UTF-8 text. This export contains summaries. Reproducing a particular position also requires the same decisions after the seed. Both interfaces catch file-write errors and report them to the player.

**Rule scope.** This is an East-only classroom implementation. The code omits abortive draws, nagashi mangan, liability payments and kan declarations after riichi. It allows up to four completed kans and handles robbing an added kan. Keep those choices in mind when comparing a hand with another riichi client.

## Three bot strategies

`bot_move()` first looks for tsumo, closed kan and added kan, in that order. It prefers available riichi actions over ordinary discards. It then passes only legal candidate tiles to `choose_discard()`. All three bots use the same legal-move generator as the human.

| Bot | Ranking in `choose_discard()` | Practical effect |
| --- | --- | --- |
| P2, seat 1 | `(keep,)` | Discard the tile with the lowest value to keep. |
| P3, seat 2 | `(-safe, keep)` | Prefer a face discarded by more of the relevant opponents. Count riichi opponents if present, otherwise all opponents. Use shape value to break a tie. |
| P4, seat 3 | `(distance_after_discard, keep)` | Simulate subtracting one copy and prefer the smallest shanten. Break equal-shanten ties using shape value. |

`min(legal, key=rank)` compares the first tuple elements first, then the second if needed. It picks the first candidate on an exact tie. P3's negative sign turns a higher count of opponents who discarded that face into a smaller rank. This is a simple defensive heuristic. Safety against one opponent does not imply safety against the other two.

`keep_value()` starts an isolated honor at 0, a suited terminal at 1 and a suited middle tile at 2. A neighboring face contributes 5 and a face two steps away contributes 3. Pairs add 7, triplets add another 9, a value-honor pair adds 3 and a red five adds 2. For example, with one 4M, one normal 5M and no other nearby tiles, 5M scores **2 + 5 = 7**. An isolated north wind scores 0, so P2 would discard north first. These numbers are read from JSON at import time. Restart the process after editing them.

`bot_claim()` is shared by the bots. It accepts ron and looks for a pon or kan of a dragon, the round wind or the seat wind. Once the bot already has an open value triplet or kan, it can accept another call when its shanten comparison improves. This policy helps explain why a bot may pass a perfectly legal chi.

## Terminal interfaces

`play(render)` prints the table, event note and P1's hand hint, then advances one phase. `select()` turns terminal input into one of the supplied actions. Duplicate printed choices from identical copies collapse to one option. Claims accept a menu number or Enter to pass. Invalid input repeats the prompt. Typing `q` during selection, reaching end-of-input, or pressing Ctrl+C exits through the loop's exception handler.

`classic()` builds one row per player. `summary()` formats round information and points. `river()` marks the declaration discard, `groups()` separates chi/pon from kans, and `own_hand()` prints the drawn tile apart from the sorted hand.

`grid()` builds 37 rows of 83 spaces. `put(y, x, label)` writes characters into a row. `centered()` calculates a starting column from the label length. For discard number 7 (the eighth discard), `divmod(7, 6)` gives row 1, column 1. Each seat maps those coordinates in a different direction so its river faces its owner. ASCII tile codes keep columns predictable in a monospace terminal. The enclosing borders bring the full width to 85 characters.

There are two presentation revisions in use. The packaged grid writes bracketed melds into the four corners, including the row above P3's hand. The grid in the Downloads copy inspected for this guide prints a meld summary below the border. Both read the same `Player.melds` objects.

## The graphical interface

**Window and pictures.** `Table.__init__()` creates the header, canvas, side panel and action buttons. `Pictures` loads the large hand faces and extracts the smaller rotated faces from `table_faces.png`. Dictionaries hold references to the Tk images so they can be reused on every redraw. The assets path is relative to the script, which lets you launch from a different working directory.

**Turn timing.** `begin()` cancels an outstanding timer, creates a game and calls `refresh()`. This method checks the phase, rebuilds the available controls and calls `paint()`. When a bot must act, `later()` uses Tk's `after()` to schedule one callback. The callback performs one game step and refreshes again. While waiting, Tk can process mouse and window events. Human turns wait for input. `new_match()` starts another seeded deal and `next_hand()` advances the current match.

**Drawing the board.** `paint()` uses canvas coordinates measured in pixels, with x increasing rightward and y downward. The table center anchors the rivers and indicator panel. The canvas's resize event requests another paint. The code uses actual concealed hand lengths for opponent backs and separates the extra drawn tile. River rotation and the most recent discard's highlight come from engine state.

**Choosing an action.** `refresh()` puts legal discards into `self.legal` and responses into `self.claims`. `toggle_reach()` switches the selection to riichi-eligible discards. `submit()` sends a turn action to `act()` or a response to `resolve()`, then refreshes the window. In a button callback such as `lambda a=a: self.submit(a, True)`, the default argument captures this particular menu action while the loop is building buttons.

The packaged GUI uses `tile_name()` and `action_name()` to produce labels such as **碰五萬**. Multiple chi options can show the exact two tiles to use. `meld_row()` arranges meld images in the corners, with space between groups and compact side tiles when needed. The Downloads GUI inspected for this guide uses `Action.label()` in buttons and displays melds in its **副露** sidebar. These are display differences in `v3_gui.py`.

**Why hovering works at the bottom edge.** Each clickable tile has two canvas items. The visible face is tagged, for example, `face-17`. A transparent image of the same size sits at the original coordinates with tags `playable` and `tile-17`. Mouse bindings belong to that fixed target. `hover_tile()` moves only the artwork up four pixels and restores it on leave. `click_tile()` reads the target's ID and finds the action for that exact physical tile. A pointer on the bottom pixel remains inside the target while the artwork is raised. That detail prevents the enter/leave loop that previously froze the window.

## Try it in Python or VS Code

Run this example in the project folder, or step through it with a breakpoint inside `Game.act()`. It uses a legal action produced by the engine and works with either interface revision.

```python
from game import Game
from tiles import code

g = Game("lesson")
g.draw()
p = g.players[g.turn]
tile = g.drawn
move = next(a for a in g.moves() if a.kind == "打" and a.tiles == (tile,))
g.act(move)

assert g.phase == "claim"
assert tile not in p.hand
assert p.river[-1][0] == tile
assert p.discards[-1] == tile // 4
print("Discarded", code(tile), "with", len(p.hand), "tiles left")

g.resolve()
print("Next phase", g.phase, "current player", g.turn + 1)
```

For a specific question, use **Go to Symbol** in VS Code (Ctrl+Shift+O within the open file) and step through one decision:

| Question | Breakpoint | Values to watch |
| --- | --- | --- |
| Why can I call this tile? | `Game.choices` | `self.last`, `seat`, `waiting`, then `matches` on the ordinary-call path |
| Why did a different caller win? | `Game.resolve` | `offers`, `priority`, `best` |
| Why did the bot throw this tile? | `rank` inside `choose_discard` | `face`, `keep`, and the tuple returned for that seat |
| Why did my score change? | `Game.win` or `Game.exhaust` | `self.before`, `self.scores`, `self.sticks`, and the individual payment |
| Why did a click discard this particular five? | `Table.click_tile` | The `tile-…` tag and the physical IDs in `self.legal` |
