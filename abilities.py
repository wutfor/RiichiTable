"""角色模式。所有換牌都在未摸出的牌之間進行。"""
import random
from game import Game
from tiles import counts, distance, waits
from mahjong.meld import Meld

SAKI, HISA, YUKI, KOROMO = range(4)
NAMES = ["宮永咲", "竹井久", "片岡優希", "天江衣"]
SKILLS = ["嶺上開花", "地獄單騎", "東場快攻", "海底撈月"]


def improving(hand, pool):
    """只測試牌山裡還有的牌種，每種測試一次。"""
    shape = counts(hand)
    before = distance(tuple(shape))
    useful = set()
    for face in {t // 4 for t in pool}:
        shape[face] += 1
        if distance(tuple(shape)) < before:
            useful.add(face)
        shape[face] -= 1
    return useful


class CharacterGame(Game):
    def __init__(self, seed, hero, moon=None):
        super().__init__(seed)
        self.luck = random.Random("角色" + self.seed)
        others = [i for i in range(4) if i != hero]
        self.luck.shuffle(others)
        self.roles = [hero] + others
        self.full = self.luck.random() < 0.35 if moon is None else moon
        self.moon_seat = self.roles.index(KOROMO)

    def start_hand(self):
        super().start_hand()
        self.spirit = 0
        self.reserved = None
        self.moon_attempted = False
        self.events = []

    def chance(self, pool, faces, multiplier):
        # 將抽中目標牌的整體機率乘上倍率，再從選中的那一組等機率抽牌。
        hits = [t for t in pool if t // 4 in faces]
        if not hits or len(hits) == len(pool):
            return pool[-1]
        probability = min(1, multiplier * len(hits) / len(pool))
        if self.luck.random() < probability:
            return self.luck.choice(hits)
        return self.luck.choice([t for t in pool if t // 4 not in faces])

    def rinshan_tile(self, player):
        index = self.kan_count - 1
        pool = self.dead[index:4] + self.wall
        shape = counts(player.hand)
        targets = {face for face, n in enumerate(shape) if n == 3}
        targets.update(m.tiles[0] // 4 for m in player.melds if m.type == Meld.PON)
        chain = [t for t in pool if t // 4 in targets]
        wins = waits(player.hand, player.melds)
        winning = [t for t in pool if t // 4 in wins]
        if chain and self.kan_count < 4 and len(self.wall) > 1:
            chosen = self.luck.choice(chain)
            self.events.append("宮永咲 · 連槓機會")
        elif winning:
            chosen = self.luck.choice(winning)
            self.events.append("宮永咲 · 嶺上開花")
        else:
            return
        source = self.wall if chosen in self.wall else self.dead
        pos = source.index(chosen)
        source[pos], self.dead[index] = self.dead[index], chosen

    def reserve_last(self):
        # 先確認照目前順序，最後一摸會輪到衣。吃碰或槓仍可能改變順序。
        n = len(self.wall)
        if self.reserved not in self.wall:
            self.reserved = None
        if (n + self.turn - 1) % 4 != self.moon_seat:
            self.reserved = None
            return
        if self.spirit < 6:
            return
        p = self.players[self.moon_seat]
        ready = waits(p.hand, p.melds)
        if self.reserved is not None and self.reserved // 4 in ready:
            return
        self.reserved = None
        hits = [t for t in self.wall if t // 4 in ready]
        if hits and not self.moon_attempted:
            self.moon_attempted = True
            if self.luck.random() < (0.95 if self.full else 0.60):
                self.reserved = self.luck.choice(hits)

    def draw(self, replacement=False):
        if not self.wall:
            return super().draw(replacement)
        p = self.players[self.turn]
        role = self.roles[self.turn]
        if replacement:
            self.reserved = None
            if role == SAKI:
                self.rinshan_tile(p)
            return super().draw(True)

        self.reserve_last()
        pool = [t for t in self.wall if t != self.reserved]
        if not pool:
            chosen = self.reserved
            self.events.append("天江衣 · 海底撈月")
        else:
            chosen = pool[-1]
            shanten = distance(tuple(counts(p.hand)))
            if role == YUKI or (self.full and len(self.wall) <= 35 and
                                role != KOROMO and shanten == 1):
                factor = 2 if role == YUKI else 1
                if self.full and shanten == 1 and len(self.wall) <= 35:
                    factor *= 0.75
                useful = improving(p.hand, pool)
                chosen = self.chance(pool, useful, factor)
                if role == YUKI and chosen // 4 in useful:
                    self.events.append("片岡優希 · 東場進牌")
            elif role == HISA and shanten == 0:
                ready = waits(p.hand, p.melds)
                left = sum(t // 4 in ready for t in pool)
                if len(ready) == 1 or left == 1:
                    chosen = self.chance(pool, ready, 8 if left == 1 else 5)
                    if chosen // 4 in ready:
                        self.events.append("竹井久 · 地獄單騎")
        index = self.wall.index(chosen)
        self.wall[index], self.wall[-1] = self.wall[-1], chosen
        if role == KOROMO:
            self.spirit = min(6, self.spirit + 1)
        super().draw()

    def bot_claim(self, seat, choices):
        if self.roles[seat] == SAKI:
            for action in choices:
                if action.kind in ("榮和", "明槓"):
                    return action
        return super().bot_claim(seat, choices)

    def bot_move(self, actions):
        if self.roles[self.turn] == HISA:
            p = self.players[self.turn]
            for action in actions:
                if action.kind == "自摸":
                    return action
            for action in actions:
                if action.kind not in ("立直", "打"):
                    continue
                hand = p.hand.copy()
                hand.remove(action.tiles[0])
                ready = waits(hand, p.melds)
                if len(ready) == 1:
                    return next((a for a in actions if a.kind == "立直" and
                                 a.tiles == action.tiles), action)
        return super().bot_move(actions)
