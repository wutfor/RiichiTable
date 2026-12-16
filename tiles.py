"""Physical tiles are numbered 0..135. Four consecutive IDs share a face."""
from functools import lru_cache
from mahjong.constants import AKA_DORA_LIST
from mahjong.shanten import Shanten

FACES = [f"{n}{s}" for s in "MPS" for n in range(1, 10)]
FACES += ["Ew", "Sw", "Ww", "Nw", "Wt", "Ht", "Ct"]
WINDS = "東南西北"
RED = dict(zip(sorted(AKA_DORA_LIST), ["0M", "0P", "0S"]))
ALL_CODES = FACES + list(RED.values())


def code(tile):
    return RED.get(tile, FACES[tile // 4])


def parse_code(value):
    value = value.strip().upper()
    for name in ALL_CODES:
        if value == name.upper():
            return name
    aliases = {"WE": "Ew", "WS": "Sw", "WN": "Nw", "C1": "Ct",
               "C2": "Ht", "C3": "Wt"}
    if len(value) == 2 and value[0] in "MSPT" and value[1].isdigit():
        return value[1] + value[0].replace("T", "P")
    return aliases.get(value)


def counts(hand):
    result = [0] * 34
    for tile in hand:
        result[tile // 4] += 1
    return result


@lru_cache(maxsize=32000)
def distance(shape):
    # The library infers open groups from the number of concealed tiles.
    return Shanten().calculate_shanten(shape)


def waits(hand, melds):
    shape = counts(hand)
    if distance(tuple(shape)) != 0:
        return []
    owned = counts(hand + [tile for group in melds for tile in group.tiles])
    result = []
    for face in range(34):
        if owned[face] < 4:
            shape[face] += 1
            if distance(tuple(shape)) == -1:
                result.append(face)
            shape[face] -= 1
    return result

