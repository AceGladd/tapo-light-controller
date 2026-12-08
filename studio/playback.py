from __future__ import annotations

import time
from uuid import uuid4


def check_steps(steps, repeats):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 128:
        raise ValueError("Akışa 1 ile 128 arasında adım ekleyin.")
    if type(repeats) is not int or not 0 <= repeats <= 99:
        raise ValueError("Tekrar sayısı 0–99 arasında olmalı.")
    for step in steps:
        kind = step["type"]
        if kind not in ("light", "wait", "on", "off"):
            raise ValueError("Geçersiz adım.")
        limits = {}
        if kind == "light":
            limits = {"hue": (0, 360), "sat": (1, 100), "level": (1, 100), "seconds": (0, 3600)}
        elif kind == "wait":
            limits = {"seconds": (1, 86400)}
        for key, (low, high) in limits.items():
            value = step.get(key)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Adım değeri {low}–{high} arasında olmalı.")
    if repeats == 0 and not any(step.get("seconds", 0) for step in steps):
        raise ValueError("Sürekli akış için bir bekleme veya süreli geçiş ekleyin.")


class Playback:
    def __init__(self, item):
        self.steps = item.get("steps") or [{"type": item["action"]}]
        self.repeats = item.get("repeats", 1)
        check_steps(self.steps, self.repeats)
        self.name = item.get("name") or "Zamanlayıcı"
        self.token = uuid4().hex
        self.index = self.cycle = 0
        self.start = self.previous = None
        self.next_frame = 0
        self.pending = False
        self.final_frame = False

    @property
    def done(self):
        return bool(self.repeats and self.cycle >= self.repeats)

    def advance(self):
        self.start = None
        self.index += 1
        if self.index == len(self.steps):
            self.index = 0
            self.cycle += 1

    def acknowledge(self, command, data):
        self.pending = False
        if command == "off":
            self.previous = None
        if self.final_frame:
            if command == "frame":
                self.previous = (data["hue"], data["sat"], data["level"])
            self.advance()

    def next_command(self, now=None):
        now = time.monotonic() if now is None else now
        if self.pending or self.done:
            return None
        step = self.steps[self.index]
        kind = step["type"]
        if self.start is None:
            self.start = now
            self.next_frame = now
        elapsed = now - self.start
        if kind == "wait":
            if elapsed >= step["seconds"]:
                self.advance()
            return None
        if now < self.next_frame:
            return None
        self.final_frame = True
        payload = {"playback": self.token}
        if kind == "light":
            target = (step["hue"], step["sat"], step["level"])
            fraction = min(1, elapsed / step["seconds"]) if self.previous and step["seconds"] else 1
            values = target
            if fraction < 1:
                hue, sat, level = self.previous
                delta = (target[0] - hue + 180) % 360 - 180
                values = (
                    round(hue + delta * fraction) % 360,
                    round(sat + (target[1] - sat) * fraction),
                    round(level + (target[2] - level) * fraction),
                )
            payload.update(zip(("hue", "sat", "level"), values))
            payload["turn_on"] = self.previous is None
            kind = "frame"
            self.final_frame = fraction == 1
            self.next_frame = now + 0.45
        self.pending = True
        return kind, payload
