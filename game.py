## The table advances one draw, discard, or claim at a time for all three views.
import random
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules
from mahjong.meld import Meld
from bots import choose_discard
from tiles import FACES, WINDS, code, counts, distance, waits


@dataclass
class Player:
    hand: list = field(default_factory=list)  # Must use this, not list = []
    river: list = field(default_factory=list)
    discards: list = field(default_factory=list)  # Includes tiles taken by a call.
    melds: list = field(default_factory=list)
    riichi: bool = False
    double_riichi: bool = False
    ippatsu: bool = False
    missed: bool = False
    sideways: int = -1


@dataclass(frozen=True)
class Action:
    kind: str
    tiles: tuple = ()

    def label(self):
        return " ".join([self.kind, *(code(t) for t in self.tiles)])


class Game:
    def __init__(self, seed=None):
        self.seed = str(seed) if seed is not None else str(random.SystemRandom().randrange(10**10))
        self.rng = random.Random(self.seed)
        self.scores = [12000] * 4
        self.dealer = self.honba = self.sticks = 0
        self.finished = False
        self.results = []
        self.start_hand()

    def start_hand(self):
        self.players = [Player() for _ in range(4)]
        deck = list(range(136))
        self.rng.shuffle(deck)
        self.dead = deck[:14]
        self.wall = deck[14:]
        for _ in range(13):
            for p in self.players:
                p.hand.append(self.wall.pop())
        for p in self.players:
            p.hand.sort()
        self.turn = self.dealer
        self.phase = "draw"
        self.drawn = self.last = self.upgrade = None
        self.kan_count = 0
        self.rinshan = self.declaring = False
        self.blocked = set()
        self.result = ""
        self.note = "開局"
        self.before = self.scores.copy()
        self.hand_repeats = False
        self.draw_game = False

    @property
    def title(self):
        return f"東{'一二三四'[self.dealer]}局　{self.honba} 本場"

    @property
    def indicators(self):
        return self.dead[4:6 + 2 * self.kan_count:2]

    def draw(self, replacement=False):
        if not self.wall:
            self.exhaust()
            return
        if replacement:
            self.drawn = self.dead[self.kan_count - 1]
            self.dead[self.kan_count - 1] = self.wall.pop(0)
        else:
            self.drawn = self.wall.pop()
        p = self.players[self.turn]
        p.hand.append(self.drawn)
        p.hand.sort()
        if not p.riichi:
            p.missed = False
        self.rinshan = replacement
        self.blocked.clear()
        self.phase = "discard"
        self.note = f"P{self.turn + 1} {'嶺上' if replacement else ''}摸牌"

    def value(self, seat, tile, tsumo=False):
        p = self.players[seat]
        concealed = p.hand.copy()
        if not tsumo:
            concealed.append(tile)
        if distance(tuple(counts(concealed))) != -1:
            return None
        first_draw = tsumo and not p.discards and not any(other.melds for other in self.players)
        config = HandConfig(is_tsumo=tsumo, is_riichi=p.riichi and not p.double_riichi,
                            is_daburu_riichi=p.double_riichi,
                            is_tenhou=first_draw and seat == self.dealer,
                            is_chiihou=first_draw and seat != self.dealer,
                            is_ippatsu=p.ippatsu, is_rinshan=tsumo and self.rinshan,
                            is_chankan=self.upgrade is not None and not tsumo,
                            is_haitei=tsumo and not self.wall and not self.rinshan,
                            is_houtei=not tsumo and not self.wall and not self.rinshan,
                            player_wind=27 + (seat - self.dealer) % 4, round_wind=27,
                            options=OptionalRules(has_open_tanyao=True, has_aka_dora=True))
        indicators = self.indicators
        if p.riichi:
            indicators += self.dead[5:7 + 2 * self.kan_count:2]
        all_tiles = concealed + [t for group in p.melds for t in group.tiles]
        return HandCalculator().estimate_hand_value(all_tiles, tile, p.melds, indicators, config)

    def moves(self):
        p = self.players[self.turn]
        result = []
        if self.drawn is not None:
            value = self.value(self.turn, self.drawn, True)
            if value and not value.error:
                result.append(Action("自摸"))
        legal = [self.drawn] if p.riichi else [t for t in p.hand if t // 4 not in self.blocked]
        can_reach = (not p.riichi and len(self.wall) >= 4 and self.scores[self.turn] >= 1000
                     and all(not group.opened for group in p.melds))
        for tile in legal:
            result.append(Action("打", (tile,)))
            if can_reach:
                after = p.hand.copy()
                after.remove(tile)
                if waits(after, p.melds):
                    result.append(Action("立直", (tile,)))
        if self.drawn is not None and self.wall and self.kan_count < 4 and not p.riichi:
            for face, number in enumerate(counts(p.hand)):
                if number == 4:
                    result.append(Action("暗槓", tuple(t for t in p.hand if t // 4 == face)))
            for group in p.melds:
                if group.type == Meld.PON:
                    for tile in p.hand:
                        if tile // 4 == group.tiles[0] // 4:
                            result.append(Action("加槓", (tile,)))
        return result

    def act(self, action):
        p = self.players[self.turn]
        t = action.tiles[0] if action.tiles else self.drawn
        if action.kind == "自摸":
            self.win(self.turn, t, True)
        elif action.kind == "加槓":
            self.upgrade = t
            self.last = t
            self.phase = "claim"
        elif action.kind == "暗槓":
            for tile in action.tiles:
                p.hand.remove(tile)
            p.melds.append(Meld(Meld.KAN, action.tiles, opened=False))
            self.finish_kan()
        else:
            p.ippatsu = False
            self.declaring = action.kind == "立直"
            if self.declaring:
                p.sideways = len(p.discards)
            p.hand.remove(t)
            p.river.append((t, len(p.discards)))
            p.discards.append(t // 4)
            self.drawn = None
            self.last = t
            self.phase = "claim"
            self.note = f"P{self.turn + 1} {'宣告立直，' if self.declaring else ''}打出 {code(t)}"

    def choices(self, seat):
        p = self.players[seat]
        face = self.last // 4
        result = []
        waiting = waits(p.hand, p.melds)
        if face in waiting and not p.missed and not set(waiting).intersection(p.discards):
            value = self.value(seat, self.last)
            if value and not value.error:
                result.append(Action("榮和"))
        if self.upgrade is not None or p.riichi or not self.wall:
            return result
        matches = [t for t in p.hand if t // 4 == face]
        if len(matches) == 3 and self.kan_count < 4:
            result.append(Action("明槓", tuple(matches)))
        for pair in combinations(matches, 2):
            result.append(Action("碰", pair))
        if seat == (self.turn + 1) % 4 and face < 27:
            for a, b in combinations(p.hand, 2):
                seq = sorted([a // 4, b // 4, face])
                if seq[0] // 9 == seq[2] // 9 and seq == list(range(seq[0], seq[0] + 3)):
                    result.append(Action("吃", (a, b)))
        unique = {}
        for action in result:
            if action.kind in ("吃", "碰"):
                banned = self.forbidden(action)
                if not any(t not in action.tiles and t // 4 not in banned for t in p.hand):
                    continue
            unique.setdefault(action.label(), action)
        return list(unique.values())

    def forbidden(self, action):
        face = self.last // 4
        banned = {face}
        if action.kind == "吃":
            a, b = sorted(t // 4 for t in action.tiles)
            for other in (a - 1, b + 1):
                if b == a + 1 and other // 9 == face // 9:
                    banned.add(other)
        return banned

    def finish_kan(self):
        self.kan_count += 1
        for p in self.players:
            p.ippatsu = False
        self.upgrade = None
        self.draw(True)

    def resolve(self, human=None):
        """Collect responses first. Nearest ron wins, then pon/kan, then chi."""
        offers = []
        priority = {"榮和": 3, "碰": 2, "明槓": 2, "吃": 1}
        for offset in (1, 2, 3):
            seat = (self.turn + offset) % 4
            choices = self.choices(seat)
            choice = human if seat == 0 else self.bot_claim(seat, choices)
            if any(a.kind == "榮和" for a in choices) and (not choice or choice.kind != "榮和"):
                self.players[seat].missed = True
            if choice:
                offers.append((priority[choice.kind], -offset, seat, choice))
        best = max(offers) if offers else None
        if best and best[3].kind == "榮和":
            self.win(best[2], self.last, False)
            return
        p = self.players[self.turn]
        if self.upgrade is not None:
            group = next(g for g in p.melds if g.type == Meld.PON and g.tiles[0] // 4 == self.last // 4)
            p.hand.remove(self.last)
            p.melds[p.melds.index(group)] = Meld(Meld.SHOUMINKAN, list(group.tiles) + [self.last],
                                                called_tile=group.called_tile, from_who=group.from_who)
            self.finish_kan()
            return
        if self.declaring:
            p.riichi = p.ippatsu = True
            p.double_riichi = len(p.discards) == 1 and not any(other.melds for other in self.players)
            self.scores[self.turn] -= 1000
            self.sticks += 1
            self.declaring = False
        if not best:
            self.turn = (self.turn + 1) % 4
            self.phase = "draw"
            return
        _, _, seat, action = best
        p.river.pop()
        caller = self.players[seat]
        for t in action.tiles:
            caller.hand.remove(t)
        kind = {"明槓": Meld.KAN, "碰": Meld.PON, "吃": Meld.CHI}[action.kind]
        caller.melds.append(Meld(kind, sorted((*action.tiles, self.last)), called_tile=self.last,
                                 who=seat, from_who=self.turn))
        for person in self.players:
            person.ippatsu = False
        self.turn = seat
        self.drawn = None
        self.rinshan = False
        self.blocked = self.forbidden(action)
        self.phase = "discard"
        self.note = f"P{seat + 1} {action.kind} {code(self.last)}"
        if kind == Meld.KAN:
            self.finish_kan()

    def bot_claim(self, seat, choices):
        p = self.players[seat]
        for a in choices:
            if a.kind == "榮和":
                return a
            # Keep closed hands unless the call secures or builds on a value triplet.
            values = {27, 27 + (seat - self.dealer) % 4, 31, 32, 33}
            if a.kind in ("碰", "明槓") and self.last // 4 in values:
                return a
            if any(g.opened and g.tiles[0] // 4 in values and g.type != Meld.CHI for g in p.melds):
                after = [t for t in p.hand if t not in a.tiles]
                if distance(tuple(counts(after))) < distance(tuple(counts(p.hand))):
                    return a
        return None

    def bot_move(self, actions):
        for kind in ("自摸", "暗槓", "加槓"):
            for a in actions:
                if a.kind == kind:
                    return a
        choices = [a for a in actions if a.kind == "立直"] or [a for a in actions if a.kind == "打"]
        tile = choose_discard(self, self.turn, [a.tiles[0] for a in choices])
        return next(a for a in choices if a.tiles[0] == tile)

    def win(self, seat, tile, tsumo):
        value = self.value(seat, tile, tsumo)
        for i in range(4):
            if i == seat or (not tsumo and i != self.turn):
                continue
            main = i == self.dealer or not tsumo
            pay = value.cost["main" if main else "additional"] + self.honba * (100 if tsumo else 300)
            self.scores[i] -= pay
            self.scores[seat] += pay
        self.scores[seat] += self.sticks * 1000
        self.sticks = 0
        names = "、".join(str(y) for y in value.yaku)
        self.result = (f"P{seat + 1} {'自摸' if tsumo else '榮和'} {code(tile)}　"
                       f"{value.han} 番 {value.fu} 符　{names}")
        self.hand_repeats = seat == self.dealer
        self.end()

    def exhaust(self):
        ready = [i for i, p in enumerate(self.players) if waits(p.hand, p.melds)]
        if 0 < len(ready) < 4:
            for i in range(4):
                self.scores[i] += 3000 // len(ready) if i in ready else -(3000 // (4 - len(ready)))
        self.result = "荒牌流局　聽牌：" + ("、".join(f"P{i + 1}" for i in ready) or "無")
        self.hand_repeats = self.dealer in ready
        self.draw_game = True
        self.end()

    def end(self):
        self.phase = "over"
        self.finished = min(self.scores) < 0 or (self.dealer == 3 and not self.hand_repeats)
        if self.finished and self.sticks:
            leader = self.scores.index(max(self.scores))
            self.scores[leader] += self.sticks * 1000
            self.sticks = 0
        scores = " | ".join(f"P{i + 1} {s} ({s - self.before[i]:+d})" for i, s in enumerate(self.scores))
        self.results.append(f"{self.title}\n{self.result}\n{scores}")

    def save_results(self, path):
        Path(path).write_text(f"種子碼 {self.seed}\n\n" + "\n\n".join(self.results), encoding="utf-8")

    def advance_hand(self):
        if self.finished or self.phase != "over":
            return
        self.honba = self.honba + 1 if self.hand_repeats or self.draw_game else 0
        if not self.hand_repeats:
            self.dealer += 1
        self.start_hand()

    def hand_hint(self):
        p = self.players[0]
        if self.phase == "claim" and self.turn != 0:
            value = self.value(0, self.last)
            if value and value.error == "no_yaku":
                return "無役，無法榮和"
        hand = p.hand.copy()
        if self.turn == 0 and self.phase == "discard" and self.drawn is not None:
            hand.remove(self.drawn)
            value = self.value(0, self.drawn, True)
            if value and value.error == "no_yaku":
                return "無役，無法自摸"
        ready = waits(hand, p.melds)
        if ready:
            furiten = p.missed or bool(set(ready).intersection(p.discards))
            return ("振聽 · " if furiten else "") + "聽 " + " ".join(FACES[f] for f in ready)
        return ""
