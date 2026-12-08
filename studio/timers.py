from __future__ import annotations

import datetime as dt
import math
import time
from uuid import UUID, uuid4

from .language import tr
from .playback import check_steps

DAYS = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")
GRACE_SECONDS = 120


def local_time(day, clock):
    return dt.datetime.combine(day, dt.time.fromisoformat(clock)).timestamp()


def next_run(timer, now):
    if timer["kind"] == "manual":
        return math.inf
    if timer["kind"] == "once":
        return timer["due"]
    today = dt.datetime.fromtimestamp(now).date()
    for offset in range(-1, 8):
        day = today + dt.timedelta(days=offset)
        due = local_time(day, timer["clock"])
        if (
            day.weekday() in timer["days"]
            and day.isoformat() > timer["last"]
            and due > timer.get("created", 0)
            and due >= now - GRACE_SECONDS
        ):
            return due
    raise ValueError("Geçerli gün bulunamadı.")


def description(timer):
    if timer["kind"] == "manual":
        return "Elle başlat"
    if timer["kind"] == "once":
        return dt.datetime.fromtimestamp(timer["due"]).strftime("%d.%m.%Y   ·   %H:%M")
    days = timer["days"]
    text = "Her gün" if len(days) == 7 else ", ".join(tr(DAYS[index]) for index in days)
    return f"{timer['clock']}   ·   {tr(text)}"


def countdown(minutes, action, now=None):
    if not 1 <= minutes <= 10080:
        raise ValueError("1 ile 10.080 arasında bir dakika girin.")
    return {
        "id": uuid4().hex,
        "kind": "once",
        "action": action,
        "due": (time.time() if now is None else now) + minutes * 60,
    }


def weekly(clock, days, action, now=None):
    try:
        clock = dt.datetime.strptime(clock.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        raise ValueError("Saati 24 saat biçiminde girin (ör. 07:30).") from None
    if not days or any(i not in range(7) for i in days):
        raise ValueError("En az bir gün seçin.")
    now = time.time() if now is None else now
    today = dt.datetime.fromtimestamp(now).date()
    last = today.isoformat() if local_time(today, clock) <= now else ""
    return {
        "id": uuid4().hex,
        "kind": "weekly",
        "action": action,
        "clock": clock,
        "days": sorted(set(days)),
        "last": last,
        "created": now,
    }


class Schedule:
    def __init__(self, store, key):
        self.store = store
        self.filename = f"timers-{key}.json"
        self.items = store.read_json(self.filename, [])
        if not isinstance(self.items, list):
            raise ValueError("Geçersiz zamanlayıcı dosyası.")
        for item in self.items:
            UUID(item["id"])
            if item["action"] not in ("on", "off", "sequence") or item["kind"] not in (
                "once",
                "weekly",
                "manual",
            ):
                raise ValueError("Geçersiz zamanlayıcı.")
            if item["action"] == "sequence":
                check_steps(item["steps"], item["repeats"])
            if item["kind"] == "weekly":
                weekly(item["clock"], item["days"], item["action"])
                if not isinstance(item["last"], str):
                    raise ValueError("Geçersiz tarih.")
            elif item["kind"] == "once" and not math.isfinite(item["due"]):
                raise ValueError("Geçersiz süre.")

    def replace(self, items):
        self.store.write_json(self.filename, items)
        self.items = items

    def take_due(self, now):
        pending, actions = [], []
        missed = 0
        for item in self.items:
            if item.get("paused"):
                pending.append(item)
                continue
            due = next_run(item, now)
            if due > now:
                pending.append(item)
                continue
            if now - due <= GRACE_SECONDS:
                actions.append(item)
            else:
                missed += 1
            if item["kind"] == "weekly":
                pending.append(dict(item, last=dt.datetime.fromtimestamp(due).date().isoformat()))
        if actions or missed:
            self.replace(pending)
        return actions, missed
