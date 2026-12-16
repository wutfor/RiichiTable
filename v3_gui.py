from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from game import Game
from tiles import ALL_CODES, WINDS, code

ASSETS = Path(__file__).with_name("assets")
INK = "#252328"
PURPLE = "#7337b7"
PAPER = "#ffffff"
TABLE = "#f1f0f2"
MUTED = "#625d68"
FONT = "Microsoft JhengHei UI"


def tile_name(tile):
    name = code(tile)
    if name[1] in "MPS":
        rank = "赤五" if name[0] == "0" else "一二三四五六七八九"[int(name[0]) - 1]
        return rank + {"M": "萬", "P": "筒", "S": "索"}[name[1]]
    return {"Ew": "東風", "Sw": "南風", "Ww": "西風", "Nw": "北風",
            "Wt": "白板", "Ht": "發財", "Ct": "紅中"}[name]


def action_name(action, tile, detail=False):
    title = action.kind + tile_name(tile)
    if action.kind == "吃" or detail:
        title += "（用" + "、".join(tile_name(t) for t in action.tiles) + "）"
    return title


class Pictures:
    def __init__(self, root):
        self.large = {}
        self.highlight = {}
        self.small = {}
        self.compact = {}
        atlas = tk.PhotoImage(master=root, file=ASSETS / "table_faces.png")
        for i, name in enumerate(ALL_CODES + ["back"]):
            original = tk.PhotoImage(master=root, file=ASSETS / (name + ".png"))
            self.large[name] = original.subsample(2)
            face = self.large[name].copy()
            width, height = face.width(), face.height()
            face.put(PURPLE, to=(0, 0, width, 3))
            face.put(PURPLE, to=(0, height - 3, width, height))
            self.highlight[name] = face
            for seat in range(4):
                w, h = (32, 20) if seat % 2 else (20, 32)
                image = tk.PhotoImage(master=root, width=w, height=h)
                x, y = 32 * i, 32 * seat
                image.tk.call(image, "copy", atlas, "-from", x, y, x + w, y + h)
                self.small[name, seat] = image
                if seat % 2:
                    self.compact[name, seat] = image.subsample(2)
        # Tk picks image items by their rectangle, even when the image is transparent.
        face = self.large["1M"]
        self.hitbox = tk.PhotoImage(master=root, width=face.width(), height=face.height())


def label(parent, text="", size=11, color=INK, bold=False, **extra):
    return tk.Label(parent, text=text, bg=PAPER, fg=color,
                    font=(FONT, size, "bold" if bold else "normal"), **extra)


class Table:
    def __init__(self, root, seed=None):
        self.root = root
        root.title("清澄高校麻將社 · 日式立直麻將")
        root.geometry("1120x770")
        root.minsize(940, 690)
        root.configure(bg=PAPER)
        self.pics = Pictures(root)
        self.timer = None
        self.reach = False
        self.legal = []
        self.claims = []
        head = tk.Frame(root, bg=PAPER, padx=18, pady=9)
        head.pack(fill="x")
        label(head, "清澄高校麻將社", 21, bold=True).pack(side="left")
        label(head, "日式立直麻將", 11, MUTED).pack(side="left", padx=14)
        ttk.Button(head, text="新對局", command=self.new_match).pack(side="right")
        self.seed_text = label(head, size=10, color=MUTED)
        self.seed_text.pack(side="right", padx=12)
        shell = tk.Frame(root, bg=PAPER, padx=14)
        shell.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(shell, bg=TABLE, closeenough=0, highlightthickness=1, highlightbackground=INK)
        self.canvas.pack(side="left", fill="both", expand=True)
        rail = tk.Frame(shell, bg=PAPER, width=204, padx=12)
        rail.pack(side="right", fill="y")
        rail.pack_propagate(False)
        label(rail, "對局紀錄", 16, bold=True).pack(anchor="w", pady=(3, 8))
        self.history = tk.Listbox(rail, height=7, font=(FONT, 10), fg=MUTED, borderwidth=0,
                                  highlightthickness=0, activestyle="none", bg=PAPER)
        self.history.pack(fill="x")
        ttk.Separator(rail).pack(fill="x", pady=14)
        self.info = label(rail, size=11, color=PURPLE, justify="left", wraplength=177)
        self.info.pack(anchor="w")
        self.foot = tk.Frame(root, bg=PAPER, padx=18, pady=9)
        self.foot.pack(fill="x")
        self.message = label(self.foot, size=11, bold=True)
        self.message.pack(side="left")
        self.buttons = tk.Frame(self.foot, bg=PAPER)
        self.buttons.pack(side="right")
        self.canvas.tag_bind("playable", "<Enter>", self.hover_tile)
        self.canvas.tag_bind("playable", "<Leave>", self.hover_tile)
        self.canvas.tag_bind("playable", "<Button-1>", self.click_tile)
        self.canvas.bind("<Configure>", lambda e: self.paint())
        self.begin(seed)

    def begin(self, seed):
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = None
        self.game = Game(seed)
        self.history.delete(0, "end")
        self.reach = False
        self.seed_text.config(text=f"種子碼  {self.game.seed}")
        self.refresh()

    def new_match(self):
        seed = simpledialog.askstring("新對局", "輸入種子碼，或留白隨機發牌", parent=self.root)
        if seed is not None:
            self.begin(seed.strip() or None)

    def later(self, delay, callback):
        def step():
            self.timer = None
            callback()
            self.refresh()
        self.timer = self.root.after(delay, step)

    def record(self, msg):
        self.history.insert("end", msg)
        self.history.see("end")

    def button(self, title, command):
        ttk.Button(self.buttons, text=title, command=command).pack(side="left", padx=2)

    def hover_tile(self, event):
        c = self.canvas
        target = c.find_withtag("current")
        if not target:
            return
        for tag in c.gettags(target[0]):
            if tag.startswith("tile-"):
                tile = int(tag[5:])
                x, y = c.coords(target[0])
                raised = event.type == tk.EventType.Enter
                face = f"face-{tile}"
                c.coords(face, x, y - 4 if raised else y)
                images = self.pics.highlight if raised else self.pics.large
                c.itemconfigure(face, image=images[code(tile)])
                return

    def click_tile(self, event):
        tags = self.canvas.gettags("current")
        for action in self.legal:
            if f"tile-{action.tiles[0]}" in tags:
                self.submit(action)
                return

    def submit(self, action, claim=False):
        self.reach = False
        if claim:
            self.game.resolve(action)
        else:
            self.game.act(action)
        self.refresh()

    def toggle_reach(self):
        self.reach = not self.reach
        self.refresh()

    def refresh(self):
        g = self.game
        self.legal = []
        self.claims = []
        for widget in self.buttons.winfo_children():
            widget.destroy()
        msg = g.note
        if g.phase == "over":
            self.info.config(text=g.result + "\n\n" + "\n".join(
                f"P{i + 1}　{s - g.before[i]:+d} 點" for i, s in enumerate(g.scores)))
            msg = "對局結束" if g.finished else "本局結束"
            self.button("儲存戰績", self.save_results)
            if g.finished:
                self.button("再玩一場", lambda: self.begin(None))
            else:
                self.button("下一局", self.next_hand)
        else:
            self.info.config(text=g.hand_hint())
        if g.phase == "draw":
            self.later(260, g.draw)
        elif g.phase == "discard":
            actions = g.moves()
            if g.turn == 0:
                self.legal = [a for a in actions if a.kind == ("立直" if self.reach else "打")]
                msg = "選擇立直宣告牌" if self.reach else "點選手牌出牌"
                if any(a.kind == "立直" for a in actions):
                    self.button("取消立直" if self.reach else "立直", self.toggle_reach)
                for a in actions:
                    if a.kind not in ("打", "立直"):
                        tile = a.tiles[0] if a.tiles else g.drawn
                        self.button(action_name(a, tile), lambda a=a: self.submit(a))
            else:
                self.later(780, lambda: g.act(g.bot_move(actions)))
        elif g.phase == "claim":
            if g.upgrade is not None:
                msg = f"P{g.turn + 1} 加槓 {code(g.last)}"
            self.record(msg)
            self.claims = g.choices(0) if g.turn != 0 else []
            if self.claims:
                for kind in dict.fromkeys(a.kind for a in self.claims):
                    options = [a for a in self.claims if a.kind == kind]
                    if len(options) == 1:
                        a = options[0]
                        self.button(action_name(a, g.last), lambda a=a: self.submit(a, True))
                    else:
                        chooser = ttk.Menubutton(self.buttons, text=kind + tile_name(g.last))
                        menu = tk.Menu(chooser, tearoff=False)
                        for a in options:
                            menu.add_command(label=action_name(a, g.last, detail=True),
                                             command=lambda a=a: self.submit(a, True))
                        chooser.configure(menu=menu)
                        chooser.pack(side="left", padx=2)
                self.button("跳過", lambda: self.submit(None, True))
            else:
                self.later(440, g.resolve)
        self.message.config(text=msg)
        self.paint()

    def next_hand(self):
        self.game.advance_hand()
        self.history.delete(0, "end")
        self.refresh()

    def save_results(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".txt",
                                            initialfile="mahjong-results.txt", title="儲存戰績")
        if path:
            try:
                self.game.save_results(path)
            except OSError as error:
                messagebox.showerror("無法儲存", str(error), parent=self.root)

    def meld_row(self, left, right, width, cy):
        """Keep both corner strips on one line, with a gap between groups."""
        strips = []
        for seat in (left, right):
            strip = []
            for group in self.game.players[seat].melds:
                if strip:
                    strip.append(None)
                strip.extend(code(t) for t in group.tiles)
            strips.append(strip)
        def span(strip, tile_width):
            return sum(tile_width if name else 6 for name in strip)

        widths = [32 if seat % 2 else 20 for seat in (left, right)]
        if sum(span(s, n) for s, n in zip(strips, widths)) > width - 30:
            widths[0 if left % 2 else 1] = 16
        for seat, strip, size in zip((left, right), strips, widths):
            start = 10 if seat == left else width - 10 - span(strip, size)
            images = self.pics.compact if size == 16 else self.pics.small
            for name in strip:
                if name:
                    self.canvas.create_image(start + size / 2, cy, image=images[name, seat])
                    start += size
                else:
                    start += 6

    def paint(self):
        c, g = self.canvas, self.game
        w, h = c.winfo_width(), c.winfo_height()
        if w < 100:
            return
        c.delete("all")
        x, y = w // 2, h // 2 - 10
        top_melds = g.players[2].melds or g.players[1].melds
        bottom_melds = g.players[3].melds or g.players[0].melds
        if top_melds:
            self.meld_row(2, 1, w, 19)
        if bottom_melds:
            self.meld_row(3, 0, w, h - 19)

        def text_at(px, py, text, size=10, color=INK, bold=False):
            return c.create_text(px, py, text=text, fill=color,
                                 font=(FONT, size, "bold" if bold else "normal"))

        def picture(px, py, name, seat):
            c.create_image(px, py, image=self.pics.small[name, seat])

        # The rivers face their owners. Every six discards start a new row.
        for seat, p in enumerate(g.players):
            for index, (t, serial) in enumerate(p.river):
                row, col = divmod(index, 6)
                # Extra discards in unusually long rivers extend the outermost row.
                if row > 3:
                    col += (row - 3) * 6
                    row = 3
                if seat == 0:
                    px, py = x - 57 + col * 23, y + 78 + row * 34
                elif seat == 2:
                    px, py = x + 57 - col * 23, y - 78 - row * 34
                elif seat == 1:
                    px, py = x + 91 + row * 34, y + 57 - col * 23
                else:
                    px, py = x - 91 - row * 34, y - 57 + col * 23
                if g.phase == "claim" and seat == g.turn and t == g.last:
                    c.create_rectangle(px-18, py-18, px+18, py+18, fill="#e6d6f6", outline=PURPLE)
                angle = (seat + 1) % 4 if serial == p.sideways else seat
                picture(px, py, code(t), angle)
        c.create_rectangle(x-71, y-56, x+71, y+56, fill=PAPER, outline=INK, width=2)
        c.create_rectangle(x-70, y-55, x+70, y-51, fill=PURPLE, outline="")
        text_at(x, y-33, g.title, 12, bold=True)
        text_at(x, y-10, f"餘 {len(g.wall)} 張   ·   供託 {g.sticks}", 9, MUTED)
        for i, t in enumerate(g.indicators):
            picture(x + (i - (len(g.indicators)-1)/2)*22, y+22, code(t), 0)
        for seat, p in enumerate(g.players):
            drawn = g.drawn if seat == g.turn and g.phase == "discard" else None
            tag = f"P{seat+1}  {WINDS[(seat-g.dealer)%4]}  ·  {g.scores[seat]:,}"
            if p.riichi:
                tag += "  立直"
            color = PURPLE if seat == g.turn and g.phase != "over" else INK
            hand = p.hand.copy()
            if drawn is not None:
                hand.remove(drawn)
            if seat == 0:
                shift = 22 if bottom_melds else 0
                badge_x = x
                if bottom_melds and h < 640 and len(p.river) > 18:
                    badge_x = x - 160
                text_at(badge_x, h-96-shift, "你   " + tag, 11, color, True)
                n = len(hand) + int(drawn is not None)
                first = x - ((n-1)*42 + (14 if drawn is not None else 0))/2
                for j, tile in enumerate(hand + ([drawn] if drawn is not None else [])):
                    px = first + 42*j + (14 if j == len(hand) else 0)
                    action = next((a for a in self.legal if a.tiles[0] == tile), None)
                    name = code(tile)
                    c.create_image(px, h-47-shift, image=self.pics.large[name],
                                   state="disabled", tags=(f"face-{tile}",))
                    if action:
                        c.create_image(px, h-47-shift, image=self.pics.hitbox,
                                       tags=("playable", f"tile-{tile}"))
                    if not action and self.reach:
                        c.create_rectangle(px-19,h-79-shift,px+19,h-16-shift,fill=TABLE,stipple="gray50",outline="")
            elif seat == 2:
                text_at(x, 83 if top_melds else 19, tag, 11, color, True)
                for j in range(len(hand)):
                    picture(x + (j-(len(hand)-1)/2)*22, 54 if top_melds else 51, "back", seat)
                if drawn is not None:
                    picture(x - (len(hand)+1)*11 - 9, 54 if top_melds else 51, "back", seat)
            else:
                px = w-36 if seat == 1 else 36
                text_at(w-66 if seat == 1 else 66, y-181, tag, 10, color, True)
                for j in range(len(hand)):
                    picture(px, y + (j-(len(hand)-1)/2)*21, "back", seat)
                if drawn is not None:
                    sign = -1 if seat == 1 else 1
                    picture(px, y + sign*((len(hand)+1)*10.5+10), "back", seat)


if __name__ == "__main__":
    root = tk.Tk()
    Table(root, sys.argv[1] if len(sys.argv) > 1 else None)
    root.mainloop()

