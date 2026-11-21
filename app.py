"""
Tapo Light Controller — Desktop Studio for TP-Link Tapo L535E & L530
--------------------------------------------------------------------
Standalone modern dark-mode desktop controller over Local Area Network (LAN).
- Supports Tapo L535E and L530 smart color bulbs
- Safe direct-command execution (avoids L535E firmware serde deserialization bugs)
- Interactive 2D dynamic bulb preview, precision brightness, 20 unique color presets,
  and a full-width rectangular 2D HSV custom color spectrum picker
"""

from __future__ import annotations

import asyncio
import base64
import colorsys
import gc
import ipaddress
import json
import os
import queue
import socket
import threading
import time
import tkinter as tk
from pathlib import Path
from typing import Any, Callable, Optional

import customtkinter as ctk

# ==============================================================================
# SABİTLER & RENK PALETİ (20 BENZERSİZ RENK)
# ==============================================================================
APP_TITLE = "Tapo Light Controller"
WINDOW_WIDTH = 520
WINDOW_HEIGHT = 700

BG_ROOT = "#070a10"
BG_CARD = "#0f1521"
BG_INNER = "#0a0f18"
BORDER_DIM = "#1b263b"
BORDER_ACCENT = "#283956"
TEXT_MAIN = "#e6edf3"
TEXT_DIM = "#8392a8"
NEON_GREEN = "#00ff9d"
NEON_CYAN = "#00e5ff"
NEON_RED = "#ff2a5f"

# 20 birbirinden belirgin şekilde ayrışan benzersiz renk (Hue 0-360, Sat 1-100)
COLOR_PRESETS: list[tuple[str, str, int, int]] = [
    ("Kırmızı", "#ff0000", 0, 100),
    ("Somon", "#ff886b", 12, 58),
    ("Turuncu", "#ff6e00", 26, 100),
    ("Altın", "#ffb200", 42, 100),
    ("Sarı", "#fff600", 58, 100),
    ("Limon", "#a8ff14", 82, 92),
    ("Yeşil", "#00ff00", 120, 100),
    ("Mint", "#66ffbf", 155, 60),
    ("Turkuaz", "#00ffff", 180, 100),
    ("Buz Mavisi", "#72d4ff", 198, 55),
    ("Gök Mavisi", "#0c7dff", 212, 95),
    ("Lacivert", "#0008ff", 238, 100),
    ("Çivit", "#5d00ff", 262, 100),
    ("Mor", "#a100ff", 278, 100),
    ("Lavanta", "#cd93ff", 272, 42),
    ("Macenta", "#ff00ff", 300, 100),
    ("Fuşya", "#ff0c8d", 328, 95),
    ("Pudra Pembe", "#ff93be", 336, 42),
    ("Krem", "#ffe2b2", 38, 30),
    ("Beyaz", "#eff7ff", 210, 6),
]


def hsv_to_hex(hue: int, sat: int) -> str:
    """Hue (0-360) ve Saturation (0-100) değerlerini #RRGGBB hex rengine çevirir."""
    h = max(0, min(360, hue)) / 360.0
    s = max(0, min(100, sat)) / 100.0
    r, g, b = colorsys.hsv_to_rgb(h, s, 1.0)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    """İki hex rengi belirtilen opaklık oranıyla harmanlar (Tkinter transparanlık simülasyonu)."""
    a = max(0.0, min(1.0, alpha))
    fr, fg, fb = hex_to_rgb(fg_hex)
    br, bg, bb = hex_to_rgb(bg_hex)
    r = int(fr * a + br * (1.0 - a))
    g = int(fg * a + bg * (1.0 - a))
    b = int(fb * a + bb * (1.0 - a))
    return f"#{r:02x}{g:02x}{b:02x}"


# ==============================================================================
# YEREL PROFİL YÖNETİMİ (KULLANICI HOME DİZİNİNDE — PROJE KLASÖRÜNE YAZMAZ)
# ==============================================================================
class LocalProfileStore:
    """
    'Bilgileri Hatırla' işaretlenirse oturum profilini proje klasörü DIŞINDA
    kullanıcının kendi işletim sistemi profil klasöründe (~/.tapo_light_controller) saklar.
    """

    def __init__(self) -> None:
        self.dir_path = Path.home() / ".tapo_light_controller"
        self.file_path = self.dir_path / "profile.dat"

    def _machine_key(self) -> bytes:
        seed = f"{socket.gethostname()}::{Path.home()}::tapo-local-v1".encode("utf-8")
        return seed

    def _xor(self, data: bytes) -> bytes:
        key = self._machine_key()
        return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))

    def save(self, email: str, password: str, ip: str, model: str) -> None:
        self.dir_path.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"email": email, "password": password, "ip": ip, "model": model},
            ensure_ascii=False,
        ).encode("utf-8")
        encoded = base64.b64encode(self._xor(payload))
        self.file_path.write_bytes(encoded)
        try:
            os.chmod(self.file_path, 0o600)
        except OSError:
            pass

    def load(self) -> Optional[dict[str, str]]:
        if not self.file_path.exists():
            return None
        try:
            raw = base64.b64decode(self.file_path.read_bytes())
            data = json.loads(self._xor(raw).decode("utf-8"))
            if isinstance(data, dict) and {"email", "password", "ip", "model"}.issubset(data.keys()):
                return {
                    "email": str(data["email"]),
                    "password": str(data["password"]),
                    "ip": str(data["ip"]),
                    "model": str(data["model"]),
                }
        except Exception:
            return None
        return None

    def clear(self) -> None:
        try:
            if self.file_path.exists():
                self.file_path.unlink()
        except OSError:
            pass


# ==============================================================================
# ASENKRON TAPO ARKA PLAN İŞÇİSİ (DONMAYAN UI + SERDE-SAFE L535E/L530)
# ==============================================================================
class TapoAsyncWorker(threading.Thread):
    """
    Tüm Tapo LAN ağ çağrılarını ayrı bir asyncio olay döngüsünde çalıştırır.
    KRİTİK: L535E firmware uyumluluğu için cihaz durum sorgusu yapılmaz;
    yalnızca doğrudan kontrol komutları yürütülür.
    """

    def __init__(self, on_result: Callable[[str, bool, str, dict[str, Any]], None]) -> None:
        super().__init__(daemon=True)
        self._queue: queue.Queue[Optional[tuple[str, dict[str, Any]]]] = queue.Queue()
        self._on_result = on_result
        self._device: Any = None
        self._creds: Optional[tuple[str, str, str, str]] = None  # (email, pwd, ip, model)
        self._stop_event = threading.Event()

    def enqueue(self, cmd: str, payload: Optional[dict[str, Any]] = None) -> None:
        self._queue.put((cmd, payload or {}))

    def shutdown(self) -> None:
        self._stop_event.set()
        self._queue.put(None)

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._worker_loop(loop))
        finally:
            loop.close()

    async def _connect_device(self, email: str, password: str, ip: str, model: str) -> Any:
        from tapo import ApiClient

        client = ApiClient(email, password, timeout_s=6)
        if model == "L530":
            return await client.l530(ip)
        # Varsayılan L535E (destekleyen sürümde l535, fallback l530)
        if hasattr(client, "l535"):
            try:
                return await client.l535(ip)
            except Exception:
                return await client.l530(ip)
        return await client.l530(ip)

    async def _ensure_connected(self) -> Any:
        if self._device is not None:
            return self._device
        if self._creds is None:
            raise RuntimeError("Aktif oturum bulunamadı.")
        email, password, ip, model = self._creds
        self._device = await self._connect_device(email, password, ip, model)
        return self._device

    def _friendly_error(self, exc: Exception) -> str:
        msg = str(exc)
        low = msg.lower()
        if "invalidcredentials" in low or "invalid credentials" in low or "1003" in low or "1004" in low:
            return "E-posta veya şifre hatalı (Tapo kimlik doğrulama reddedildi)."
        if "connecterror" in low or "timed out" in low or "timeout" in low or "10060" in low or "10061" in low:
            return "Ampule ulaşılamadı. IP adresini, aynı Wi-Fi ağında olduğunuzu ve Üçüncü Taraf Uyumluluğunu kontrol edin."
        if "modulenotfounderror" in low or "no module named" in low:
            return "'tapo' kütüphanesi kurulu değil (pip install tapo)."
        return f"Bağlantı hatası: {type(exc).__name__}"

    async def _worker_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        while not self._stop_event.is_set():
            item = await loop.run_in_executor(None, self._queue.get)
            if item is None:
                self._queue.task_done()
                break

            cmd, payload = item

            # Hızlı slider / spektrum sürüklemelerinde kuyruktaki eski benzer komutları atla
            if cmd in ("brightness", "color"):
                while True:
                    try:
                        nxt = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if nxt is None:
                        self._queue.task_done()
                        self._stop_event.set()
                        break
                    if nxt[0] == cmd:
                        self._queue.task_done()
                        payload = nxt[1]
                    else:
                        self._queue.put(nxt)
                        break

            t0 = time.perf_counter()
            try:
                if cmd == "connect":
                    email = payload["email"]
                    password = payload["password"]
                    ip = payload["ip"]
                    model = payload["model"]
                    self._device = await self._connect_device(email, password, ip, model)
                    self._creds = (email, password, ip, model)
                    ms = int((time.perf_counter() - t0) * 1000)
                    self._on_result("connect", True, f"{model} bağlantısı kuruldu ({ms} ms)", {"ip": ip, "model": model})

                elif cmd == "disconnect":
                    self._device = None
                    self._creds = None
                    gc.collect()
                    self._on_result("disconnect", True, "Oturum kapatıldı.", {})

                elif cmd == "on":
                    dev = await self._ensure_connected()
                    await dev.on()
                    ms = int((time.perf_counter() - t0) * 1000)
                    self._on_result("on", True, f"Ampul açıldı ({ms} ms)", {})

                elif cmd == "off":
                    dev = await self._ensure_connected()
                    await dev.off()
                    ms = int((time.perf_counter() - t0) * 1000)
                    self._on_result("off", True, f"Ampul kapatıldı ({ms} ms)", {})

                elif cmd == "brightness":
                    val = max(1, min(100, int(payload["value"])))
                    dev = await self._ensure_connected()
                    await dev.set_brightness(val)
                    ms = int((time.perf_counter() - t0) * 1000)
                    self._on_result("brightness", True, f"Parlaklık %{val} ({ms} ms)", {"value": val})

                elif cmd == "color":
                    hue = max(0, min(360, int(payload["hue"])))
                    sat = max(1, min(100, int(payload["sat"])))
                    label = str(payload.get("label", f"H:{hue}° S:{sat}%"))
                    dev = await self._ensure_connected()
                    await dev.set_hue_saturation(hue, sat)
                    ms = int((time.perf_counter() - t0) * 1000)
                    self._on_result(
                        "color",
                        True,
                        f"{label} uygulandı ({ms} ms)",
                        {"hue": hue, "sat": sat, "label": label, "hex": hsv_to_hex(hue, sat)},
                    )
            except Exception as exc:
                self._device = None
                self._on_result(cmd, False, self._friendly_error(exc), payload)
            finally:
                self._queue.task_done()


# ==============================================================================
# ÖZEL WİDGET 1: DİNAMİK 2D AMPUL KANVASI
# ==============================================================================
class DynamicBulbCanvas(tk.Canvas):
    """Mevcut güç, renk ve parlaklık durumunu canlı parıltıyla gösteren 2D Tapo A60 ampul çizimi."""

    def __init__(self, master: Any, width: int = 122, height: int = 128, bg: str = BG_CARD) -> None:
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0, bd=0)
        self._bg = bg
        self._canvas_w = width
        self._canvas_h = height
        self.render_state(power=False, color_hex="#ffd49e", brightness=100)

    def render_state(self, power: bool, color_hex: str, brightness: int) -> None:
        self.delete("all")
        cx = self._canvas_w // 2
        cy = 50
        b_norm = max(0.05, min(1.0, brightness / 100.0))

        # 1. Dinamik Radial Işık Halesi (Glow Rings)
        if power:
            max_r = int(34 + b_norm * 22)
            steps = 8
            for i in range(steps, 0, -1):
                r = int(24 + (max_r - 24) * (i / steps))
                alpha = (0.34 * b_norm) * ((steps - i + 1) / steps) ** 1.7
                glow_col = blend_hex(color_hex, self._bg, alpha)
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=glow_col, outline="")

        # 2. A60 Cam Kubbe
        dome_fill = blend_hex(color_hex, "#1a2232", 0.35 + 0.65 * b_norm) if power else "#18202e"
        dome_outline = color_hex if power else "#31415c"
        # Kubbe gövdesi (üst oval + alt boyun poligonu)
        self.create_polygon(
            cx - 24, cy + 16,
            cx + 24, cy + 16,
            cx + 15, cy + 38,
            cx - 15, cy + 38,
            fill=dome_fill,
            outline="",
        )
        self.create_oval(cx - 28, cy - 28, cx + 28, cy + 28, fill=dome_fill, outline=dome_outline, width=1.8)
        # Boyun kenar çizgileri
        self.create_line(cx - 23, cy + 17, cx - 15, cy + 38, fill=dome_outline, width=1.6)
        self.create_line(cx + 23, cy + 17, cx + 15, cy + 38, fill=dome_outline, width=1.6)

        # 3. İç LED Parlak Çekirdek
        if power:
            core_col = blend_hex("#ffffff", color_hex, 0.35 + 0.5 * b_norm)
            self.create_oval(cx - 12, cy - 13, cx + 12, cy + 13, fill=core_col, outline="")
        else:
            self.create_oval(cx - 10, cy - 10, cx + 10, cy + 12, fill="#222d40", outline="")

        # 4. Cam Yansıma Parlaması
        self.create_arc(
            cx - 21, cy - 21, cx + 15, cy + 15,
            start=112, extent=48, style=tk.ARC,
            outline="#ffffff" if power else "#4d6080", width=2.2,
        )

        # 5. Soğutucu Yaka & E27 Vidalı Metal Duy
        y0 = cy + 37
        self.create_rectangle(cx - 16, y0, cx + 16, y0 + 8, fill="#1d2738", outline="#384966", width=1)
        for idx, inset in enumerate((14, 13, 12)):
            ry = y0 + 9 + idx * 6
            self.create_rectangle(cx - inset, ry, cx + inset, ry + 4, fill="#586a85", outline="#283447", width=1)
        self.create_polygon(
            cx - 10, y0 + 27,
            cx + 10, y0 + 27,
            cx + 6, y0 + 34,
            cx - 6, y0 + 34,
            fill="#1a2230",
            outline="#384966",
        )
        self.create_oval(cx - 4, y0 + 32, cx + 4, y0 + 36, fill="#9bb0cc", outline="")


# ==============================================================================
# ÖZEL WİDGET 2: UZUN DİKDÖRTGEN 2D HSV RENK SPEKTRUM PANELİ
# ==============================================================================
class RectangularColorPicker(tk.Canvas):
    """
    Yatay eksende tam 0°-360° Hue gökkuşağı, dikey eksende %100 -> %5 doygunluk sunan
    uzun dikdörtgen dokunmatik/sürüklemeli özel renk seçici.
    """

    def __init__(
        self,
        master: Any,
        width: int,
        height: int,
        on_preview: Callable[[int, int, str], None],
        on_commit: Callable[[int, int, str], None],
    ) -> None:
        super().__init__(
            master,
            width=width,
            height=height,
            bg=BG_INNER,
            highlightthickness=1,
            highlightbackground=BORDER_ACCENT,
            cursor="crosshair",
            bd=0,
        )
        self._canvas_w = width
        self._canvas_h = height
        self._on_preview = on_preview
        self._on_commit = on_commit
        self._last_live_send = 0.0
        self._hue = 180
        self._sat = 100

        self._spectrum_img = self._build_spectrum_image(width, height)
        self.create_image(0, 0, anchor="nw", image=self._spectrum_img)

        self._cursor_outer = self.create_oval(0, 0, 0, 0, outline="#000000", width=3)
        self._cursor_inner = self.create_oval(0, 0, 0, 0, outline="#ffffff", width=2)
        self.set_hue_sat(180, 100)

        self.bind("<Button-1>", self._handle_press)
        self.bind("<B1-Motion>", self._handle_drag)
        self.bind("<ButtonRelease-1>", self._handle_release)

    @staticmethod
    def _build_spectrum_image(w: int, h: int) -> tk.PhotoImage:
        buf = bytearray()
        w_div = max(1, w - 1)
        h_div = max(1, h - 1)
        for y in range(h):
            sat = 1.0 - (y / h_div) * 0.94
            for x in range(w):
                r, g, b = colorsys.hsv_to_rgb(x / w_div, sat, 1.0)
                buf.extend((int(r * 255), int(g * 255), int(b * 255)))
        ppm = f"P6 {w} {h} 255\n".encode("ascii") + bytes(buf)
        return tk.PhotoImage(data=ppm, format="PPM")

    def _xy_to_hs(self, x: int, y: int) -> tuple[int, int]:
        cx = max(0, min(self._canvas_w - 1, x))
        cy = max(0, min(self._canvas_h - 1, y))
        hue = int(round((cx / max(1, self._canvas_w - 1)) * 360))
        sat = max(1, int(round((1.0 - (cy / max(1, self._canvas_h - 1)) * 0.94) * 100)))
        return hue, sat

    def set_hue_sat(self, hue: int, sat: int) -> None:
        self._hue = max(0, min(360, hue))
        self._sat = max(1, min(100, sat))
        x = int((self._hue / 360.0) * (self._canvas_w - 1))
        y = int(((100 - self._sat) / 94.0) * (self._canvas_h - 1))
        y = max(3, min(self._canvas_h - 4, y))
        x = max(3, min(self._canvas_w - 4, x))
        r = 6
        self.coords(self._cursor_outer, x - r - 1, y - r - 1, x + r + 1, y + r + 1)
        self.coords(self._cursor_inner, x - r, y - r, x + r, y + r)

    def _handle_press(self, event: tk.Event) -> None:
        hue, sat = self._xy_to_hs(event.x, event.y)
        self.set_hue_sat(hue, sat)
        hex_c = hsv_to_hex(hue, sat)
        self._on_preview(hue, sat, hex_c)

    def _handle_drag(self, event: tk.Event) -> None:
        hue, sat = self._xy_to_hs(event.x, event.y)
        self.set_hue_sat(hue, sat)
        hex_c = hsv_to_hex(hue, sat)
        self._on_preview(hue, sat, hex_c)
        now = time.monotonic()
        if now - self._last_live_send >= 0.16:
            self._last_live_send = now
            self._on_commit(hue, sat, hex_c)

    def _handle_release(self, event: tk.Event) -> None:
        hue, sat = self._xy_to_hs(event.x, event.y)
        self.set_hue_sat(hue, sat)
        hex_c = hsv_to_hex(hue, sat)
        self._on_preview(hue, sat, hex_c)
        self._on_commit(hue, sat, hex_c)


# ==============================================================================
# ANA MASAÜSTÜ UYGULAMASI
# ==============================================================================
class TapoDesktopApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title(APP_TITLE)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.resizable(False, False)
        self.configure(fg_color=BG_ROOT)

        self.profile_store = LocalProfileStore()
        self._result_queue: queue.Queue[tuple[str, bool, str, dict[str, Any]]] = queue.Queue()
        self._closing = False
        self.worker = TapoAsyncWorker(self._on_worker_result_threadsafe)
        self.worker.start()

        # Canlı ampul durumu (durum sorgusu çağrılmadan komutlardan izlenir)
        self.state_data: dict[str, Any] = {
            "power": True,
            "hue": 180,
            "sat": 100,
            "hex": "#00ffff",
            "brightness": 100,
            "label": "Bağlandı",
            "model": "L535E",
            "ip": "",
        }
        self._pending_login: Optional[tuple[str, str, str, str, bool]] = None
        self._bright_debounce_id: Optional[str] = None
        self._show_password = False

        self.login_frame: Optional[ctk.CTkFrame] = None
        self.control_frame: Optional[ctk.CTkFrame] = None

        self._build_login_view()
        self._load_saved_profile()
        self.after(25, self._poll_results)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # --------------------------------------------------------------------------
    # EKRAN 1: GİRİŞ VE KURULUM REHBERİ
    # --------------------------------------------------------------------------
    def _build_login_view(self) -> None:
        if self.control_frame is not None:
            self.control_frame.destroy()
            self.control_frame = None

        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=20, pady=12)
        self.login_frame = frame

        # Başlık
        ctk.CTkLabel(
            frame,
            text="TAPO LIGHT CONTROLLER",
            font=("Consolas", 18, "bold"),
            text_color=NEON_GREEN,
        ).pack(anchor="w")
        ctk.CTkLabel(
            frame,
            text="TP-Link Tapo L535E & L530 Yerel Ağ (LAN) Kontrol Paneli",
            font=("Segoe UI", 10.5),
            text_color=TEXT_DIM,
        ).pack(anchor="w", pady=(1, 10))

        # Giriş Form Kartı
        card = ctk.CTkFrame(frame, fg_color=BG_CARD, border_color=BORDER_DIM, border_width=1, corner_radius=12)
        card.pack(fill="x", pady=(0, 10))

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=11)

        # Model Seçimi
        ctk.CTkLabel(inner, text="AMPUL MODELİ", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(anchor="w")
        self.model_selector = ctk.CTkSegmentedButton(
            inner,
            values=["L535E", "L530"],
            selected_color="#0e3a2b",
            selected_hover_color="#14523d",
            unselected_color=BG_INNER,
            unselected_hover_color="#172030",
            text_color=NEON_GREEN,
            font=("Consolas", 11, "bold"),
            height=30,
        )
        self.model_selector.set("L535E")
        self.model_selector.pack(fill="x", pady=(3, 7))

        # E-posta
        ctk.CTkLabel(inner, text="TAPO HESAP E-POSTA", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(anchor="w")
        self.email_entry = ctk.CTkEntry(
            inner,
            placeholder_text="ornek@email.com",
            fg_color=BG_INNER,
            border_color=BORDER_ACCENT,
            text_color=TEXT_MAIN,
            font=("Consolas", 11),
            height=32,
        )
        self.email_entry.pack(fill="x", pady=(3, 7))

        # Şifre + Göster/Gizle
        ctk.CTkLabel(inner, text="TAPO HESAP ŞİFRESİ", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(anchor="w")
        pwd_row = ctk.CTkFrame(inner, fg_color="transparent")
        pwd_row.pack(fill="x", pady=(3, 7))
        self.password_entry = ctk.CTkEntry(
            pwd_row,
            placeholder_text="••••••••",
            show="•",
            fg_color=BG_INNER,
            border_color=BORDER_ACCENT,
            text_color=TEXT_MAIN,
            font=("Consolas", 11),
            height=32,
        )
        self.password_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.pwd_toggle_btn = ctk.CTkButton(
            pwd_row,
            text="Göster",
            width=64,
            height=32,
            fg_color=BG_INNER,
            hover_color="#182234",
            border_color=BORDER_ACCENT,
            border_width=1,
            text_color=TEXT_DIM,
            font=("Consolas", 10, "bold"),
            command=self._toggle_password_visibility,
        )
        self.pwd_toggle_btn.pack(side="right")

        # IP Adresi
        ctk.CTkLabel(inner, text="AMPUL YEREL IP ADRESİ (LAN)", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(anchor="w")
        self.ip_entry = ctk.CTkEntry(
            inner,
            placeholder_text="192.168.1.50",
            fg_color=BG_INNER,
            border_color=BORDER_ACCENT,
            text_color=TEXT_MAIN,
            font=("Consolas", 11),
            height=32,
        )
        self.ip_entry.pack(fill="x", pady=(3, 7))

        # Beni Hatırla
        remember_row = ctk.CTkFrame(inner, fg_color="transparent")
        remember_row.pack(fill="x", pady=(1, 9))
        self.remember_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            remember_row,
            text="Bilgileri bu bilgisayarda hatırla",
            variable=self.remember_var,
            font=("Segoe UI", 10.5),
            text_color=TEXT_DIM,
            fg_color=NEON_CYAN,
            hover_color="#33ecff",
            border_color=BORDER_ACCENT,
            checkbox_width=17,
            checkbox_height=17,
        ).pack(side="left")

        ctk.CTkButton(
            remember_row,
            text="Kaydı Sil",
            width=64,
            height=22,
            fg_color="transparent",
            hover_color="#1a2233",
            text_color=TEXT_DIM,
            font=("Consolas", 10),
            command=self._clear_saved_profile,
        ).pack(side="right")

        # Bağlan Butonu
        self.login_btn = ctk.CTkButton(
            inner,
            text="⚡ AMPULE BAĞLAN",
            height=36,
            corner_radius=8,
            fg_color="#0c2b20",
            hover_color="#124231",
            border_color=NEON_GREEN,
            border_width=1.5,
            text_color=NEON_GREEN,
            font=("Consolas", 12, "bold"),
            command=self._on_login_click,
        )
        self.login_btn.pack(fill="x")

        self.login_status_label = ctk.CTkLabel(
            inner,
            text="",
            font=("Segoe UI", 10),
            text_color=NEON_RED,
            wraplength=415,
            justify="left",
        )
        self.login_status_label.pack(anchor="w", pady=(5, 0))

        # Kurulum & IP Bulma Rehberi Kartı
        guide = ctk.CTkFrame(frame, fg_color=BG_CARD, border_color=BORDER_DIM, border_width=1, corner_radius=12)
        guide.pack(fill="both", expand=True)

        g_inner = ctk.CTkFrame(guide, fg_color="transparent")
        g_inner.pack(fill="both", expand=True, padx=14, pady=10)

        ctk.CTkLabel(
            g_inner,
            text="ℹ KURULUM & IP ADRESİ NASIL BULUNUR?",
            font=("Consolas", 10, "bold"),
            text_color=NEON_CYAN,
        ).pack(anchor="w", pady=(0, 4))

        guide_text = (
            "1. Aynı Wi-Fi: Bilgisayarınız ve ampul aynı Wi-Fi ağında olmalıdır.\n"
            "2. Üçüncü Taraf Uyumluluğu (Gerekli):\n"
            "   Tapo Uygulaması → Ben → Üçüncü Taraf Hizmetleri →\n"
            "   'Üçüncü Taraf Uyumluluğu' seçeneğini AÇIK yapın.\n"
            "3. Ampul IP Adresi Nasıl Bulunur?\n"
            "   Tapo Uygulaması → Ampulünüz → Sağ üst Ayarlar (⚙) →\n"
            "   Cihaz Bilgisi (Device Info) → IP Adresi satırını girin.\n"
            "4. Gizlilik: Bilgileriniz yalnızca yerel ağda kullanılır; dışa gönderilmez."
        )
        ctk.CTkLabel(
            g_inner,
            text=guide_text,
            font=("Segoe UI", 10),
            text_color=TEXT_DIM,
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True)

        self.bind("<Return>", lambda _e: self._on_login_click() if self.login_frame else None)

    def _toggle_password_visibility(self) -> None:
        self._show_password = not self._show_password
        self.password_entry.configure(show="" if self._show_password else "•")
        self.pwd_toggle_btn.configure(text="Gizle" if self._show_password else "Göster")

    def _load_saved_profile(self) -> None:
        saved = self.profile_store.load()
        if not saved:
            return
        self.email_entry.delete(0, "end")
        self.email_entry.insert(0, saved["email"])
        self.password_entry.delete(0, "end")
        self.password_entry.insert(0, saved["password"])
        self.ip_entry.delete(0, "end")
        self.ip_entry.insert(0, saved["ip"])
        if saved["model"] in ("L535E", "L530"):
            self.model_selector.set(saved["model"])
        self.remember_var.set(True)

    def _clear_saved_profile(self) -> None:
        self.profile_store.clear()
        self.email_entry.delete(0, "end")
        self.password_entry.delete(0, "end")
        self.ip_entry.delete(0, "end")
        self.remember_var.set(False)
        self.login_status_label.configure(text="Kayıtlı yerel profil temizlendi.", text_color=NEON_CYAN)

    def _on_login_click(self) -> None:
        email = self.email_entry.get().strip()
        password = self.password_entry.get()
        ip = self.ip_entry.get().strip()
        model = self.model_selector.get()
        remember = self.remember_var.get()

        if not email or "@" not in email:
            self.login_status_label.configure(text="Lütfen geçerli bir Tapo e-posta adresi girin.", text_color=NEON_RED)
            return
        if not password:
            self.login_status_label.configure(text="Lütfen Tapo hesap şifrenizi girin.", text_color=NEON_RED)
            return
        try:
            ipaddress.IPv4Address(ip)
        except ValueError:
            self.login_status_label.configure(text="Geçersiz IP adresi formatı (örnek: 192.168.1.50).", text_color=NEON_RED)
            return

        self._pending_login = (email, password, ip, model, remember)
        self.login_btn.configure(state="disabled", text="⏳ BAĞLANIYOR...")
        self.login_status_label.configure(text=f"{ip} adresindeki {model} ampule bağlanılıyor...", text_color=NEON_CYAN)
        self.worker.enqueue("connect", {"email": email, "password": password, "ip": ip, "model": model})

    # --------------------------------------------------------------------------
    # EKRAN 2: ANA KONTROL PANELİ
    # Sıralama: 1) Üstte 2D Ampul + Güç, 2) Parlaklık, 3) 20 Renk, 4) Uzun Dikdörtgen Renk Seçici
    # --------------------------------------------------------------------------
    def _build_control_view(self) -> None:
        if self.login_frame is not None:
            self.login_frame.destroy()
            self.login_frame = None

        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=16, pady=9)
        self.control_frame = frame

        # --- ÜST HEADER & ÇIKIŞ YAP ---
        topbar = ctk.CTkFrame(frame, fg_color="transparent")
        topbar.pack(fill="x", pady=(0, 6))

        left_title = ctk.CTkFrame(topbar, fg_color="transparent")
        left_title.pack(side="left")
        ctk.CTkLabel(
            left_title,
            text=f"● TAPO {self.state_data['model']} // BAĞLI",
            font=("Consolas", 13, "bold"),
            text_color=NEON_GREEN,
        ).pack(anchor="w")
        ctk.CTkLabel(
            left_title,
            text=f"LAN: {self.state_data['ip']}",
            font=("Consolas", 10),
            text_color=TEXT_DIM,
        ).pack(anchor="w")

        ctk.CTkButton(
            topbar,
            text="⎋ Çıkış Yap",
            width=96,
            height=28,
            corner_radius=7,
            fg_color="#280d16",
            hover_color="#3f1422",
            border_color=NEON_RED,
            border_width=1.2,
            text_color="#ff5c85",
            font=("Consolas", 10.5, "bold"),
            command=self._on_logout_click,
        ).pack(side="right", pady=2)

        # --- 1. EN ÜSTTE: 2D DİNAMİK AMPUL DURUMU & GÜÇ KONTROLÜ ---
        bulb_card = ctk.CTkFrame(frame, fg_color=BG_CARD, border_color=BORDER_DIM, border_width=1, corner_radius=12)
        bulb_card.pack(fill="x", pady=(0, 7))

        bulb_row = ctk.CTkFrame(bulb_card, fg_color="transparent")
        bulb_row.pack(fill="x", padx=12, pady=7)

        self.bulb_canvas = DynamicBulbCanvas(bulb_row, width=122, height=122, bg=BG_CARD)
        self.bulb_canvas.pack(side="left", padx=(0, 12))

        hud_col = ctk.CTkFrame(bulb_row, fg_color="transparent")
        hud_col.pack(side="left", fill="both", expand=True)

        # HUD Satırları
        hud_top = ctk.CTkFrame(hud_col, fg_color="transparent")
        hud_top.pack(fill="x", pady=(2, 4))
        ctk.CTkLabel(hud_top, text="DURUM:", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(side="left")
        self.hud_power_badge = ctk.CTkLabel(
            hud_top,
            text=" AÇIK ",
            font=("Consolas", 10, "bold"),
            fg_color="#0e3325",
            text_color=NEON_GREEN,
            corner_radius=4,
        )
        self.hud_power_badge.pack(side="right")

        hud_br = ctk.CTkFrame(hud_col, fg_color="transparent")
        hud_br.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(hud_br, text="PARLAKLIK:", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(side="left")
        self.hud_bright_lbl = ctk.CTkLabel(hud_br, text="%100", font=("Consolas", 10.5, "bold"), text_color=NEON_CYAN)
        self.hud_bright_lbl.pack(side="right")

        hud_col_row = ctk.CTkFrame(hud_col, fg_color="transparent")
        hud_col_row.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(hud_col_row, text="RENK:", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(side="left")
        self.hud_color_lbl = ctk.CTkLabel(hud_col_row, text="#00FFFF • 180°", font=("Consolas", 10, "bold"), text_color=TEXT_MAIN)
        self.hud_color_lbl.pack(side="right")
        self.hud_swatch = ctk.CTkFrame(hud_col_row, width=12, height=12, corner_radius=6, fg_color="#00ffff")
        self.hud_swatch.pack(side="right", padx=(0, 6))

        # Güç Butonları (Aç / Kapat)
        pwr_row = ctk.CTkFrame(hud_col, fg_color="transparent")
        pwr_row.pack(fill="x", pady=(2, 0))
        pwr_row.columnconfigure(0, weight=1, uniform="pwr")
        pwr_row.columnconfigure(1, weight=1, uniform="pwr")

        self.btn_on = ctk.CTkButton(
            pwr_row,
            text="⚡ AÇ",
            width=120,
            height=34,
            corner_radius=7,
            fg_color="#0d2a1e",
            hover_color="#14402e",
            border_color=NEON_GREEN,
            border_width=1.4,
            text_color=NEON_GREEN,
            font=("Consolas", 11.5, "bold"),
            command=lambda: self._dispatch_power(True),
        )
        self.btn_on.grid(row=0, column=0, padx=(0, 4), sticky="ew")

        self.btn_off = ctk.CTkButton(
            pwr_row,
            text="⏻ KAPAT",
            width=120,
            height=34,
            corner_radius=7,
            fg_color="#2a0d16",
            hover_color="#401422",
            border_color=NEON_RED,
            border_width=1.4,
            text_color="#ff4d79",
            font=("Consolas", 11.5, "bold"),
            command=lambda: self._dispatch_power(False),
        )
        self.btn_off.grid(row=0, column=1, padx=(4, 0), sticky="ew")

        # --- 2. ALTINDA: PARLAKLIK AYARI ---
        br_card = ctk.CTkFrame(frame, fg_color=BG_CARD, border_color=BORDER_DIM, border_width=1, corner_radius=10)
        br_card.pack(fill="x", pady=(0, 7))

        br_head = ctk.CTkFrame(br_card, fg_color="transparent")
        br_head.pack(fill="x", padx=12, pady=(6, 1))
        ctk.CTkLabel(br_head, text="PARLAKLIK AYARI", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(side="left")
        self.bright_val_lbl = ctk.CTkLabel(br_head, text="%100", font=("Consolas", 11, "bold"), text_color=NEON_CYAN)
        self.bright_val_lbl.pack(side="right")

        self.bright_slider = ctk.CTkSlider(
            br_card,
            from_=1,
            to=100,
            number_of_steps=99,
            progress_color=NEON_CYAN,
            button_color=NEON_CYAN,
            button_hover_color="#66f0ff",
            fg_color="#1c2738",
            command=self._on_bright_drag,
        )
        self.bright_slider.set(100)
        self.bright_slider.pack(fill="x", padx=12, pady=(1, 5))
        self.bright_slider.bind("<ButtonRelease-1>", self._on_bright_release)

        pills_row = ctk.CTkFrame(br_card, fg_color="transparent")
        pills_row.pack(fill="x", padx=12, pady=(0, 6))
        self.bright_pill_btns: dict[int, ctk.CTkButton] = {}
        for idx, pct in enumerate((10, 25, 50, 75, 100)):
            pills_row.columnconfigure(idx, weight=1, uniform="pill")
            b = ctk.CTkButton(
                pills_row,
                text=f"%{pct}",
                width=76,
                height=23,
                corner_radius=5,
                fg_color=BG_INNER,
                hover_color="#162336",
                border_color=NEON_CYAN if pct == 100 else BORDER_DIM,
                border_width=1,
                text_color=NEON_CYAN if pct == 100 else TEXT_DIM,
                font=("Consolas", 10, "bold"),
                command=lambda p=pct: self._set_bright_preset(p),
            )
            b.grid(row=0, column=idx, padx=2, sticky="ew")
            self.bright_pill_btns[pct] = b

        # --- 3. ONUN ALTINDA: 20 BENZERSİZ RENK BUTONU ---
        colors_card = ctk.CTkFrame(frame, fg_color=BG_CARD, border_color=BORDER_DIM, border_width=1, corner_radius=10)
        colors_card.pack(fill="x", pady=(0, 7))

        c_head = ctk.CTkFrame(colors_card, fg_color="transparent")
        c_head.pack(fill="x", padx=12, pady=(6, 3))
        ctk.CTkLabel(c_head, text="RENK BUTONLARI (20 BENZERSİZ RENK)", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(side="left")

        grid_box = ctk.CTkFrame(colors_card, fg_color="transparent")
        grid_box.pack(fill="x", padx=10, pady=(0, 6))
        for col in range(5):
            grid_box.columnconfigure(col, weight=1, uniform="clr")

        self.color_buttons: list[tuple[ctk.CTkButton, int, int, str]] = []
        for idx, (name, hex_c, hue, sat) in enumerate(COLOR_PRESETS):
            r = idx // 5
            c = idx % 5
            btn = ctk.CTkButton(
                grid_box,
                text=f"● {name}",
                width=84,
                height=28,
                corner_radius=6,
                fg_color=BG_INNER,
                hover_color="#182234",
                border_color=hex_c,
                border_width=1.3,
                text_color=hex_c,
                font=("Consolas", 9.5, "bold"),
                command=lambda h=hue, s=sat, n=name, hx=hex_c: self._dispatch_color(h, s, n, hx),
            )
            btn.grid(row=r, column=c, padx=2, pady=2, sticky="ew")
            self.color_buttons.append((btn, hue, sat, hex_c))

        # --- 4. EN ALTTA: ÖZEL UZUN DİKDÖRTGEN RENK SEÇİM PANELİ ---
        picker_card = ctk.CTkFrame(frame, fg_color=BG_CARD, border_color=BORDER_DIM, border_width=1, corner_radius=10)
        picker_card.pack(fill="x", pady=(0, 5))

        p_head = ctk.CTkFrame(picker_card, fg_color="transparent")
        p_head.pack(fill="x", padx=12, pady=(6, 4))
        ctk.CTkLabel(p_head, text="ÖZEL RENK SEÇİM PANELİ (TIKLA / SÜRÜKLE)", font=("Consolas", 10, "bold"), text_color=TEXT_DIM).pack(side="left")
        self.picker_readout = ctk.CTkLabel(p_head, text="#00FFFF • H:180° S:100%", font=("Consolas", 10, "bold"), text_color=NEON_CYAN)
        self.picker_readout.pack(side="right")
        self.picker_preview_dot = ctk.CTkFrame(p_head, width=14, height=14, corner_radius=4, fg_color="#00ffff")
        self.picker_preview_dot.pack(side="right", padx=(0, 6))

        picker_wrap = ctk.CTkFrame(picker_card, fg_color="transparent")
        picker_wrap.pack(fill="x", padx=12, pady=(0, 8))
        self.rect_picker = RectangularColorPicker(
            picker_wrap,
            width=460,
            height=74,
            on_preview=self._on_spectrum_preview,
            on_commit=self._on_spectrum_commit,
        )
        self.rect_picker.pack(fill="x")

        # Alt İnce Durum Satırı
        self.status_bar_lbl = ctk.CTkLabel(
            frame,
            text=f"[✓] {self.state_data['model']} hazır. Komut bekleniyor.",
            font=("Consolas", 10),
            text_color=NEON_GREEN,
            anchor="w",
        )
        self.status_bar_lbl.pack(fill="x", padx=4)

        self._sync_control_visuals()

    # --------------------------------------------------------------------------
    # KONTROL İŞLEYİCİLERİ & GÖRSEL SENKRONİZASYON
    # --------------------------------------------------------------------------
    def _sync_control_visuals(self) -> None:
        if self.control_frame is None:
            return
        pwr = bool(self.state_data["power"])
        hx = str(self.state_data["hex"])
        br = int(self.state_data["brightness"])
        hue = int(self.state_data["hue"])
        sat = int(self.state_data["sat"])

        self.bulb_canvas.render_state(power=pwr, color_hex=hx, brightness=br)
        self.hud_power_badge.configure(
            text=" AÇIK " if pwr else " KAPALI ",
            fg_color="#0e3325" if pwr else "#36101c",
            text_color=NEON_GREEN if pwr else NEON_RED,
        )
        self.hud_bright_lbl.configure(text=f"%{br}")
        self.hud_color_lbl.configure(text=f"{hx.upper()} • {hue}°")
        self.hud_swatch.configure(fg_color=hx)
        self.picker_preview_dot.configure(fg_color=hx)
        self.picker_readout.configure(text=f"{hx.upper()} • H:{hue}° S:{sat}%")
        self.rect_picker.set_hue_sat(hue, sat)

        for pct, btn in self.bright_pill_btns.items():
            active = pct == br
            btn.configure(border_color=NEON_CYAN if active else BORDER_DIM, text_color=NEON_CYAN if active else TEXT_DIM)

    def _dispatch_power(self, turn_on: bool) -> None:
        self.state_data["power"] = turn_on
        self._sync_control_visuals()
        self._set_status("[~] Güç komutu gönderiliyor...", NEON_CYAN)
        self.worker.enqueue("on" if turn_on else "off")

    def _on_bright_drag(self, value: float) -> None:
        val = int(round(value))
        self.bright_val_lbl.configure(text=f"%{val}")
        self.state_data["brightness"] = val
        self.state_data["power"] = True
        self._sync_control_visuals()
        if self._bright_debounce_id is not None:
            self.after_cancel(self._bright_debounce_id)
        self._bright_debounce_id = self.after(180, lambda v=val: self._send_brightness(v))

    def _on_bright_release(self, _event: tk.Event) -> None:
        if self._bright_debounce_id is not None:
            self.after_cancel(self._bright_debounce_id)
            self._bright_debounce_id = None
        val = int(round(self.bright_slider.get()))
        self._send_brightness(val)

    def _set_bright_preset(self, val: int) -> None:
        self.bright_slider.set(val)
        self.bright_val_lbl.configure(text=f"%{val}")
        self.state_data["brightness"] = val
        self.state_data["power"] = True
        self._sync_control_visuals()
        self._send_brightness(val)

    def _send_brightness(self, val: int) -> None:
        self._set_status(f"[~] Parlaklık %{val} gönderiliyor...", NEON_CYAN)
        self.worker.enqueue("brightness", {"value": val})

    def _dispatch_color(self, hue: int, sat: int, label: str, hex_c: str) -> None:
        self.state_data.update({"power": True, "hue": hue, "sat": sat, "hex": hex_c, "label": label})
        self._sync_control_visuals()
        self._set_status(f"[~] {label} gönderiliyor...", NEON_CYAN)
        self.worker.enqueue("color", {"hue": hue, "sat": sat, "label": label})

    def _on_spectrum_preview(self, hue: int, sat: int, hex_c: str) -> None:
        self.state_data.update({"power": True, "hue": hue, "sat": sat, "hex": hex_c})
        self.bulb_canvas.render_state(power=True, color_hex=hex_c, brightness=int(self.state_data["brightness"]))
        self.hud_color_lbl.configure(text=f"{hex_c.upper()} • {hue}°")
        self.hud_swatch.configure(fg_color=hex_c)
        self.picker_preview_dot.configure(fg_color=hex_c)
        self.picker_readout.configure(text=f"{hex_c.upper()} • H:{hue}° S:{sat}%")

    def _on_spectrum_commit(self, hue: int, sat: int, hex_c: str) -> None:
        label = f"Özel ({hex_c.upper()})"
        self.state_data.update({"power": True, "hue": hue, "sat": sat, "hex": hex_c, "label": label})
        self._set_status(f"[~] {label} gönderiliyor...", NEON_CYAN)
        self.worker.enqueue("color", {"hue": hue, "sat": sat, "label": label})

    def _on_logout_click(self) -> None:
        self.worker.enqueue("disconnect")

    def _set_status(self, text: str, color: str) -> None:
        if self.control_frame is not None and hasattr(self, "status_bar_lbl"):
            self.status_bar_lbl.configure(text=text, text_color=color)

    # --------------------------------------------------------------------------
    # WORKER GERİ BİLDİRİMİ (THREAD-SAFE KUYRUK)
    # --------------------------------------------------------------------------
    def _on_worker_result_threadsafe(self, cmd: str, ok: bool, message: str, meta: dict[str, Any]) -> None:
        self._result_queue.put((cmd, ok, message, meta))

    def _poll_results(self) -> None:
        if self._closing:
            return
        while True:
            try:
                cmd, ok, message, meta = self._result_queue.get_nowait()
            except queue.Empty:
                break
            self._handle_worker_result(cmd, ok, message, meta)
        if not self._closing:
            self.after(25, self._poll_results)

    def _handle_worker_result(self, cmd: str, ok: bool, message: str, meta: dict[str, Any]) -> None:
        if cmd == "connect":
            if ok and self._pending_login is not None:
                email, password, ip, model, remember = self._pending_login
                self._pending_login = None
                if remember:
                    self.profile_store.save(email, password, ip, model)
                self.state_data["ip"] = ip
                self.state_data["model"] = model
                self._build_control_view()
                self._set_status(f"[✓] {message}", NEON_GREEN)
            else:
                self._pending_login = None
                if self.login_frame is not None:
                    self.login_btn.configure(state="normal", text="⚡ AMPULE BAĞLAN")
                    self.login_status_label.configure(text=f"[!] {message}", text_color=NEON_RED)
            return

        if cmd == "disconnect":
            self._build_login_view()
            self._load_saved_profile()
            self.login_status_label.configure(text="Oturum güvenle kapatıldı.", text_color=NEON_CYAN)
            return

        if ok:
            self._set_status(f"[✓] {message}", NEON_GREEN)
        else:
            self._set_status(f"[!] {message}", NEON_RED)

    def _on_close(self) -> None:
        self._closing = True
        self.worker.shutdown()
        self.destroy()


if __name__ == "__main__":
    app = TapoDesktopApp()
    app.mainloop()
