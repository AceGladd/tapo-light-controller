from __future__ import annotations

import base64
import ctypes
import hashlib
import ipaddress
import json
import os
import socket
import subprocess
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path


def write_atomic(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            handle.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def windows_protect(data, decrypt=False):
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), buffer)
    result = Blob()
    api = ctypes.WinDLL("crypt32", use_last_error=True)
    operation = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)


def validate_profile(data):
    if not isinstance(data, dict) or not all(
        isinstance(data.get(k), str) and data[k] for k in ("email", "password", "ip", "model")
    ):
        raise ValueError("Eksik bağlantı bilgisi.")
    if data["model"] not in ("L535E", "L530"):
        raise ValueError("Desteklenmeyen model.")
    ipaddress.IPv4Address(data["ip"])
    return {k: data[k] for k in ("email", "password", "ip", "model")}


def device_key(profile):
    target = [profile["email"].strip().casefold(), profile["ip"], profile["model"]]
    return hashlib.sha256(json.dumps(target).encode()).hexdigest()


def system_keyring():
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
    else:
        from keyring.backends.SecretService import Keyring
    return Keyring()


class LocalStore:
    def __init__(self, directory=None):
        self.directory = directory or Path.home() / ".tapo_light_controller"
        self.profile = self.directory / "session.dat"
        self.legacy = self.directory / "profile.dat"
        self.service = "Tapo Light Controller"

    def read_json(self, name, default):
        try:
            return json.loads((self.directory / name).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default

    def write_json(self, name, value):
        write_atomic(self.directory / name, json.dumps(value, ensure_ascii=False).encode())

    def load(self):
        if self.profile.exists():
            if os.name == "nt":
                raw = windows_protect(self.profile.read_bytes(), decrypt=True)
            else:
                raw = system_keyring().get_password(self.service, "session")
                if raw is None:
                    raise ValueError("Kayıt sistem anahtarlığında bulunamadı.")
            return validate_profile(json.loads(raw))
        if self.legacy.exists():
            key = f"{socket.gethostname()}::{Path.home()}::tapo-local-v1".encode()
            data = base64.b64decode(self.legacy.read_bytes(), validate=True)
            profile = validate_profile(json.loads(bytes(b ^ key[i % len(key)] for i, b in enumerate(data))))
            self.save(profile)
            return profile
        return None

    def save(self, profile):
        raw = json.dumps(validate_profile(profile)).encode()
        if os.name == "nt":
            write_atomic(self.profile, windows_protect(raw))
        else:
            system_keyring().set_password(self.service, "session", raw.decode())
            write_atomic(self.profile, b"keyring")
        self.legacy.unlink(missing_ok=True)

    def forget(self):
        if os.name != "nt" and self.profile.exists():
            vault = system_keyring()
            if vault.get_password(self.service, "session") is not None:
                vault.delete_password(self.service, "session")
        self.legacy.unlink(missing_ok=True)
        self.profile.unlink(missing_ok=True)


def set_startup(enabled):
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        name = "TapoLightController"
        if enabled:
            if getattr(sys, "frozen", False):
                args = [sys.executable]
            else:
                pythonw = Path(sys.executable).with_name("pythonw.exe")
                args = [str(pythonw), "-B", str(Path(__file__).resolve().parents[1] / "app.py")]
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, subprocess.list2cmdline([*args, "--startup"]))
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


class InstanceLock:
    def __init__(self, directory):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.file = (directory / "instance.lock").open("a+b")

    def acquire(self):
        self.file.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            return False
        return True
