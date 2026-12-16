import re
import sys
import tkinter as tk
from tkinter import ttk
from mahjong.hand_calculating.yaku_config import YakuConfig
from abilities import CharacterGame, NAMES, SKILLS
from tiles import code
from v3_gui import Table, ASSETS, FONT, INK, PAPER, PURPLE, MUTED, label, tile_name

DESCRIPTIONS = [
    "槓後優先摸入下一張可槓牌。無法連槓時，尋找能自摸的嶺上牌。",
    "只聽一種牌時，自摸機率提高至五倍。牌山只剩一張和牌時提高至八倍。",
    "東場摸到有效牌的機率提高至兩倍。趁著氣勢，搶先聽牌！",
    "累積六次摸牌後，嘗試留下海底牌。滿月時，對手後半局更難聽牌。",
]

# 與計分套件的役種鍵名對照，保留寶牌張數。
YAKU = dict(zip(
    """tsumo riichi open_riichi ippatsu chankan rinshan haitei houtei daburu_riichi
    daburu_open_riichi nagashi_mangan renhou pinfu tanyao iipeiko haku hatsu chun
    east south west north yakuhai_place yakuhai_round sanshoku ittsu chantai honroto
    toitoi sanankou sankantsu sanshoku_douko chiitoitsu shosangen honitsu junchan
    ryanpeiko chinitsu kokushi chuuren_poutou suuankou daisangen shosuushi ryuisou
    suukantsu tsuisou chinroto daisharin daichisei daisuushi daburu_kokushi
    suuankou_tanki daburu_chuuren_poutou tenhou chiihou renhou_yakuman sashikomi
    paarenchan dora aka_dora""".split(),
    """門前清自摸和 立直 開立直 一發 搶槓 嶺上開花 海底撈月 河底撈魚 雙立直
    雙開立直 流局滿貫 人和 平和 斷么九 一盃口 白板 發財 紅中 東風 南風 西風 北風
    自風牌 場風牌 三色同順 一氣通貫 混全帶么九 混老頭 對對和 三暗刻 三槓子 三色同刻
    七對子 小三元 混一色 純全帶么九 二盃口 清一色 國士無雙 九蓮寶燈 四暗刻 大三元
    小四喜 綠一色 四槓子 字一色 清老頭 大車輪 大七星 大四喜 國士無雙十三面 四暗刻單騎
    純正九蓮寶燈 天和 地和 人和 放銃 八連莊 寶牌 赤寶牌""".split()
))
translations = {str(y).rstrip(" 0123456789"): YAKU[k] for k, y in vars(YakuConfig()).items() if k in YAKU}
tile_names = {code(i): tile_name(i) for i in range(136)}


def chinese(text):
    for name in sorted(translations, key=len, reverse=True):
        text = text.replace(name, translations[name])
    return re.sub(r"(?<![A-Za-z0-9])([0-9][MPS]|[ESWN]w|[WHC]t)(?![A-Za-z0-9])",
                  lambda m: tile_names[m.group()], text)


class Match(CharacterGame):
    def end(self):
        super().end()
        self.result = chinese(self.result)
        self.results[-1] = chinese(self.results[-1])

    def hand_hint(self):
        return chinese(super().hand_hint())


class CharacterTable(Table):
    def __init__(self, root, seed, hero, moon, portraits):
        self.hero = hero
        self.moon = moon
        self.icons = [pic.subsample(4) for pic in portraits]
        super().__init__(root, seed)
        root.title("清澄高校麻將社 · 角色對局")
        root.minsize(1000, 750)
        rail = self.history.master
        self.history.config(height=4)
        panel = tk.Frame(rail, bg=PAPER)
        panel.pack(before=rail.winfo_children()[0], fill="x")
        self.moon_label = label(panel, size=11, color=PURPLE, bold=True)
        self.moon_label.pack(anchor="w", pady=(4, 8))
        self.seats = []
        for seat in range(4):
            row = tk.Frame(panel, bg=PAPER)
            row.pack(fill="x", pady=3)
            icon = label(row)
            icon.pack(side="left")
            name = label(row, size=10, justify="left", anchor="w")
            name.pack(side="left", padx=6)
            self.seats.append((icon, name))
        ttk.Separator(panel).pack(fill="x", pady=8)
        self.update_roles()

    def begin(self, seed):
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = None
        self.game = Match(seed, self.hero, self.moon)
        self.history.delete(0, "end")
        self.reach = False
        self.seed_text.config(text=f"種子碼  {self.game.seed}")
        self.refresh()

    def update_roles(self):
        g = self.game
        phase = "滿月" if g.full else "弦月"
        self.moon_label.config(text=f"{phase}　精神力 {g.spirit}／6")
        for seat, (icon, name) in enumerate(self.seats):
            role = g.roles[seat]
            icon.config(image=self.icons[role])
            name.config(text=f"P{seat+1}  {NAMES[role]}\n{SKILLS[role]}",
                        fg=PURPLE if seat == g.turn else INK)

    def refresh(self):
        if hasattr(self, "seats"):
            self.update_roles()
        for event in self.game.events:
            self.record(event)
        self.game.events.clear()
        super().refresh()
        self.message.config(text=chinese(self.message.cget("text")))

    def record(self, msg):
        super().record(chinese(msg))

    def new_match(self):
        choose(self.root, None, self)


def choose(root, seed=None, previous=None):
    if previous and previous.timer:
        root.after_cancel(previous.timer)
        previous.timer = None
    screen = tk.Frame(root, bg=PAPER)
    screen.place(x=0, y=0, relwidth=1, relheight=1)
    content = tk.Frame(screen, bg=PAPER)
    content.place(relx=0.5, rely=0.5, anchor="center")
    label(content, "清澄高校麻將社　／　角色對局", 23, bold=True).pack()
    label(content, "選擇你的角色，其餘三人將隨機入座。", 12, MUTED).pack(pady=(6, 24))
    cards = tk.Frame(content, bg=PAPER)
    cards.pack()
    portraits = [tk.PhotoImage(file=ASSETS / f"avatar{i}.png") for i in range(4)]
    moon = tk.StringVar(value="隨機月相")
    seed_text = tk.StringVar(value=seed or "")

    def start(hero):
        selected = {"隨機月相": None, "滿月": True, "弦月": False}[moon.get()]
        for child in root.winfo_children():
            child.destroy()
        CharacterTable(root, seed_text.get().strip() or None, hero, selected, portraits)

    for i, pic in enumerate(portraits):  # i automatically adds one
        card = tk.Frame(cards, bg=PAPER, highlightbackground="#d6cedf", highlightthickness=1,
                        padx=13, pady=14)
        card.pack(side="left", padx=7)
        label(card, image=pic).pack()
        label(card, NAMES[i], 16, bold=True).pack(pady=(10, 2))
        label(card, SKILLS[i], 12, PURPLE, True).pack()
        label(card, DESCRIPTIONS[i], 10, MUTED, wraplength=169, height=5, justify="left").pack()
        tk.Button(card, text="選擇出戰", bg=PURPLE, fg=PAPER, relief="flat", cursor="hand2",
                  font=(FONT, 11, "bold"), command=lambda i=i: start(i)).pack(fill="x", ipady=5)
    settings = tk.Frame(content, bg=PAPER)
    settings.pack(pady=22)
    label(settings, "月相").pack(side="left")
    ttk.Combobox(settings, textvariable=moon, values=("隨機月相", "滿月", "弦月"),
                 state="readonly", width=11).pack(side="left", padx=(6, 20))
    label(settings, "種子碼（留白隨機）").pack(side="left")
    ttk.Entry(settings, textvariable=seed_text, width=18).pack(side="left", padx=6)
    if previous:
        def resume():
            screen.destroy()
            previous.refresh()
        ttk.Button(settings, text="返回牌局", command=resume).pack(side="left", padx=12)


if __name__ == "__main__":
    window = tk.Tk()
    window.title("清澄高校麻將社 · 選擇角色")
    window.geometry("1120x770")
    window.minsize(1000, 750)
    choose(window, sys.argv[1] if len(sys.argv) > 1 else None)
    window.mainloop()
