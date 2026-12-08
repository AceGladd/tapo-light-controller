import copy
import datetime as dt
import math
import time
import tkinter as tk
from uuid import uuid4

import customtkinter as ctk

from .language import tr
from .playback import check_steps
from .studio_art import hex_color, hue_rgb
from .timers import DAYS, countdown, description, weekly
from .widgets import (
    ACCENT,
    DIM,
    FONT,
    INNER,
    LINE,
    PRESETS,
    button,
    card,
    entry,
    label,
    row,
)

MODES = ("Elle", "Belirli saat", "Haftalık", "Geri sayım")
STEP_NAMES = {"light": "Renk ve parlaklık", "wait": "Bekle", "on": "Aç", "off": "Kapat"}


def light(hue=38, sat=50, level=80, seconds=0):
    return dict(type="light", hue=hue, sat=sat, level=level, seconds=seconds)


def title(item):
    return item.get("name") or tr("Işığı kapat" if item["action"] == "off" else "Işığı aç")


def step_caption(step):
    kind = step["type"]
    if kind == "light":
        name = next((n for n, h, s in PRESETS if (h, s) == (step["hue"], step["sat"])), "Özel renk")
        return f"{tr(name)}   ·   %{step['level']}   ·   {step['seconds']} {tr('sn geçiş')}"
    if kind == "wait":
        return f"{step['seconds']} {tr('sn bekle')}"
    return "Işığı aç" if kind == "on" else "Işığı kapat"


def field(parent, caption, variable, width=80):
    box = row(parent)
    label(box, caption, 11, DIM).pack(anchor="w", pady=(0, 2))
    control = entry(box, textvariable=variable, width=width)
    control.configure(height=30)
    control.pack(fill="x")
    return box


def compact(parent, text, command, width=36, primary=False):
    b = button(parent, text, command, primary, width)
    b.configure(height=29, font=(FONT, 12, "bold"))
    return b


def pages(parent, index, count, move):
    bar = row(parent)
    prev = compact(bar, "‹", lambda: move(index - 1), 30)
    prev.pack(side="left")
    prev.configure(state="normal" if index else "disabled")
    label(bar, f"  {index + 1} / {count}  ", 12, DIM).pack(side="left")
    nxt = compact(bar, "›", lambda: move(index + 1), 30)
    nxt.pack(side="left")
    nxt.configure(state="normal" if index + 1 < count else "disabled")
    return bar


def library(app):
    items = app.schedule.items if app.schedule else []
    total = max(1, math.ceil(len(items) / 4))
    app.library_index = min(app.library_index, total - 1)
    box = card(app.content)
    box.pack(fill="both", expand=True)
    top = row(box)
    top.pack(fill="x", padx=16, pady=(12, 7))
    label(top, f"{tr('Programlarım')}   ·   {len(items)}", 17, bold=True).pack(side="left")

    def change(index):
        app.library_index = index
        app.show(app.page)

    pages(top, app.library_index, total, change).pack(side="right")
    if not items:
        inner = row(box)
        inner.pack(expand=True)
        label(inner, "İlk ışık akışını oluştur", 20, bold=True).pack(anchor="center")
        label(inner, "Renk, parlaklık ve bekleme adımlarını istediğin sıraya diz.", 13, DIM).pack(
            pady=(3, 12)
        )
        compact(inner, "Gün batımı örneğini aç", lambda: app.edit_program(example=True), 170, True).pack()
    for item in items[4 * app.library_index : 4 * app.library_index + 4]:
        line = ctk.CTkFrame(box, fg_color=INNER, corner_radius=10)
        line.pack(fill="x", padx=14, pady=3)
        actions = row(line)
        actions.pack(side="right", padx=8)
        compact(actions, "▶ Başlat", lambda i=item: app.play(i), 66, True).pack(side="left", padx=2)
        compact(actions, "Düzenle", lambda i=item: app.edit_program(i), 62).pack(side="left", padx=2)
        if item["kind"] == "weekly":
            compact(
                actions,
                "Sürdür" if item.get("paused") else "Duraklat",
                lambda i=item: app.pause_timer(i["id"]),
                66,
            ).pack(side="left", padx=2)
        compact(actions, "Sil", lambda i=item: app.remove_timer(i["id"]), 38).pack(side="left", padx=2)
        info = row(line)
        info.pack(side="left", fill="x", expand=True, padx=12, pady=5)
        label(info, title(item), 14, bold=True).pack(anchor="w")
        detail = tr(description(item)) + ("   ·   " + tr("Duraklatıldı") if item.get("paused") else "")
        label(info, detail, 11, DIM).pack(anchor="w")


class ProgramEditor:
    def __init__(self, app, item=None, example=False):
        self.app = app
        self.original = item
        data = item or {}
        self.steps = copy.deepcopy(data.get("steps") or ([{"type": item["action"]}] if item else [light()]))
        if example:
            self.steps = [light(42, 100, 90), {"type": "wait", "seconds": 5}, light(278, 100, 15, 20)]
        self.name = tk.StringVar(value=title(item) if item else tr("Gün batımı" if example else "Yeni akış"))
        self.repeats = tk.StringVar(value=str(data.get("repeats", 1)))
        self.mode = {"once": "Belirli saat", "weekly": "Haftalık", "manual": "Elle"}[
            data.get("kind", "manual")
        ]
        due = dt.datetime.fromtimestamp(data.get("due", time.time() + 3600))
        self.date = tk.StringVar(value=due.strftime("%Y-%m-%d"))
        self.clock = tk.StringVar(value=data.get("clock", due.strftime("%H:%M")))
        self.minutes = tk.StringVar(value="30")
        self.days = set(data.get("days", range(7)))
        self.selected = 0
        self.inspector_kind = None
        self.drag_from = None
        self.draw()

    def draw(self):
        deck = row(self.app.content)
        deck.pack(fill="both", expand=True)
        deck.columnconfigure(0, weight=2, uniform="editor")
        deck.columnconfigure(1, weight=3, uniform="editor")
        deck.rowconfigure(0, weight=1)
        left, right = card(deck), card(deck)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        right.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        setup = row(left)
        setup.pack(fill="both", expand=True, padx=12, pady=10)
        label(setup, "Program ayarları", 17, bold=True).pack(anchor="w")
        field(setup, "Ad", self.name).pack(fill="x", pady=(6, 4))
        label(setup, "Başlangıç", 11, DIM).pack(anchor="w")
        mode = ctk.CTkOptionMenu(
            setup,
            values=[tr(m) for m in MODES],
            command=self.change_mode,
            fg_color=INNER,
            button_color=LINE,
            button_hover_color="#514661",
            font=(FONT, 13),
            height=30,
        )
        mode.set(tr(self.mode))
        mode.pack(fill="x")
        self.when = row(setup)
        self.when.pack(fill="x", pady=5)
        self.timing()
        field(setup, "Tekrar (0 = sürekli)", self.repeats, 60).pack(anchor="w")
        compact(setup, "Şimdi çalıştır", self.preview, 95).pack(anchor="w", pady=(6, 0))
        inside = row(right)
        inside.pack(fill="both", expand=True, padx=12, pady=10)
        top = row(inside)
        top.pack(fill="x")
        label(top, "Akış adımları", 17, bold=True).pack(side="left")
        self.pager = row(top)
        self.pager.pack(side="right")
        self.stack = row(inside)
        self.stack.pack(fill="x", pady=(4, 3))
        bar = row(inside)
        bar.pack(fill="x")
        for kind, caption in (("light", "+ Renk"), ("wait", "+ Bekle"), ("on", "+ Aç"), ("off", "+ Kapat")):
            compact(bar, caption, lambda k=kind: self.insert(k), 52).pack(side="left", padx=1)
        for caption, cb in (("Sil", self.delete), ("↓", lambda: self.move(1)), ("↑", lambda: self.move(-1))):
            compact(bar, caption, cb, 29).pack(side="right", padx=1)
        self.inspector = row(inside)
        self.inspector.pack(fill="x", pady=(6, 0))
        self.refresh()

    def timing(self):
        for child in self.when.winfo_children():
            child.destroy()
        if self.mode == "Geri sayım":
            field(self.when, "Dakika", self.minutes).pack(anchor="w")
        elif self.mode in ("Belirli saat", "Haftalık"):
            times = row(self.when)
            times.pack(fill="x")
            if self.mode == "Belirli saat":
                field(times, "Tarih (YYYY-MM-DD)", self.date, 110).pack(side="left", padx=(0, 6))
            field(times, "Saat (SS:DD)", self.clock, 70).pack(side="left")
            if self.mode == "Haftalık":
                bar = row(self.when)
                bar.pack(fill="x", pady=(4, 0))
                for i, name in enumerate(DAYS):
                    b = compact(bar, name, lambda d=i: self.day(d), 20)
                    b.configure(font=(FONT, 10, "bold"), fg_color="#54466c" if i in self.days else INNER)
                    bar.columnconfigure(i, weight=1, uniform="days")
                    b.grid(row=0, column=i, sticky="ew", padx=1)

    def change_mode(self, value):
        self.mode = next(m for m in MODES if value in (m, tr(m)))
        self.timing()

    def day(self, index):
        self.days.symmetric_difference_update({index})
        self.timing()

    def choose(self, index):
        if self.flush():
            self.selected = max(0, min(index, len(self.steps) - 1))
            self.refresh()

    def flush(self):
        if not self.inspector_kind or not self.steps:
            return True
        try:
            step = self.steps[self.selected].copy()
            if self.inspector_kind in ("light", "wait"):
                step["seconds"] = int(self.duration.get())
            if self.inspector_kind == "light":
                step["level"] = int(self.level.get())
            check_steps([step], 1)
            self.steps[self.selected] = step
        except (ValueError, TypeError):
            self.app.status("Parlaklık 1–100, geçiş 0–3600, bekleme 1–86400 saniye olmalı.", True)
            return False
        return True

    def refresh(self):
        for parent in (self.stack, self.inspector, self.pager):
            for child in parent.winfo_children():
                child.destroy()
        page = self.selected // 3
        pages(self.pager, page, max(1, math.ceil(len(self.steps) / 3)), lambda p: self.choose(3 * p)).pack()
        self.targets = []
        for i in range(page * 3, min(page * 3 + 3, len(self.steps))):
            step = self.steps[i]
            selected = i == self.selected
            line = ctk.CTkFrame(self.stack, fg_color="#393146" if selected else INNER,
                                corner_radius=8, border_width=1, border_color=ACCENT if selected else LINE)
            line.pack(fill="x", pady=2)
            handle = label(line, "≡", 17, DIM, cursor="hand2")
            handle.pack(side="left", padx=(9, 5), pady=4)
            shade = hex_color(hue_rgb(step["hue"], step["sat"])) if step["type"] == "light" else DIM
            chip = ctk.CTkButton(line, text="✓" if selected else "", width=25, height=22,
                                 corner_radius=6, fg_color=shade, hover_color=shade,
                                 text_color="#15121c" if sum(bytes.fromhex(shade[1:])) > 330 else "#ffffff",
                                 command=lambda n=i: self.choose(n))
            chip.pack(side="left", padx=(0, 4))
            caption = compact(line, f"{i+1}.  {tr(step_caption(step))}", lambda n=i: self.choose(n))
            caption.configure(anchor="w", fg_color="transparent")
            caption.pack(side="left", fill="x", expand=True, padx=(0, 3), pady=2)
            self.targets.append((i, line))
            line.bind("<Button-1>", lambda e, n=i: self.choose(n), add="+")
            handle.bind("<ButtonPress-1>", lambda e, n=i: self.press(n), add="+")
            handle.bind("<ButtonRelease-1>", lambda e, n=i: self.drop(e.y_root, n), add="+")
        self.inspector_kind = None
        if not self.steps:
            label(self.inspector, "Başlamak için bir adım ekleyin.", 12, DIM).pack(anchor="w")
            return
        step = self.steps[self.selected]
        kind = self.inspector_kind = step["type"]
        label(
            self.inspector, f"{tr('Adım')} {self.selected + 1}   ·   {tr(STEP_NAMES[kind])}", 13, ACCENT, True
        ).pack(anchor="w")
        fields = row(self.inspector)
        fields.pack(fill="x")
        if kind == "light":
            palette = row(self.inspector)
            palette.pack(fill="x", before=fields, pady=(2, 4))
            for i, (name, hue, sat) in enumerate([("Panel rengi", self.app.hue, self.app.sat), *PRESETS]):
                color = hex_color(hue_rgb(hue, sat))
                active = (hue, sat) == (step["hue"], step["sat"])
                swatch = ctk.CTkButton(
                    palette, text="", fg_color=color, hover_color=color, width=16, height=15,
                    corner_radius=5, border_width=2 if active else 0, border_color="#ffffff",
                    command=lambda h=hue, s=sat: self.pick_color(h, s),
                )
                column = i % 11
                palette.columnconfigure(column, weight=1, uniform="swatches")
                swatch.grid(row=i // 11, column=column, sticky="ew", padx=1, pady=1)
            self.level = tk.StringVar(value=str(step["level"]))
            field(fields, "Parlaklık %", self.level, 62).pack(side="left", padx=(0, 5))
        if kind in ("wait", "light"):
            self.duration = tk.StringVar(value=str(step["seconds"]))
            field(fields, "Geçiş (sn)" if kind == "light" else "Bekleme (sn)", self.duration, 74).pack(
                side="left"
            )
            compact(fields, "Uygula", self.apply, 55).pack(side="left", anchor="s", padx=5)

    def pick_color(self, hue, sat):
        if self.flush():
            self.steps[self.selected].update(hue=hue, sat=sat)
            self.refresh()

    def apply(self):
        if self.flush():
            self.refresh()

    def press(self, index):
        self.drag_from = index if self.flush() else None

    def drop(self, y, index):
        if self.drag_from is None:
            return
        source = self.drag_from
        self.drag_from = None
        target = next(
            (
                i
                for i, line in self.targets
                if line.winfo_rooty() <= y < line.winfo_rooty() + line.winfo_height()
            ),
            index,
        )
        self.reorder(source, target)

    def reorder(self, source, target):
        self.steps.insert(target, self.steps.pop(source))
        self.selected = target
        self.refresh()

    def move(self, delta):
        if self.steps and self.flush():
            self.reorder(self.selected, max(0, min(self.selected + delta, len(self.steps) - 1)))

    def insert(self, kind):
        if not self.flush():
            return
        if len(self.steps) >= 128:
            self.app.status("Bir akış en çok 128 adım içerebilir.", True)
            return
        step = light() if kind == "light" else {"type": kind}
        if kind == "wait":
            step["seconds"] = 5
        self.selected = min(self.selected + 1, len(self.steps))
        self.steps.insert(self.selected, step)
        self.refresh()

    def delete(self):
        if self.steps:
            self.steps.pop(self.selected)
            self.selected = max(0, min(self.selected, len(self.steps) - 1))
            self.refresh()

    def payload(self):
        name = self.name.get().strip()
        if not 1 <= len(name) <= 48:
            raise ValueError("Program adı 1–48 karakter olmalı.")
        try:
            repeats = int(self.repeats.get())
        except ValueError:
            raise ValueError("Tekrar sayısı 0–99 arasında olmalı.") from None
        check_steps(self.steps, repeats)
        return dict(name=name, action="sequence", steps=copy.deepcopy(self.steps), repeats=repeats)

    def preview(self):
        if self.flush():
            try:
                self.app.play(self.payload())
            except ValueError as exc:
                self.app.status(str(exc), True)

    def save(self):
        if not self.flush():
            return
        try:
            data = self.payload()
            if self.mode == "Haftalık":
                item = weekly(self.clock.get(), self.days, "sequence")
            elif self.mode == "Geri sayım":
                if not self.minutes.get().strip().isdecimal():
                    raise ValueError("Dakikayı tam sayı olarak girin.")
                item = countdown(int(self.minutes.get()), "sequence")
            elif self.mode == "Belirli saat":
                try:
                    due = dt.datetime.strptime(
                        f"{self.date.get()} {self.clock.get()}", "%Y-%m-%d %H:%M"
                    ).timestamp()
                except ValueError:
                    raise ValueError("Geçerli bir tarih ve 24 saat biçiminde saat girin.") from None
                if due <= time.time():
                    raise ValueError("Gelecekte bir saat seçin.")
                item = dict(id=uuid4().hex, kind="once", due=due)
            else:
                item = dict(id=uuid4().hex, kind="manual")
            item.update(data)
            if self.original:
                item["id"] = self.original["id"]
                if item["kind"] == "weekly" and self.original.get("paused"):
                    item["paused"] = True
            self.app.save_program(item)
        except (ValueError, OSError) as exc:
            self.app.status(str(exc) if isinstance(exc, ValueError) else "Program kaydedilemedi.", True)
