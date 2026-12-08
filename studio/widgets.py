import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageTk

from .language import tr
from .studio_art import spectrum, stage

ROOT = "#111018"
CARD = "#1c1b27"
INNER = "#252333"
LINE = "#373443"
TEXT = "#f5f2fb"
DIM = "#b6b0c4"
MUTED = "#9790a8"
ACCENT = "#baa8ff"
GREEN = "#91dcc2"
ERROR = "#ffaaaa"
FONT = "Segoe UI"
PRESETS = [
    ("Kırmızı", 0, 100),
    ("Somon", 12, 58),
    ("Turuncu", 26, 100),
    ("Altın", 42, 100),
    ("Sarı", 58, 100),
    ("Limon", 82, 92),
    ("Yeşil", 120, 100),
    ("Mint", 155, 60),
    ("Turkuaz", 180, 100),
    ("Buz mavisi", 198, 55),
    ("Gök mavisi", 212, 95),
    ("Lacivert", 238, 100),
    ("Çivit", 262, 100),
    ("Mor", 278, 100),
    ("Lavanta", 272, 42),
    ("Macenta", 300, 100),
    ("Fuşya", 328, 95),
    ("Pudra", 336, 42),
    ("Krem", 38, 30),
    ("Beyaz", 210, 6),
]


def row(parent):
    return ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)


def card(parent):
    return ctk.CTkFrame(parent, fg_color=CARD, border_width=1, border_color=LINE, corner_radius=18)


def label(parent, text, size=14, color=TEXT, bold=False, **kwargs):
    return ctk.CTkLabel(
        parent,
        text=tr(text),
        font=(FONT, size, "bold" if bold else "normal"),
        text_color=color,
        height=size + 6,
        anchor="w",
        **kwargs,
    )


def button(parent, text, command, primary=False, width=100, **kwargs):
    return ctk.CTkButton(
        parent,
        text=tr(text),
        command=command,
        width=width,
        height=31,
        corner_radius=9,
        fg_color=ACCENT if primary else INNER,
        hover_color="#c9baff" if primary else "#393548",
        text_color="#211932" if primary else TEXT,
        font=(FONT, 13, "bold"),
        **kwargs,
    )


def entry(parent, placeholder="", **kwargs):
    return ctk.CTkEntry(
        parent,
        height=32,
        fg_color=ROOT,
        border_color=LINE,
        corner_radius=9,
        text_color=TEXT,
        placeholder_text=placeholder,
        font=(FONT, 14),
        **kwargs,
    )


def segments(parent, values, **kwargs):
    return ctk.CTkSegmentedButton(
        parent,
        values=values,
        height=34,
        fg_color=INNER,
        selected_color="#504366",
        selected_hover_color="#665681",
        unselected_color=INNER,
        unselected_hover_color=LINE,
        text_color=TEXT,
        font=(FONT, 13),
        **kwargs,
    )


class Preview(tk.Canvas):
    def __init__(self, parent, height):
        super().__init__(parent, height=height, width=1, bg=CARD, highlightthickness=0)
        self.values = ((255, 211, 151), 75, True)
        self.job = None
        self.bind("<Configure>", lambda event: self.refresh())
        self.bind("<Destroy>", self.cancel)

    def cancel(self, event=None):
        if self.job:
            self.after_cancel(self.job)
            self.job = None

    def refresh(self, values=None):
        if values:
            self.values = values
        self.cancel()
        self.job = self.after(35, self.draw)

    def draw(self):
        self.job = None
        width, height = self.winfo_width(), self.winfo_height()
        if min(width, height) < 2:
            return
        art = stage(*self.values, max(80, min(1800, round(width * 340 / height))))
        base = art.resize((width, height), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(base, master=self)
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")


class Spectrum(tk.Canvas):
    def __init__(self, parent, preview, commit):
        super().__init__(parent, width=1, height=32, highlightthickness=0, bg=CARD, cursor="crosshair")
        self.preview, self.commit = preview, commit
        self.hue, self.sat = 38, 30
        self.bind("<Configure>", self.resize)
        self.bind("<Button-1>", self.pick)
        self.bind("<B1-Motion>", self.pick)
        self.bind("<ButtonRelease-1>", lambda event: self.pick(event, True))

    def resize(self, event):
        self.photo = ImageTk.PhotoImage(spectrum(event.width, event.height), master=self)
        self.delete("all")
        self.create_image(0, 0, image=self.photo, anchor="nw")
        self.mark(self.hue, self.sat)

    def mark(self, hue, sat):
        self.hue, self.sat = hue, sat
        w, h = self.winfo_width(), self.winfo_height()
        x = max(5, min(w - 5, hue * w / 360))
        y = max(5, min(h - 5, (100 - sat) * h / 94))
        self.delete("mark")
        for radius, color in ((7, "#342e41"), (5, "#ffffff")):
            self.create_oval(
                x - radius, y - radius, x + radius, y + radius, outline=color, width=2, tags="mark"
            )

    def pick(self, event, release=False):
        hue = min(360, max(0, round(event.x * 360 / max(1, self.winfo_width() - 1))))
        sat = min(100, max(6, round(100 - event.y * 94 / max(1, self.winfo_height() - 1))))
        self.mark(hue, sat)
        (self.commit if release else self.preview)(hue, sat, "Özel renk")
