import tkinter as tk

import customtkinter as ctk

from .language import tr
from .local_store import validate_profile
from .widgets import (
    ACCENT,
    DIM,
    ERROR,
    FONT,
    ROOT,
    TEXT,
    button,
    entry,
    label,
    row,
    segments,
)


class ConnectionForm:
    def __init__(self, app):
        self.app = app
        self.body = ctk.CTkFrame(app.content, fg_color=ROOT)
        self.body.pack(anchor="center")
        profile = app.profile or {}
        self.model = segments(self.body, ["L535E", "L530"])
        self.model.set(profile.get("model", "L535E"))
        self.model.pack(fill="x")
        self.field("Tapo e-posta adresi")
        self.email = entry(self.body)
        self.email.pack(fill="x")
        self.field("Parola")
        line = row(self.body)
        line.pack(fill="x")
        self.password = entry(line, show="•")
        self.password.pack(side="left", fill="x", expand=True)
        self.reveal = button(line, "Göster", self.toggle, width=64)
        self.reveal.pack(side="right", padx=(6, 0))
        self.field("Ampulün yerel IP adresi")
        self.ip = entry(self.body)
        self.ip.pack(fill="x")
        for widget, key in ((self.email, "email"), (self.password, "password"), (self.ip, "ip")):
            widget.insert(0, profile.get(key, ""))
        label(
            self.body,
            "IP adresini Tapo uygulamasında Cihaz Bilgisi ekranında bulabilirsiniz.",
            12,
            DIM,
            wraplength=340,
            justify="left",
        ).pack(anchor="w", pady=(3, 6))
        self.remember = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            self.body,
            text=tr("Bu bilgisayarda hatırla ve otomatik bağlan"),
            variable=self.remember,
            fg_color=ACCENT,
            checkmark_color=ROOT,
            font=(FONT, 13),
            text_color=TEXT,
        ).pack(anchor="w")
        self.submit_button = button(self.body, "Bağlan", self.submit, True)
        self.submit_button.pack(fill="x", pady=(6, 1))
        self.error = label(self.body, "", 12, ERROR, wraplength=340, justify="left")
        self.error.pack(fill="x")
        self.password.bind("<Return>", lambda event: self.submit())
        self.ip.bind("<Return>", lambda event: self.submit())
        if app.connecting:
            self.busy(True)
        self.email.focus_set()

    def field(self, caption):
        label(self.body, caption, 12, DIM, True).pack(anchor="w", pady=(3, 1))

    def toggle(self):
        hidden = bool(self.password.cget("show"))
        self.password.configure(show="" if hidden else "•")
        self.reveal.configure(text=tr("Gizle" if hidden else "Göster"))

    def busy(self, value):
        self.submit_button.configure(
            state="disabled" if value else "normal", text=tr("Bağlanıyor…" if value else "Bağlan")
        )

    def submit(self):
        if self.app.connecting:
            return
        try:
            data = validate_profile(
                {
                    "email": self.email.get().strip(),
                    "password": self.password.get(),
                    "ip": self.ip.get().strip(),
                    "model": self.model.get(),
                }
            )
        except ValueError:
            self.error.configure(text=tr("E-posta, parola ve geçerli bir yerel IPv4 adresi girin."))
            return
        self.error.configure(text="")
        self.busy(True)
        self.app.connect(data, self.remember.get(), manual=True)
