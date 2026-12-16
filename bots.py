"""Three small discard policies. Each sees its own tiles and the public table."""
import json
from pathlib import Path
from tiles import RED, counts, distance

with Path(__file__).with_name("strategy.json").open(encoding="utf-8") as file:
    WEIGHTS = json.load(file)


def keep_value(tile, shape, seat_wind):
    face = tile // 4
    if face >= 27:
        value = WEIGHTS["isolated_honor"]
    elif face % 9 in (0, 8):
        value = WEIGHTS["isolated_terminal"]
    else:
        value = WEIGHTS["isolated_middle"]
    if face < 27:
        for step in (-2, -1, 1, 2):
            other = face + step
            if other // 9 == face // 9 and shape[other]:
                value += WEIGHTS["neighbor" if abs(step) == 1 else "gap"]
    if shape[face] >= 2:
        value += WEIGHTS["pair"]
        if face >= 31 or face in (27, seat_wind):
            value += WEIGHTS["value_honor_pair"]
    if shape[face] >= 3:
        value += WEIGHTS["triplet"]
    if tile in RED:
        value += WEIGHTS["red_bonus"]
    return value


def choose_discard(game, seat, legal):
    shape = counts(game.players[seat].hand)
    opponents = [p for i, p in enumerate(game.players) if i != seat]
    threats = [p for p in opponents if p.riichi] or opponents

    def rank(tile):
        face = tile // 4
        keep = keep_value(tile, shape, 27 + (seat - game.dealer) % 4)
        if seat == 2:
            # A tile already discarded by a riichi opponent is safe against them.
            safe = sum(face in p.discards for p in threats)
            return (-safe, keep)
        if seat == 3:
            after = shape.copy()
            after[face] -= 1
            return (distance(tuple(after)), keep)
        return (keep,)

    return min(legal, key=rank)

