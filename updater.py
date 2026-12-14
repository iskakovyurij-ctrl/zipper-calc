"""Механизм проверки обновлений для ZipperCalc.

Как работает:
1. При запуске (в фоне) или по кнопке запрашивается version.json по URL.
2. Если удалённая версия новее — показывается диалог со ссылкой на скачивание.
3. Скачивание открывается в браузере (пользователь сам скачивает exe).
"""

import json
import os
import sys
import threading
import urllib.request
import webbrowser
import tkinter as tk
from tkinter import messagebox

# ─── Версия приложения. Меняйте при каждом выпуске новой сборки ───
APP_VERSION = "1.3.3"

# ─── URL по умолчанию (можно переопределить через update_config.json) ───
DEFAULT_UPDATE_URL = "https://raw.githubusercontent.com/iskakovyurij-ctrl/zipper-calc/main/version.json"


def get_base_dir():
    """Папка с exe (после сборки) или со скриптом (при запуске из исходников)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_update_url():
    """URL для проверки обновлений.

    Сначала смотрим внешний update_config.json рядом с exe — это позволяет
    сменить адрес сервера без пересборки приложения.
    """
    config_path = os.path.join(get_base_dir(), "update_config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                url = json.load(f).get("update_url")
                if url:
                    return url
        except Exception:
            pass
    return DEFAULT_UPDATE_URL


def parse_version(v):
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except (ValueError, AttributeError):
        return (0,)


def is_newer(remote, local):
    return parse_version(remote) > parse_version(local)


def fetch_update_info(timeout=5):
    """Запрашивает version.json. Возвращает dict или None при ошибке."""
    try:
        req = urllib.request.Request(
            get_update_url(), headers={"User-Agent": "ZipperCalc"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def check_async(root, silent=True):
    """Проверяет обновления в фоновом потоке и показывает результат в UI.

    silent=True  — молча игнорировать ошибки и отсутствие обновлений
                   (используется при автопроверке на старте)
    silent=False — показать «У вас последняя версия» или ошибку
                   (используется по кнопке «Проверить обновления»)
    """
    def worker():
        info = fetch_update_info()

        if info is None:
            if not silent and root.winfo_exists():
                root.after(0, lambda: messagebox.showwarning(
                    "Обновление",
                    "Не удалось проверить обновления.\n"
                    "Проверьте подключение к интернету."
                ))
            return

        remote_version = info.get("version", "0")
        if is_newer(remote_version, APP_VERSION):
            if root.winfo_exists():
                root.after(0, lambda: _show_dialog(root, info))
        elif not silent and root.winfo_exists():
            root.after(0, lambda: messagebox.showinfo(
                "Обновление",
                f"У вас последняя версия: {APP_VERSION}"
            ))

    threading.Thread(target=worker, daemon=True).start()


def _show_dialog(root, info):
    dlg = tk.Toplevel(root)
    dlg.title("Доступно обновление")
    dlg.transient(root)
    dlg.resizable(False, False)

    msg = (
        f"Текущая версия: {APP_VERSION}\n"
        f"Новая версия:   {info.get('version', '?')}\n"
    )
    notes = info.get("notes", "").strip()
    if notes:
        msg += f"\nЧто нового:\n{notes}"

    tk.Label(dlg, text=msg, justify="left", padx=16, pady=12).pack()

    url = info.get("url", "")

    def download():
        if url:
            webbrowser.open(url)
        dlg.destroy()

    btns = tk.Frame(dlg)
    btns.pack(pady=(0, 12))
    tk.Button(btns, text="Скачать", command=download, width=12).pack(side="left", padx=4)
    tk.Button(btns, text="Позже", command=dlg.destroy, width=12).pack(side="left", padx=4)