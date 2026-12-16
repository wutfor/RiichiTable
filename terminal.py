"""Shared terminal controls and both table renderers."""
import sys
from game import Game
from tiles import WINDS, code, parse_code
from mahjong.meld import Meld


def faces(tiles):
    return " ".join(code(t) for t in tiles)


def groups(player, kan):
    return " / ".join(faces(g.tiles) for g in player.melds
                      if (g.type in (Meld.KAN, Meld.SHOUMINKAN)) == kan)


def river(player):
    return [code(t) + ("*" if number == player.sideways else "") for t, number in player.river]


def own_hand(game):
    hand = game.players[0].hand.copy()
    drawn = game.drawn if game.turn == 0 and game.phase == "discard" else None
    if drawn is not None:
        hand.remove(drawn)
    return faces(hand) + (f"   +[{code(drawn)}]" if drawn is not None else "")


def summary(game):
    return (f"{game.title}  |  牌山 {len(game.wall)}  |  供託 {game.sticks}  |  "
            f"寶牌指示 {faces(game.indicators)}\n選手點數："
            + " | ".join(f"P{i + 1} {score}" for i, score in enumerate(game.scores)))


def classic(game):
    lines = [summary(game), "選手 | 牌河 | 吃碰區 | 槓區"]
    for i, p in enumerate(game.players):
        mark = " 立直" if p.riichi else ""
        lines.append(f"P{i + 1}{mark} | {' '.join(river(p))} | {groups(p, False)} | {groups(p, True)}")
    lines.append("手牌：" + own_hand(game))
    return "\n".join(lines)


def grid(game):
    # Only ASCII goes into the grid so each cell has a predictable terminal width.
    board = [[" "] * 83 for _ in range(37)]

    def put(y, x, label):
        for offset, letter in enumerate(label):
            if 0 <= y < len(board) and 0 <= x + offset < 83:
                board[y][x + offset] = letter

    def centered(y, label):
        put(y, (83 - len(label)) // 2, label)

    for seat, p in enumerate(game.players):
        draw = seat == game.turn and game.phase == "discard" and game.drawn is not None
        tag = f"P{seat + 1} {'ESWN'[(seat - game.dealer) % 4]} {game.scores[seat]}"
        if p.riichi:
            tag += " R"
        count = len(p.hand) - int(draw)
        if seat == 2:
            centered(0, tag)
            centered(2, ("[+]   " if draw else "") + " ".join(["[]"] * count))
        elif seat in (1, 3):
            x = 79 if seat == 1 else 2
            put(7, 66 if seat == 1 else 1, tag)
            for j in range(count):
                put(10 + j, x, "[]")
            if draw:
                put(24, x - 1, "[+]")
        else:
            centered(33, tag)
            centered(35, own_hand(game))
        for i, name in enumerate(river(p)):
            row, col = divmod(i, 6)
            if seat == 0:
                put(23 + row, 30 + 4 * col, f"{name:<4}")
            elif seat == 2:
                put(12 - row, 50 - 4 * col, f"{name:<4}")
            elif seat == 3:
                put(14 + col, 25 - 4 * row, f"{name:<4}")
            else:
                put(19 - col, 54 + 4 * row, f"{name:<4}")
    centered(16, f"WALL {len(game.wall):02d}")
    centered(18, f"TURN P{game.turn + 1}")
    for seat, p in enumerate(game.players):
        if not p.melds:
            continue
        strip = " ".join(f"[{faces(g.tiles)}]" for g in p.melds)
        if seat == 0:
            put(36, 82 - len(strip), strip)
        elif seat == 2:
            put(1, 1, strip)
        elif seat == 3:
            put(22, 5, strip)
        else:
            # Stay beside the rack; a long strip can pass below the top river.
            x = 78 - len(strip)
            row = 10
            while row < 13 and any(cell != " " for cell in board[row][x:78]):
                row += 1
            put(row, x, strip)
    lines = [summary(game), "+" + "-" * 83 + "+"]
    lines += ["|" + "".join(row) + "|" for row in board]
    lines.append("+" + "-" * 83 + "+")
    return "\n".join(lines)


def select(actions, claim=False):
    # Multiple ordinary copies have the same label. Red fives keep their own label.
    choices = {a.label(): a for a in reversed(actions)}
    items = list(reversed(choices.values()))
    if claim:
        print("  ".join(f"{i + 1}. {a.label()}" for i, a in enumerate(items)))
    else:
        special = [a.label() for a in items if a.kind != "打"]
        if special:
            print("可選：" + " / ".join(special))
    while True:
        word = input("選擇號碼，Enter 跳過 > " if claim else "輸入牌名或上列動作 > ").strip()
        if word.lower() in ("q", "quit"):
            raise EOFError
        if claim and not word:
            return None
        if claim and word.isdecimal() and 1 <= int(word) <= len(items):
            return items[int(word) - 1]
        if word in choices:
            return choices[word]
        parts = word.split()
        if not claim and len(parts) in (1, 2):
            kind = "打" if len(parts) == 1 else parts[0]
            key = f"{kind} {parse_code(parts[-1])}"
            if key in choices:
                return choices[key]
        print("請選擇目前可用的動作。")


def play(render):
    try:
        seed = sys.argv[1] if len(sys.argv) > 1 else input("種子碼（Enter 隨機）> ").strip()
        game = Game(seed or None)
        print(f"種子碼 {game.seed}　｜　輸入 q 離開")
        while True:
            print("\n" + render(game))
            print(game.note, game.hand_hint())
            if game.phase == "over":
                print(game.result)
                print("點數變動", " | ".join(f"P{i + 1} {s - game.before[i]:+d}"
                                          for i, s in enumerate(game.scores)))
                reply = input("Enter 繼續，s 儲存戰績，q 離開 > ").strip().lower()
                if reply == "s":
                    path = input("戰績檔名（Enter 取消）> ").strip()
                    if path:
                        try:
                            game.save_results(path)
                            print("已儲存戰績。")
                        except OSError as error:
                            print("無法儲存：", error)
                if game.finished or reply == "q":
                    break
                game.advance_hand()
            elif game.phase == "draw":
                game.draw()
            elif game.phase == "discard":
                actions = game.moves()
                game.act(select(actions) if game.turn == 0 else game.bot_move(actions))
            else:
                choices = game.choices(0) if game.turn != 0 else []
                game.resolve(select(choices, True) if choices else None)
    except (EOFError, KeyboardInterrupt):
        print("\n已離開牌桌。")

