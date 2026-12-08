from __future__ import annotations

import asyncio
import queue
import threading


class DeviceWorker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.commands = queue.Queue()
        self.results = queue.Queue()

    def send(self, command, **data):
        self.commands.put((command, data))

    def run(self):
        asyncio.run(self.process())

    @staticmethod
    async def connect(profile):
        from tapo import ApiClient

        client = ApiClient(profile["email"], profile["password"], timeout_s=6)
        if profile["model"] == "L535E" and hasattr(client, "l535"):
            try:
                return await client.l535(profile["ip"])
            except Exception:
                pass
        return await client.l530(profile["ip"])

    async def process(self):
        device = None
        while True:
            command, data = await asyncio.to_thread(self.commands.get)
            if command == "stop":
                return
            epoch = data.pop("epoch")
            try:
                if command == "connect":
                    device = None
                    device = await self.connect(data.pop("profile"))
                elif command == "disconnect":
                    device = None
                elif device is None:
                    raise ConnectionError()
                elif command == "on":
                    await device.on()
                elif command == "off":
                    await device.off()
                elif command == "brightness":
                    await device.set_brightness(data["value"])
                elif command == "color":
                    await device.set_hue_saturation(data["hue"], data["sat"])
                elif command == "frame":
                    if data["turn_on"]:
                        await device.on()
                    await device.set_hue_saturation(data["hue"], data["sat"])
                    await device.set_brightness(data["level"])
            except Exception as exc:
                device = None
                reason = str(exc).lower()
                auth = any(token in reason for token in ("credential", "1003", "1004", "password"))
                message = (
                    "Tapo giriş bilgilerini kontrol edin."
                    if auth
                    else "Ampule ulaşılamadı. Yerel ağı ve ampulün IP adresini kontrol edin."
                )
                self.results.put((epoch, command, False, {"message": message, "auth": auth}))
            else:
                self.results.put((epoch, command, True, data))
