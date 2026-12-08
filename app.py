from __future__ import annotations

import datetime as dt
import math
import os
import queue
import time
import tkinter as tk

import customtkinter as ctk
from PIL import ImageTk

from studio import language
from studio.connection import ConnectionForm
from studio.device import DeviceWorker
from studio.language import tr
from studio.local_store import InstanceLock, LocalStore, device_key, set_startup
from studio.playback import Playback
from studio.programs import ProgramEditor, library, pages, title
from studio.studio_art import hex_color, hue_rgb, logo
from studio.timers import Schedule, countdown, next_run
from studio.widgets import (
    ACCENT,
    DIM,
    ERROR,
    FONT,
    GREEN,
    INNER,
    LINE,
    PRESETS,
    ROOT,
    TEXT,
    Preview,
    Spectrum,
    button,
    card,
    label,
    row,
)

PANEL, TIMERS, SETTINGS = "Işık paneli", "Zamanlayıcılar", "Ayarlar"
LOGIN = "Cihaz bağlantısı"
EDITOR = "Akış düzenleyici"
SECTIONS = (PANEL, TIMERS, SETTINGS)


class TapoDesktopApp(ctk.CTk):
    def __init__(self, store=None, worker=None):
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=ROOT)
        self.hidden = os.name == "nt"
        self.tray = None
        self.poll_job = None
        self.pending_commands = 0
        self.closing = False
        if self.hidden:
            self.withdraw()
        self.title("Tapo Light Studio")
        scale = self._get_window_scaling()
        sw, sh = self.winfo_screenwidth() / scale, self.winfo_screenheight() / scale
        fit = min(1, sw / 800, sh / 560)
        if fit < 1:
            ctk.set_widget_scaling(fit)
            ctk.set_window_scaling(fit)
            sw, sh = sw / fit, sh / fit
        self.geometry(f"{min(900, int(sw) - 12)}x{min(505, int(sh) - 45)}")
        self.minsize(min(760, int(sw) - 12), min(488, int(sh) - 45))
        self.icon_art = logo()
        self.icon_photo = ImageTk.PhotoImage(self.icon_art, master=self)
        self.after(250, lambda: self.iconphoto(True, self.icon_photo))
        self.store = store or LocalStore()
        self.worker = worker or DeviceWorker()
        self.worker.start()
        self.profile = self.pending = self.schedule = self.connection_form = None
        self.after_connection = None
        self.connected = self.connecting = self.remembered = False
        self.epoch = 0
        self.retry_at = 0
        self.last_tick = 0
        self.brightness_job = None
        self.startup = False
        self.page = PANEL
        self.library_index = 0
        self.player = None
        self.upcoming = []
        self.editor = None
        self.edit_source = None
        self.example = False
        try:
            self.preferences = self.store.read_json("settings.json", {})
            if not isinstance(self.preferences, dict):
                self.preferences = {}
        except (ValueError, OSError):
            self.preferences = {}
        language.current = self.preferences.get("language", "tr")
        self.reset_light()
        self.nav = {}
        self.make_shell()
        self.show(PANEL)
        self.after(250, self.window_style)
        self.bind("<Alt-Left>", lambda e: self.turn(-1))
        self.bind("<Alt-Right>", lambda e: self.turn(1))
        if self.hidden:
            import pystray

            self.tray = pystray.Icon(
                "TapoLightStudio", self.icon_art, "Tapo Light Studio",
                pystray.Menu(
                    pystray.MenuItem(lambda _: tr("Paneli aç"), lambda: self.after(0, self.open_panel), default=True),
                    pystray.MenuItem(lambda _: tr("Çıkış"), lambda: self.after(0, self.close)),
                ),
            )
            self.tray.run_detached()
        self.protocol("WM_DELETE_WINDOW", self.hide_panel if self.tray else self.close)
        self.after(100, self.restore)
        self.wake()

    def wake(self, delay=0):
        if self.poll_job is not None:
            self.after_cancel(self.poll_job)
        self.poll_job = self.after(delay, self.poll)

    def hide_panel(self):
        self.hidden = True
        self.withdraw()
        self.wake()

    def open_panel(self):
        if self.closing:
            return
        self.hidden = False
        self.deiconify()
        self.lift()
        self.focus_force()
        self.sync_light()
        self.update_next()
        self.wake()

    def send_command(self, command, **data):
        self.pending_commands += 1
        self.worker.send(command, **data)
        self.wake(80)

    def reset_light(self):
        self.power, self.level = None, 75
        self.hue, self.sat, self.color_name = 38, 38, "Ambre"

    def window_style(self):
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            windows = ctypes.windll.user32
            windows.GetParent.restype = wintypes.HWND
            handle = wintypes.HWND(windows.GetParent(wintypes.HWND(self.winfo_id())))
            for attribute, value in ((20, 1), (33, 2), (38, 2)):
                option = ctypes.c_int(value)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(handle, attribute, ctypes.byref(option), 4)

    def make_shell(self):
        top = ctk.CTkFrame(self, fg_color="#24212f", corner_radius=0)
        top.pack(fill="x")
        self.brand_image = ctk.CTkImage(light_image=self.icon_art, dark_image=self.icon_art, size=(27, 27))
        brand = label(top, "  Tapo Studio", 17, bold=True, image=self.brand_image, compound="left")
        brand.pack(side="left", padx=(14, 16), pady=9)
        self.navbar = row(top)
        self.navbar.pack(side="left")
        for name in SECTIONS:
            b = button(self.navbar, name, lambda page=name: self.show(page), width=66)
            b.pack(side="left", padx=2)
            self.nav[name] = b
        self.badge = label(top, "", 12, bold=True, corner_radius=10, fg_color=INNER)
        self.badge.pack(side="right", padx=(4, 10))
        ctk.CTkFrame(self, height=1, fg_color="#494155", corner_radius=0).pack(fill="x")
        bottom = row(self)
        bottom.pack(side="bottom", fill="x", padx=14, pady=(2, 6))
        self.pager = row(bottom)
        self.pager.pack(side="right")
        self.stop_button = button(bottom, "■  Durdur", self.stop_playback, width=85)
        self.footer = label(bottom, "Bir renk seçin veya bir akış oluşturun.", 12, DIM)
        self.footer.pack(side="left", fill="x", expand=True)
        self.content = row(self)
        self.content.pack(fill="both", expand=True, padx=14, pady=(7, 5))
        self.connection_badge()

    def turn(self, delta):
        section = TIMERS if self.page == EDITOR else SETTINGS if self.page == LOGIN else self.page
        self.show(SECTIONS[max(0, min(2, SECTIONS.index(section) + delta))])
        return "break"

    def connection_badge(self):
        caption = "Bağlı" if self.connected else "Bağlanıyor…" if self.connecting else "Çevrimdışı"
        self.badge.configure(text=f"   ●   {tr(caption)}   ", text_color=GREEN if self.connected else DIM)

    def status(self, text, error=False):
        self.footer.configure(text=tr(text), text_color=ERROR if error else DIM)

    def restore(self):
        if os.name == "nt":
            try:
                self.startup = self.store.read_json("settings.json", {}).get("startup", True)
                set_startup(self.startup)
            except (ValueError, AttributeError, OSError):
                self.startup = False
                self.status("Windows başlangıç ayarı uygulanamadı.", True)
        try:
            self.profile = self.store.load()
        except Exception:
            self.status("Kayıtlı giriş açılamadı. Cihaz bağlantısını yeniden ayarlayın.", True)
        if self.profile:
            self.remembered = True
            self.connect(self.profile, True)
        if self.page == SETTINGS:
            self.show(SETTINGS)

    def show(self, page):
        if self.page == LOGIN and page != LOGIN:
            self.after_connection = None
        self.connection_form = self.editor = None
        self.page = page
        for child in self.content.winfo_children():
            child.destroy()
        section = TIMERS if page == EDITOR else SETTINGS if page == LOGIN else page
        for key, item in self.nav.items():
            item.configure(
                fg_color="#41394f" if key == section else "transparent",
                text_color=TEXT if key == section else DIM,
            )
        for child in self.pager.winfo_children():
            child.destroy()
        pages(self.pager, SECTIONS.index(section), len(SECTIONS), lambda i: self.show(SECTIONS[i])).pack()
        head = row(self.content)
        head.pack(fill="x", pady=(0, 7))
        label(head, page, 23, bold=True).pack(side="left")
        if page == PANEL:
            if not self.connected:
                button(head, "Cihaz bağla", self.login, True, 100).pack(side="right")
            self.panel()
        elif page == TIMERS:
            button(head, "＋ Yeni program", self.edit_program, True, 125).pack(side="right")
            library(self)
        elif page == EDITOR:
            button(head, "Kaydet", lambda: self.editor.save(), True, 100).pack(side="right", padx=(6, 0))
            button(head, "‹  Programlarım", lambda: self.show(TIMERS), width=110).pack(side="right")
            self.editor = ProgramEditor(self, self.edit_source, self.example)
        elif page == LOGIN:
            button(head, "‹  Ayarlar", lambda: self.show(SETTINGS), width=90).pack(side="right")
            self.connection_form = ConnectionForm(self)
        else:
            self.settings_page()

    def panel(self):
        deck = row(self.content)
        deck.pack(fill="both", expand=True)
        deck.rowconfigure(0, weight=1)
        left, right = card(deck), card(deck)
        deck.columnconfigure(0, weight=4, uniform="deck")
        deck.columnconfigure(1, weight=5, uniform="deck")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        right.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        intro = row(left)
        intro.pack(fill="x", padx=18, pady=(8, 4))
        label(intro, "Ampul görünümü", 19, bold=True).pack(side="left")
        self.preview = Preview(left, round(168 * self._get_window_scaling()))
        self.preview.pack(fill="both", expand=True, padx=2)
        controls = row(left)
        controls.pack(fill="x", padx=12, pady=7)
        caption = row(controls)
        caption.pack(side="left")
        label(caption, self.profile["model"] if self.connected else "Tapo ampul", 17, bold=True).pack(
            anchor="w"
        )
        label(caption, "Güç kontrolü", 12, DIM).pack(anchor="w")
        button(controls, "Kapat", lambda: self.command("off"), width=67).pack(side="right", padx=(5, 0))
        button(controls, "Aç", lambda: self.command("on"), width=58).pack(side="right")

        inside = row(right)
        inside.pack(fill="both", expand=True, padx=12, pady=8)
        label(inside, "Işık ayarları", 19, bold=True).pack(anchor="w")
        line = row(inside)
        line.pack(fill="x", pady=(4, 1))
        label(line, "Parlaklık", 13, DIM, True).pack(side="left")
        self.percent = label(line, "", 17, ACCENT, True)
        self.percent.pack(side="right")
        self.slider = ctk.CTkSlider(
            inside,
            from_=1,
            to=100,
            number_of_steps=99,
            command=self.drag,
            height=18,
            fg_color=LINE,
            progress_color=ACCENT,
            button_color="#e1d7ff",
            button_hover_color="#ffffff",
        )
        self.slider.pack(fill="x")
        steps = row(inside)
        steps.pack(fill="x", pady=(2, 4))
        for n in (10, 25, 50, 75, 100):
            b = button(steps, f"%{n}", lambda value=n: self.brightness(value), width=38)
            b.configure(height=24, font=(FONT, 11))
            b.pack(side="left", expand=True, fill="x", padx=2)
        ctk.CTkFrame(inside, fg_color=LINE, height=1).pack(fill="x", pady=3)
        line = row(inside)
        line.pack(fill="x")
        label(line, "Renk paleti", 13, DIM, True).pack(side="left")
        self.readout = label(line, "", 12, DIM)
        self.readout.pack(side="right")
        self.swatches = []
        palette = row(inside)
        palette.pack(fill="x", pady=(2, 3))
        for i, (name, hue, sat) in enumerate(PRESETS):
            palette.columnconfigure(i % 10, weight=1, uniform="swatches")
            color = hex_color(hue_rgb(hue, sat))
            b = ctk.CTkButton(
                palette,
                text="",
                width=17,
                height=18,
                corner_radius=5,
                fg_color=color,
                hover_color=color,
                border_color=TEXT,
                border_width=0,
                command=lambda h=hue, s=sat, n=name: self.color(h, s, n),
            )
            b.grid(row=i // 10, column=i % 10, sticky="ew", padx=2, pady=2)
            self.swatches.append((b, hue, sat))
        label(inside, "Renk spektrumu", 12, DIM).pack(anchor="w", pady=(0, 5))
        self.picker = Spectrum(inside, self.preview_color, self.color)
        self.picker.pack(fill="both", expand=True)
        self.sync_light()
        self.summary = card(self.content)
        self.summary.pack(fill="x", pady=(7, 0))
        self.timer_summary()

    def sync_light(self):
        if self.hidden or self.page != PANEL:
            return
        self.slider.set(self.level)
        self.percent.configure(text=f"%{self.level}")
        rgb = hue_rgb(self.hue, self.sat)
        self.readout.configure(text=f"{tr(self.color_name)}   ·   {hex_color(rgb).upper()}")
        self.picker.mark(self.hue, self.sat)
        for b, hue, sat in self.swatches:
            b.configure(border_width=2 if (self.hue, self.sat) == (hue, sat) else 0)
        self.preview.refresh((rgb, self.level, self.power is not False))

    def preview_color(self, hue, sat, name):
        self.hue, self.sat, self.color_name = hue, sat, name
        self.sync_light()

    def color(self, hue, sat, name):
        self.preview_color(hue, sat, name)
        self.command("color", hue=hue, sat=sat, name=name)

    def drag(self, value):
        self.level = round(value)
        self.percent.configure(text=f"%{self.level}")
        self.preview.refresh((hue_rgb(self.hue, self.sat), self.level, self.power is not False))
        self.cancel_drag()
        self.brightness_job = self.after(180, lambda: self.brightness(self.level))

    def cancel_drag(self):
        if self.brightness_job:
            self.after_cancel(self.brightness_job)
            self.brightness_job = None

    def brightness(self, value):
        self.cancel_drag()
        self.level = value
        self.sync_light()
        self.command("brightness", value=value)

    def command(self, command, **data):
        self.stop_playback(quiet=True)
        if self.connected:
            if command in ("on", "off") and self.brightness_job:
                self.brightness(self.level)
            self.send_command(command, epoch=self.epoch, **data)
        else:
            if command in ("on", "off"):
                self.power = command == "on"
                self.sync_light()
            self.status("Önizleme etkin. Ayarları ampule uygulamak için cihaz bağlayın.")

    def timer_summary(self):
        for child in self.summary.winfo_children():
            child.destroy()
        line = row(self.summary)
        line.pack(fill="x", padx=12, pady=7)
        self.next_label = label(line, "", 13, DIM, wraplength=360, justify="left")
        self.next_label.pack(side="left", fill="x", expand=True)
        quick = row(line)
        quick.pack(side="right")
        label(quick, "Hızlı kapat", 12, DIM).pack(side="left", padx=(0, 5))
        for n in (15, 30, 60):
            button(quick, f"{n} {tr('dk')}", lambda value=n: self.quick_timer(value), width=52).pack(
                side="left", padx=2
            )
        self.update_next()

    def update_next(self):
        if self.hidden or self.page != PANEL:
            return
        active = (
            [item for item in self.schedule.items if not item.get("paused") and item["kind"] != "manual"]
            if self.schedule
            else []
        )
        if active:
            now = time.time()
            item = min(active, key=lambda t: next_run(t, now))
            due = dt.datetime.fromtimestamp(next_run(item, now))
            action = title(item)
            seconds = max(0, math.ceil(due.timestamp() - now))
            hours, rest = divmod(seconds, 3600)
            remaining = f"{hours:02}:{rest // 60:02}:{rest % 60:02}"
            text = f"{action}   ·   {due:%d.%m %H:%M}   ·   {tr('Kalan')} {remaining}"
        else:
            text = "Etkin zamanlayıcı yok."
        self.next_label.configure(text=tr(text))

    def edit_program(self, item=None, example=False):
        self.edit_source, self.example = item, example
        self.show(EDITOR)

    def save_program(self, item, destination=TIMERS):
        if not self.connected or self.schedule is None:
            if not self.connected:
                self.after_connection = lambda: self.save_program(item, destination)
                self.login()
                self.status("Programı bu ampule kaydetmek için bağlanın.")
                return
            raise ValueError("Bu ampulün zamanlayıcı dosyası okunamadı.")
        items = list(self.schedule.items)
        index = next((i for i, old in enumerate(items) if old["id"] == item["id"]), len(items))
        items[index : index + 1] = [item]
        self.schedule.replace(items)
        self.library_index = index // 4
        self.show(destination)
        self.status("Program kaydedildi.")

    def stop_playback(self, quiet=False):
        self.upcoming.clear()
        if self.player:
            self.player = None
            self.stop_button.pack_forget()
            if not quiet:
                self.status("Akış durduruldu.")

    def play(self, item, scheduled=False):
        if not self.connected:
            self.status("Akışı çalıştırmak için ampulü bağlayın.", True)
            return
        if not scheduled:
            self.stop_playback(quiet=True)
        self.cancel_drag()
        self.player = Playback(item)
        self.stop_button.pack(side="right", before=self.footer, padx=5)
        self.status(f"{self.player.name} {tr('çalışıyor.')}")

    def advance_playback(self):
        player = self.player
        if not player:
            return
        if player.done:
            self.status(f"{player.name} {tr('tamamlandı.')}")
            self.player = None
            self.stop_button.pack_forget()
            if self.upcoming:
                self.play(self.upcoming.pop(0), scheduled=True)
            return
        request = player.next_command()
        if request:
            command, payload = request
            self.send_command(command, epoch=self.epoch, **payload)

    def quick_timer(self, minutes):
        if not self.connected:
            self.after_connection = lambda: self.quick_timer(minutes)
            self.login()
            return
        try:
            self.save_program(countdown(minutes, "off"), PANEL)
        except (ValueError, OSError):
            self.status("Zamanlayıcı kaydedilemedi.", True)

    def remove_timer(self, uid):
        if self.schedule is None:
            return
        try:
            self.schedule.replace([i for i in self.schedule.items if i["id"] != uid])
        except OSError:
            self.status("Zamanlayıcı kaldırılamadı.", True)
            return
        self.show(TIMERS)
        self.status("Zamanlayıcı kaldırıldı.")

    def pause_timer(self, uid):
        if self.schedule is None:
            return
        items = []
        for item in self.schedule.items:
            if item["id"] == uid:
                item = dict(item, paused=not item.get("paused", False))
                if not item["paused"]:
                    item["created"] = time.time()
            items.append(item)
        try:
            self.schedule.replace(items)
        except OSError:
            self.status("Program tercihi kaydedilemedi.", True)
            return
        self.show(TIMERS)

    def choose_language(self, choice):
        code = "en" if choice == "English" else "tr"
        preferences = {**self.preferences, "language": code}
        try:
            self.store.write_json("settings.json", preferences)
        except OSError:
            self.status("Dil kaydedilemedi.", True)
            return
        self.preferences = preferences
        language.current = code
        if self.tray:
            self.tray.update_menu()
        for name, widget in self.nav.items():
            widget.configure(text=tr(name))
        self.stop_button.configure(text=tr("■  Durdur"))
        self.connection_badge()
        self.status("")
        self.show(SETTINGS)

    def settings_page(self):
        bar = row(self.content)
        bar.pack(fill="x", pady=(0, 6))
        label(bar, "Dil", 14, DIM).pack(side="left", padx=6)
        selector = ctk.CTkSegmentedButton(bar, values=["Türkçe", "English"], command=self.choose_language)
        selector.set("English" if language.current == "en" else "Türkçe")
        selector.pack(side="left")
        box = card(self.content)
        box.pack(fill="x")
        inner = row(box)
        inner.pack(fill="x", padx=22, pady=20)
        label(inner, "Cihaz ve oturum", 20, bold=True).pack(anchor="w")
        caption = "Bu bilgisayarda kayıtlı cihaz yok."
        if self.profile:
            caption = f"{self.profile['model']}   ·   {self.profile['ip']}"
        label(inner, caption, 14, DIM).pack(anchor="w", pady=6)
        bar = row(inner)
        bar.pack(fill="x", pady=5)
        button(bar, "Bağlantıyı düzenle" if self.profile else "Cihaz bağla", self.login, True).pack(
            side="left"
        )
        if self.profile or self.store.profile.exists() or self.store.legacy.exists():
            button(bar, "Çıkış yap ve kaydı sil", self.forget, width=145).pack(side="left", padx=8)
        if os.name == "nt":
            box = card(self.content)
            box.pack(fill="x", pady=(14, 0))
            inner = row(box)
            inner.pack(fill="x", padx=22, pady=20)
            self.start_var = tk.BooleanVar(value=self.startup)
            ctk.CTkSwitch(
                inner,
                text=tr("Windows açılışında başlat"),
                variable=self.start_var,
                command=self.toggle_startup,
                font=(FONT, 16, "bold"),
                text_color=TEXT,
                progress_color=ACCENT,
            ).pack(anchor="w")
            label(inner, "Kayıtlı cihaz varsa oturum açıldığında otomatik bağlanır.", 13, DIM).pack(
                anchor="w", pady=(8, 0)
            )

    def toggle_startup(self):
        value = self.start_var.get()
        try:
            set_startup(value)
            self.store.write_json("settings.json", {**self.preferences, "startup": value})
            self.preferences["startup"] = value
        except OSError:
            self.start_var.set(self.startup)
            self.status("Başlangıç tercihi kaydedilemedi.", True)
            return
        self.startup = value
        self.status("Başlangıç tercihi kaydedildi.")

    def login(self):
        self.show(LOGIN)

    def connect(self, profile, remember, manual=False):
        self.stop_playback(quiet=True)
        self.cancel_drag()
        self.epoch += 1
        self.connecting, self.connected = True, False
        self.retry_at = 0
        self.schedule = None
        self.pending = profile, remember, manual
        self.send_command("connect", epoch=self.epoch, profile=profile)
        self.connection_badge()
        self.status("Ampule bağlanılıyor…")

    def forget(self):
        self.stop_playback(quiet=True)
        try:
            self.store.forget()
        except Exception:
            self.status("Kayıtlı oturum silinemedi.", True)
            return
        self.epoch += 1
        self.cancel_drag()
        self.send_command("disconnect", epoch=self.epoch)
        self.connected = self.connecting = self.remembered = False
        self.pending = self.profile = self.schedule = None
        self.after_connection = None
        self.retry_at = 0
        self.reset_light()
        self.connection_badge()
        self.show(SETTINGS)
        self.status("Kayıtlı giriş silindi ve oturum kapatıldı.")

    def handle(self, command, ok, data):
        if command == "connect":
            profile, remember, manual = self.pending
            self.pending = None
            self.connecting = False
            self.connected = ok
            self.connection_badge()
            if not ok:
                self.status(data["message"], True)
                if self.connection_form is not None:
                    self.connection_form.busy(False)
                    self.connection_form.error.configure(text=tr(data["message"]))
                if not manual and not data["auth"]:
                    self.retry_at = time.monotonic() + 30
                if self.page not in (LOGIN, EDITOR):
                    self.show(self.page)
                return
            followup = self.after_connection
            self.after_connection = None
            self.profile = profile
            self.remembered = remember
            self.status("Bağlantı kuruldu. Gösterge, panelden gönderilen komutları izler.")
            if manual:
                try:
                    if remember:
                        self.store.save(profile)
                    else:
                        self.store.forget()
                except Exception:
                    self.status(
                        "Bağlandı ancak giriş kaydı güncellenemedi. Sistem anahtarlığını kontrol edin.", True
                    )
            self.reset_light()
            try:
                self.schedule = Schedule(self.store, device_key(profile))
            except (OSError, ValueError, KeyError, TypeError):
                self.status("Zamanlayıcı dosyası okunamadı.", True)
            if self.page != EDITOR:
                self.show(PANEL if self.page == LOGIN else self.page)
            if followup and self.schedule is not None:
                followup()
        elif command == "disconnect":
            return
        elif not ok:
            self.stop_playback(quiet=True)
            self.connected = False
            self.epoch += 1
            self.cancel_drag()
            self.schedule = None
            self.retry_at = 0 if data["auth"] else time.monotonic() + 30
            self.reset_light()
            self.connection_badge()
            if self.page != EDITOR:
                self.show(self.page)
            self.status(data["message"], True)
        else:
            token = data.get("playback")
            if token and (not self.player or self.player.token != token):
                return
            if token:
                self.player.acknowledge(command, data)
            if command == "frame":
                self.hue, self.sat, self.level = data["hue"], data["sat"], data["level"]
                self.power, self.color_name = True, "Akış"
                message = self.player.name
            elif command in ("on", "off"):
                self.power = command == "on"
                message = "Işık açıldı." if self.power else "Işık kapatıldı."
            elif command == "brightness":
                message = f"{tr('Parlaklık')} %{data['value']} {tr('olarak uygulandı.')}"
            else:
                message = f"{tr(data['name'])} {tr('rengi uygulandı.')}"
            self.sync_light()
            self.status(
                f"{self.player.name}   ·   {tr('Adım')} {self.player.index + 1}" if token else message
            )

    def tick(self):
        now = time.time()
        if self.retry_at and time.monotonic() >= self.retry_at and self.profile and not self.connection_form:
            self.connect(self.profile, self.remembered)
        if self.connected and self.schedule:
            try:
                actions, missed = self.schedule.take_due(now)
            except (ValueError, OSError):
                self.status("Zamanlayıcı kaydı güncellenemedi.", True)
                return
            if missed:
                self.status("Süresi geçmiş geri sayım kaldırıldı.")
            if actions:
                self.stop_playback(quiet=True)
                self.upcoming.extend(actions[1:])
                self.play(actions[0], scheduled=True)
            if (actions or missed) and self.page in (TIMERS, PANEL):
                self.show(self.page)
        self.update_next()

    def poll(self):
        self.poll_job = None
        while True:
            try:
                epoch, command, ok, data = self.worker.results.get_nowait()
            except queue.Empty:
                break
            self.pending_commands = max(0, self.pending_commands - 1)
            if epoch == self.epoch:
                self.handle(command, ok, data)
        if self.hidden or time.monotonic() - self.last_tick >= 1:
            self.last_tick = time.monotonic()
            self.tick()
        self.advance_playback()
        if not self.hidden or self.pending_commands:
            self.wake(80)
            return
        now = time.monotonic()
        delays = []
        if self.player:
            player = self.player
            if not player.done and player.start is not None and player.steps[player.index]["type"] == "wait":
                delays.append(player.start + player.steps[player.index]["seconds"] - now)
            else:
                delays.append(max(0, player.next_frame - now))
        if self.retry_at and self.profile and not self.connection_form:
            delays.append(self.retry_at - now)
        if self.connected and self.schedule:
            wall = time.time()
            for item in self.schedule.items:
                if item["kind"] != "manual" and not item.get("paused"):
                    delays.append(min(60, next_run(item, wall) - wall))
        if delays:
            self.wake(max(1, math.ceil(min(delays) * 1000)))

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.cancel_drag()
        if self.poll_job is not None:
            self.after_cancel(self.poll_job)
        if self.tray:
            self.tray.stop()
        self.worker.send("stop")
        self.destroy()


def main():
    store = LocalStore()
    lock = InstanceLock(store.directory)
    if not lock.acquire():
        return
    try:
        app = TapoDesktopApp(store)
        app.mainloop()
    finally:
        lock.file.close()


if __name__ == "__main__":
    main()
