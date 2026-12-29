import os
import sys
import json
import threading
import subprocess
import tempfile
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from html import escape as html_escape
import webbrowser
import updater
import license_manager

# ─── Цвета ───
BG_COLOR          = "#A8E4A0"
BG_INPUT          = "#FFFFFF"
BG_BUTTON         = "#E8DDC8"
BG_BUTTON_ACTIVE  = "#D8CCB3"
FG_COLOR          = "#222222"
FG_ACCENT         = "#0066cc"
SEPARATOR_COLOR   = "#AAAAAA"

# ─── Контакты и сайт (перезаписываются из branding.json) ───
SITE_URL       = ""
TELEGRAM_URL   = "https://t.me/your_nick"
MAX_URL        = "https://max.ru/join/C28vrVjtD-SPDDGmW43oH7b2f4hxuOLqXvjHGnoGr-U"
EMAIL_ADDRESS  = "yurijalex@gmail.com"

FALLBACK_CONTACT_TEXT = ("Свяжитесь с разработчиком удобным способом —\n"
                          "после оплаты вы получите ключ на email.")

MONTHS_OPTIONS = [3, 6, 9, 12]

SUBSCRIPTION_PRICES = {
    "repair":     {3: 1990, 6: 3490, 9: 4990, 12: 5990},
    "keys":       {3: 1490, 6: 2490, 9: 3490, 12: 4490},
    "embroidery": {3: 1490, 6: 2490, 9: 3490, 12: 4490},
    "auto":       {3: 1990, 6: 3490, 9: 4990, 12: 5990},
}

# Пакетная цена при выборе ВСЕХ направлений из SUBSCRIPTION_PRICES
ALL_DIRECTIONS_PRICES = {3: 3990, 6: 6790, 9: 9490, 12: 11990}

BASE_DIR      = updater.get_base_dir()
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
LICENSE_FILE  = os.path.join(BASE_DIR, "license.json")
TRIAL_FILE    = os.path.join(BASE_DIR, "trial.json")
INVOICES_DIR  = os.path.join(BASE_DIR, "invoices")
UPDATE_TEMP   = os.path.join(tempfile.gettempdir(), "ZipperCalc_update")

license_manager.set_paths(LICENSE_FILE, TRIAL_FILE)

BRANDING_FILE = os.path.join(BASE_DIR, "branding.json")


def _load_branding():
    data = {
        "app_title": "MasterPro",
        "tagline": "Программа для мастерской",
        "company_name": "ИП Ваша компания",
        "contacts": {"site": SITE_URL, "telegram": TELEGRAM_URL,
                     "max": MAX_URL, "email": EMAIL_ADDRESS},
        "fallback_contact_text": FALLBACK_CONTACT_TEXT,
    }
    if os.path.exists(BRANDING_FILE):
        try:
            with open(BRANDING_FILE, "r", encoding="utf-8") as f:
                user = json.load(f)
            for k, v in user.items():
                if k == "contacts" and isinstance(v, dict):
                    data["contacts"].update(v)
                else:
                    data[k] = v
        except Exception:
            pass
    return data


BRANDING = _load_branding()
SITE_URL       = BRANDING["contacts"].get("site", "") or ""
TELEGRAM_URL   = BRANDING["contacts"].get("telegram", "") or ""
MAX_URL        = BRANDING["contacts"].get("max", "") or ""
EMAIL_ADDRESS  = BRANDING["contacts"].get("email", "") or ""
FALLBACK_CONTACT_TEXT = BRANDING.get("fallback_contact_text", FALLBACK_CONTACT_TEXT)
APP_TITLE      = BRANDING.get("app_title", "MasterPro")
APP_TAGLINE    = BRANDING.get("tagline", "Программа для мастерской")
COMPANY_NAME   = BRANDING.get("company_name", "ИП Ваша компания")

CATEGORIES = [("Работа", "works"), ("Материал", "materials"), ("Услуга", "services")]
CAT_BY_LABEL = {lbl: key for lbl, key in CATEGORIES}
LABEL_BY_CAT = {key: lbl for lbl, key in CATEGORIES}

DIRECTIONS_BASE = {
    "repair":     {"label": "Ремонт обуви",      "default_material_unit": "см"},
    "keys":       {"label": "Дубликаты ключей",  "default_material_unit": "шт"},
    "embroidery": {"label": "Вышивка",           "default_material_unit": "шт"},
    "auto":       {"label": "Авто-мастерская",   "default_material_unit": "шт"},
}

DEFAULT_SETTINGS_BASE = {
    "repair": {
        "materials": {"Нейлон (спираль)": 80, "Металл": 150,
                       "Тракторная": 120, "Потайная": 100, "Без материала": 0},
        "works": {"Замена молнии (пара)": 400, "Замена молнии (штука)": 200,
                  "Установка набойки": 300, "Ремонт подошвы": 500, "Профилактика": 400},
        "services": {"Установка хольнитена": 50, "Удлинение молнии": 150, "Без услуги": 0},
    },
    "keys": {
        "materials": {"Английский ключ": 150, "Профилированный ключ": 250,
                       "Сувальдный ключ": 250, "Авто ключ": 150, "Без материала": 0},
        "works": {"Изготовление дубликата ключей": 250,
                  "Изготовление авто-ключа с чипом": 1500},
        "services": {"Чип-программирование": 500, "Без услуги": 0},
    },
    "embroidery": {
        "materials": {"Футболка": 500, "Худи": 1200, "Кепка": 400,
                       "Сумка": 600, "Без материала": 0},
        "works": {"Вышивка до 5000 стежков": 300,
                  "Вышивка 5000–10000 стежков": 500,
                  "Вышивка 10000+ стежков": 800},
        "services": {"Разработка макета": 500, "Оцифровка дизайна": 800, "Без услуги": 0},
    },
    "auto": {
        "materials": {
            "Моторное масло (л)": 600,
            "Масляный фильтр": 450,
            "Воздушный фильтр": 550,
            "Салонный фильтр": 500,
            "Топливный фильтр": 700,
            "Свечи зажигания (комплект)": 1200,
            "Тормозные колодки (передние)": 2500,
            "Тормозные колодки (задние)": 2200,
            "Тормозной диск": 3500,
            "Антифриз (л)": 350,
            "Тормозная жидкость (л)": 400,
            "Щетки стеклоочистителя (пара)": 800,
            "Ремень ГРМ (комплект)": 4500,
            "Аккумулятор": 6500,
            "Шины (шт)": 5000,
            "Без материала": 0,
        },
        "works": {
            "Замена масла в двигателе": 600,
            "Замена масляного фильтра": 300,
            "Замена воздушного фильтра": 250,
            "Замена салонного фильтра": 350,
            "Замена топливного фильтра": 600,
            "Замена свечей зажигания": 800,
            "Замена тормозных колодок (ось)": 1200,
            "Замена тормозных дисков (ось)": 1800,
            "Замена антифриза": 900,
            "Замена тормозной жидкости": 1000,
            "Замена ремня ГРМ": 3500,
            "Замена щеток стеклоочистителя": 150,
            "Замена аккумулятора": 400,
            "Шиномонтаж (колесо)": 500,
            "Балансировка (колесо)": 300,
            "Развал-схождение": 2000,
            "Диагностика ходовой": 1000,
            "Компьютерная диагностика": 1200,
            "Техническое обслуживание (ТО)": 2500,
        },
        "services": {
            "Утилизация старых деталей": 200,
            "Мойка двигателя": 800,
            "Подкачка шин": 100,
            "Хранение сезонных шин (мес.)": 1500,
            "Эвакуация автомобиля": 3000,
            "Без услуги": 0,
        },
    },
}

CUSTOM_DIRECTIONS_FILE = os.path.join(BASE_DIR, "custom_directions.json")


def _load_custom_directions():
    if not os.path.exists(CUSTOM_DIRECTIONS_FILE):
        return {}, {}
    try:
        with open(CUSTOM_DIRECTIONS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}, {}
    dirs, settings = {}, {}
    for key, cfg in data.items():
        if key in DIRECTIONS_BASE or not isinstance(cfg, dict):
            continue
        dirs[key] = {"label": cfg.get("label", key),
                     "default_material_unit": cfg.get("default_material_unit", "шт")}
        settings[key] = {
            "materials": cfg.get("materials") or {"Без материала": 0},
            "works":     cfg.get("works")     or {},
            "services":  cfg.get("services")  or {"Без услуги": 0},
        }
    return dirs, settings


_CUSTOM_DIRS, _CUSTOM_SETTINGS = _load_custom_directions()
DIRECTIONS = {**DIRECTIONS_BASE, **_CUSTOM_DIRS}
DEFAULT_SETTINGS = {**DEFAULT_SETTINGS_BASE, **_CUSTOM_SETTINGS}


def setup_styles(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", background=BG_COLOR, foreground=FG_COLOR)
    style.configure("TFrame", background=BG_COLOR)
    style.configure("TLabel", background=BG_COLOR, foreground=FG_COLOR)
    style.configure("TLabelframe", background=BG_COLOR)
    style.configure("TLabelframe.Label", background=BG_COLOR, foreground=FG_COLOR)
    style.configure("TEntry", fieldbackground=BG_INPUT, foreground=FG_COLOR, insertcolor=FG_COLOR)
    style.configure("TSpinbox", fieldbackground=BG_INPUT, foreground=FG_COLOR, arrowcolor=FG_COLOR)
    style.configure("TCombobox", fieldbackground=BG_INPUT, background=BG_COLOR,
                    foreground=FG_COLOR, arrowcolor=FG_COLOR)
    style.map("TCombobox",
              fieldbackground=[("readonly", BG_INPUT)],
              selectbackground=[("readonly", BG_INPUT)],
              selectforeground=[("readonly", FG_COLOR)])
    style.configure("TButton", background=BG_BUTTON, foreground=FG_COLOR, borderwidth=1)
    style.map("TButton", background=[("active", BG_BUTTON_ACTIVE)])
    style.configure("TRadiobutton", background=BG_COLOR, foreground=FG_COLOR)
    style.configure("TCheckbutton", background=BG_COLOR, foreground=FG_COLOR)
    style.configure("Link.TButton", background=BG_COLOR, foreground=FG_ACCENT,
                    borderwidth=0, relief="flat", padding=4)
    style.map("Link.TButton", background=[("active", BG_COLOR)],
              foreground=[("active", "#004499")])
    style.configure("Treeview", background=BG_INPUT, fieldbackground=BG_INPUT,
                    foreground=FG_COLOR, rowheight=26)
    style.configure("Treeview.Heading", background=BG_BUTTON, foreground=FG_COLOR)
    style.configure("TNotebook", background=BG_COLOR, borderwidth=0)
    style.configure("TNotebook.Tab", background=BG_BUTTON, foreground=FG_COLOR, padding=(10, 4))
    style.map("TNotebook.Tab", background=[("selected", BG_INPUT)])
    style.configure("TSeparator", background=SEPARATOR_COLOR)


def _migrate_old(data):
    if "materials" in data and "works" in data and "services" in data:
        data["repair"] = {
            "materials": data.pop("materials"),
            "works": data.pop("works"),
            "services": data.pop("services"),
        }
    return data


def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            data = _migrate_old(data)
            for direction, cats in DEFAULT_SETTINGS.items():
                data.setdefault(direction, {})
                for cat, defaults in cats.items():
                    data[direction].setdefault(cat, {})
                    for name, price in defaults.items():
                        data[direction][cat].setdefault(name, price)
            return data
        except Exception:
            pass
    return {d: {c: dict(p) for c, p in cats.items()} for d, cats in DEFAULT_SETTINGS.items()}


def save_settings(settings):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)


def load_last_client(direction):
    path = os.path.join(BASE_DIR, f"last_client_{direction}.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"client": "", "phone": ""}


def save_last_client(direction, client, phone):
    path = os.path.join(BASE_DIR, f"last_client_{direction}.json")
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"client": client, "phone": phone}, f, ensure_ascii=False)
    except Exception:
        pass


def next_invoice_number(direction):
    path = os.path.join(BASE_DIR, f"invoice_counter_{direction}.txt")
    try:
        with open(path, "r", encoding="utf-8") as f:
            n = int(f.read().strip())
    except (FileNotFoundError, ValueError):
        n = 0
    n += 1
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(n))
    except Exception:
        pass
    return n


def get_invoice_dir(direction):
    d = os.path.join(INVOICES_DIR, direction)
    os.makedirs(d, exist_ok=True)
    return d


def fmt_money(v):
    return f"{v:,.2f}".replace(",", " ").replace(".", ",")


def fmt_qty(v):
    return f"{v:g}"


def item_sum(item):
    if item["unit"] == "см":
        return (item["qty"] / 100.0) * item["price"]
    return item["qty"] * item["price"]


def open_url(url: str):
    if not url:
        return
    try:
        webbrowser.open(url)
    except Exception as e:
        messagebox.showerror("Ошибка", f"Не удалось открыть ссылку:\n{e}")


def has_link(value: str) -> bool:
    return bool(value and value.strip())


def open_email():
    if has_link(EMAIL_ADDRESS):
        open_url(f"mailto:{EMAIL_ADDRESS}")


def open_telegram():
    if has_link(TELEGRAM_URL):
        open_url(TELEGRAM_URL)


def open_max():
    if has_link(MAX_URL):
        open_url(MAX_URL)


def open_site():
    if has_link(SITE_URL):
        open_url(SITE_URL)


def build_contact_buttons(parent):
    buttons = []
    if has_link(SITE_URL):
        b = ttk.Button(parent, text="🌐 Сайт", style="Link.TButton", command=open_site)
        b.pack(side="left", padx=(0, 6)); buttons.append(b)
    if has_link(TELEGRAM_URL):
        b = ttk.Button(parent, text="✈ Telegram", style="Link.TButton", command=open_telegram)
        b.pack(side="left", padx=(0, 6)); buttons.append(b)
    if has_link(MAX_URL):
        b = ttk.Button(parent, text="💬 MAX", style="Link.TButton", command=open_max)
        b.pack(side="left", padx=(0, 6)); buttons.append(b)
    if has_link(EMAIL_ADDRESS):
        b = ttk.Button(parent, text="✉ Email", style="Link.TButton", command=open_email)
        b.pack(side="left", padx=(0, 6)); buttons.append(b)
    return buttons


def _download_file(url, dest_path, progress_cb=None):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)

    def report(block_num, block_size, total_size):
        if not progress_cb:
            return
        if total_size > 0:
            downloaded = block_num * block_size
            progress_cb(min(100, int(downloaded * 100 / total_size)))
        else:
            # Сервер не отдал Content-Length — сообщаем UI, что размер неизвестен
            progress_cb(-1)

    urllib.request.urlretrieve(url, dest_path, reporthook=report)


def _apply_update_and_restart(new_exe_path):
    if not getattr(sys, "frozen", False):
        raise RuntimeError("Автообновление работает только для собранного .exe")
    current_exe = os.path.abspath(sys.argv[0])
    bat_path = os.path.join(UPDATE_TEMP, "update.bat")
    # Порог 500 КБ: защищает от битой/пустой загрузки, но не отсекает UPX-сборки
    bat_content = f"""@echo off
chcp 65001 >nul
timeout /t 3 /nobreak >nul
if not exist "{new_exe_path}" exit /b 1
for %%A in ("{new_exe_path}") do set SIZE=%%~zA
if %SIZE% LSS 500000 (
    del /F /Q "{new_exe_path}" >nul 2>&1
    exit /b 1
)
move /Y "{new_exe_path}" "{current_exe}"
start "" "{current_exe}"
timeout /t 2 /nobreak >nul
del /F /Q "%~f0" >nul 2>&1
rmdir /S /Q "{UPDATE_TEMP}" >nul 2>&1
"""
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)
    subprocess.Popen(["cmd", "/c", bat_path],
                     creationflags=subprocess.CREATE_NO_WINDOW,
                     close_fds=True)


class UpdateProgressDialog(tk.Toplevel):
    def __init__(self, master, url):
        super().__init__(master)
        self.title("Обновление")
        self.configure(bg=BG_COLOR)
        self.transient(master); self.grab_set(); self.resizable(False, False)
        self._closed = False
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        frm = ttk.Frame(self, padding=20); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Скачивание обновления…",
                  font=("", 13, "bold")).pack(anchor="w", pady=(0, 10))
        self.progress = ttk.Progressbar(frm, orient="horizontal", length=380,
                                        mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(0, 8))
        self.status = tk.StringVar(value="0 %")
        ttk.Label(frm, textvariable=self.status).pack(anchor="w")
        self.url = url
        self.new_exe = os.path.join(UPDATE_TEMP, "ZipperCalc_new.exe")
        self._indeterminate_started = False
        threading.Thread(target=self._download, daemon=True).start()

    def _on_close(self):
        # Пользователь закрыл окно вручную — помечаем и уничтожаем.
        # Фоновый поток проверит _closed и не будет трогать виджеты.
        self._closed = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _safe_after(self, fn, *args):
        """Вызов self.after из фонового потока с защитой от закрытого окна."""
        if self._closed:
            return
        try:
            self.after(0, fn, *args)
        except (tk.TclError, RuntimeError):
            pass

    def _download(self):
        try:
            _download_file(self.url, self.new_exe,
                           progress_cb=lambda p: self._safe_after(self._update_progress, p))
            self._safe_after(self._download_done)
        except Exception as e:
            err = str(e)  # фиксируем значение до конца except — Python 3 удаляет e
            self._safe_after(lambda msg=err: messagebox.showerror(
                "Ошибка", f"Не удалось скачать обновление:\n{msg}", parent=self))
            self._safe_after(self.destroy)

    def _update_progress(self, percent):
        if self._closed:
            return
        if percent < 0:
            if not self._indeterminate_started:
                self.progress.configure(mode="indeterminate")
                self.progress.start(15)
                self._indeterminate_started = True
                self.status.set("Скачивание…")
            return
        if self._indeterminate_started:
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self._indeterminate_started = False
        self.progress["value"] = percent
        self.status.set(f"{percent} %")

    def _download_done(self):
        if self._closed:
            return
        self.status.set("Готово. Перезапуск…")
        try:
            _apply_update_and_restart(self.new_exe)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)
            self.destroy()
            return
        try:
            self.master.destroy()
        except tk.TclError:
            pass
        sys.exit(0)


def check_updates_ui(root, silent=True):
    def worker():
        try:
            info = updater.fetch_update_info()
        except Exception as e:
            err = str(e)  # фиксируем значение до конца except
            if not silent and root.winfo_exists():
                root.after(0, lambda msg=err: messagebox.showwarning(
                    "Обновление",
                    f"Не удалось проверить обновления:\n{msg}"))
            return
        if info is None:
            if not silent and root.winfo_exists():
                root.after(0, lambda: messagebox.showwarning(
                    "Обновление",
                    "Не удалось проверить обновления.\nПроверьте подключение к интернету."))
            return
        try:
            newer = updater.is_newer(info.get("version", "0"), updater.APP_VERSION)
        except Exception:
            newer = False
        if newer:
            if root.winfo_exists():
                root.after(0, lambda: _show_update_dialog(root, info))
        elif not silent and root.winfo_exists():
            root.after(0, lambda: messagebox.showinfo(
                "Обновление", f"У вас последняя версия: {updater.APP_VERSION}"))
    threading.Thread(target=worker, daemon=True).start()


def _show_update_dialog(root, info):
    # Если такой диалог уже открыт — не создаём второй
    for w in root.winfo_children():
        try:
            if isinstance(w, tk.Toplevel) and w.title() == "Доступно обновление":
                w.lift(); w.focus_force(); return
        except tk.TclError:
            continue
    dlg = tk.Toplevel(root)
    dlg.title("Доступно обновление")
    dlg.configure(bg=BG_COLOR)
    dlg.transient(root); dlg.grab_set(); dlg.resizable(False, False)
    frm = ttk.Frame(dlg, padding=20); frm.pack(fill="both", expand=True)
    msg = (f"Текущая версия: {updater.APP_VERSION}\n"
           f"Новая версия:   {info.get('version', '?')}\n")
    notes = info.get("notes", "").strip()
    if notes:
        msg += f"\nЧто нового:\n{notes}"
    ttk.Label(frm, text=msg, justify="left").pack(anchor="w", pady=(0, 12))
    url = info.get("url", "")

    def update_now():
        if not url:
            messagebox.showerror("Обновление", "В version.json нет ссылки на скачивание.", parent=dlg)
            return
        if not getattr(sys, "frozen", False):
            messagebox.showinfo(
                "Обновление",
                "Автообновление работает только в собранном .exe.\n"
                "При запуске из исходников скачайте вручную:\n" + url, parent=dlg)
            return
        try:
            dlg.grab_release()
        except tk.TclError:
            pass
        dlg.destroy()
        UpdateProgressDialog(root, url)

    btns = ttk.Frame(frm); btns.pack(fill="x")
    ttk.Button(btns, text="Обновить сейчас", command=update_now).pack(side="left")
    ttk.Button(btns, text="Позже", command=dlg.destroy).pack(side="right")


# ─── Окно выбора подписки ───
class SubscriptionDialog(tk.Toplevel):
    def __init__(self, master, on_success):
        super().__init__(master)
        self.title("Оформление подписки")
        self.configure(bg=BG_COLOR)
        self.transient(master); self.grab_set(); self.resizable(False, False)
        self.on_success = on_success
        self.dir_vars = {key: tk.BooleanVar(value=False) for key in SUBSCRIPTION_PRICES}
        self.months_var = tk.IntVar(value=3)
        self.total_var = tk.StringVar(value="0 ₽")
        self.saving_var = tk.StringVar(value="")
        self.lines_var = tk.StringVar(value="")
        self.per_month_var = tk.StringVar(value="")
        self.btn_buy = None

        frm = ttk.Frame(self, padding=16); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Выберите направления и период",
                  font=("", 13, "bold")).pack(anchor="w", pady=(0, 10))

        dir_lf = ttk.LabelFrame(frm, text="Направления", padding=8)
        dir_lf.pack(fill="x", pady=(0, 10))
        for key in SUBSCRIPTION_PRICES:
            ttk.Checkbutton(dir_lf, text=DIRECTIONS_BASE.get(key, {}).get("label", key),
                            variable=self.dir_vars[key],
                            command=self._update_totals).pack(anchor="w", pady=2)

        months_lf = ttk.LabelFrame(frm, text="Период подписки", padding=8)
        months_lf.pack(fill="x", pady=(0, 10))
        months_row = ttk.Frame(months_lf); months_row.pack(fill="x")
        for m in MONTHS_OPTIONS:
            ttk.Radiobutton(months_row, text=f"{m} мес.", variable=self.months_var,
                            value=m, command=self._update_totals).pack(side="left", padx=(0, 12))

        total_lf = ttk.LabelFrame(frm, text="Стоимость", padding=8)
        total_lf.pack(fill="x", pady=(0, 10))
        tk.Label(total_lf, textvariable=self.lines_var, bg=BG_COLOR, fg="#333",
                 justify="left", anchor="w").pack(fill="x")
        ttk.Separator(total_lf, orient="horizontal").pack(fill="x", pady=(6, 4))
        total_row = tk.Frame(total_lf, bg=BG_COLOR); total_row.pack(fill="x")
        tk.Label(total_row, text="ИТОГО:", bg=BG_COLOR, fg=FG_COLOR,
                 font=("", 12, "bold")).pack(side="left")
        tk.Label(total_row, textvariable=self.total_var, bg=BG_COLOR,
                 fg=FG_ACCENT, font=("", 14, "bold")).pack(side="right")
        tk.Label(total_lf, textvariable=self.saving_var, bg=BG_COLOR,
                 fg="#2e7d32", font=("", 10)).pack(anchor="w", pady=(4, 0))
        tk.Label(total_lf, textvariable=self.per_month_var, bg=BG_COLOR,
                 fg="#666", font=("", 9)).pack(anchor="w")

        contact_lf = ttk.LabelFrame(frm, text="Связаться и оплатить", padding=8)
        contact_lf.pack(fill="x", pady=(0, 10))
        contact_row = tk.Frame(contact_lf, bg=BG_COLOR); contact_row.pack(fill="x")
        any_link = False
        if has_link(SITE_URL):
            ttk.Button(contact_row, text="🌐 Перейти на сайт", command=open_site).pack(side="left", padx=(0, 6)); any_link = True
        if has_link(TELEGRAM_URL):
            ttk.Button(contact_row, text="✈ Написать в Telegram", command=open_telegram).pack(side="left", padx=(0, 6)); any_link = True
        if has_link(MAX_URL):
            ttk.Button(contact_row, text="💬 Написать в MAX", command=open_max).pack(side="left", padx=(0, 6)); any_link = True
        if has_link(EMAIL_ADDRESS):
            ttk.Button(contact_row, text="✉ Написать на email", command=open_email).pack(side="left", padx=(0, 6)); any_link = True
        if not any_link:
            tk.Label(contact_lf, text=FALLBACK_CONTACT_TEXT, bg=BG_COLOR,
                     fg="#555", justify="left").pack(anchor="w")
        tk.Label(contact_lf,
                 text="После оплаты вы получите ключ — введите его через кнопку «У меня уже есть ключ».",
                 bg=BG_COLOR, fg="#555", font=("", 9), justify="left").pack(anchor="w", pady=(6, 0))

        btns = ttk.Frame(frm); btns.pack(fill="x", pady=(4, 0))
        btns.columnconfigure(0, weight=1); btns.columnconfigure(1, weight=1)
        self.btn_buy = ttk.Button(btns, text="Скопировать детали заказа", command=self.copy_details)
        self.btn_buy.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ttk.Button(btns, text="У меня уже есть ключ",
                   command=self.have_key).grid(row=0, column=1, sticky="ew", padx=(3, 0))
        ttk.Button(frm, text="Закрыть", command=self.destroy).pack(fill="x", pady=(6, 0))
        self._update_totals()

    def _selected_dirs(self):
        return [k for k, v in self.dir_vars.items() if v.get()]

    def _update_totals(self):
        selected = self._selected_dirs(); months = self.months_var.get()
        if not selected:
            self.lines_var.set("Направления не выбраны.")
            self.total_var.set("0 ₽"); self.saving_var.set(""); self.per_month_var.set("")
            if self.btn_buy is not None: self.btn_buy.state(["disabled"])
            return
        if self.btn_buy is not None: self.btn_buy.state(["!disabled"])
        all_keys = list(SUBSCRIPTION_PRICES.keys())
        if len(selected) == len(all_keys):
            total = ALL_DIRECTIONS_PRICES[months]
            full = sum(SUBSCRIPTION_PRICES[k][months] for k in selected)
            saving = full - total
            self.lines_var.set(
                f"Все направления ({len(all_keys)} шт.), {months} мес.\n"
                f"Обычная цена: {fmt_money(full)} ₽")
            self.total_var.set(f"{fmt_money(total)} ₽")
            self.saving_var.set(f"Экономия: {fmt_money(saving)} ₽")
        else:
            parts = []; total = 0
            for k in selected:
                p = SUBSCRIPTION_PRICES[k][months]; total += p
                label = DIRECTIONS_BASE.get(k, {}).get("label", k)
                parts.append(f"{label}, {months} мес. — {fmt_money(p)} ₽")
            self.lines_var.set("\n".join(parts))
            self.total_var.set(f"{fmt_money(total)} ₽"); self.saving_var.set("")
        per_month = total / months if months else 0
        self.per_month_var.set(f"≈ {fmt_money(per_month)} ₽ в месяц")

    def copy_details(self):
        selected = self._selected_dirs(); months = self.months_var.get()
        if not selected: return
        dirs_text = ", ".join(
            DIRECTIONS_BASE.get(k, {}).get("label", k) for k in selected)
        text = (f"Заказ подписки {APP_TITLE}:\n  Направления: {dirs_text}\n"
                f"  Период: {months} мес.\n  Стоимость: {self.total_var.get()}\n")
        try:
            self.clipboard_clear(); self.clipboard_append(text)
            messagebox.showinfo("Готово",
                                "Детали заказа скопированы в буфер обмена.\n"
                                "Вставьте их в чат при обращении к разработчику.", parent=self)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)

    def have_key(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        ActivationDialog(self.master, on_success=self.on_success)


# ─── Заказ своего направления ───
class CustomDirectionDialog(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Заказ своего направления")
        self.configure(bg=BG_COLOR)
        self.transient(master); self.grab_set(); self.resizable(False, False)
        frm = ttk.Frame(self, padding=20); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Нужно своё направление?",
                  font=("", 14, "bold")).pack(anchor="w", pady=(0, 8))
        _std_labels = ", ".join(d["label"] for d in DIRECTIONS_BASE.values())
        tk.Label(frm, text=(f"Программа поддерживает стандартные направления:\n{_std_labels}.\n\n"
                            "Если у вас есть другое направление — мы можем\n"
                            "разработать его под вас: с собственным прайсом,\n"
                            "расчётом и счётом.\n\n"
                            "Свяжитесь с нами, чтобы обсудить детали и сроки."),
                 bg=BG_COLOR, fg="#333", justify="left", anchor="w",
                 wraplength=440).pack(fill="x", pady=(0, 12))
        contact_lf = ttk.LabelFrame(frm, text="Связаться", padding=8)
        contact_lf.pack(fill="x", pady=(0, 10))
        contact_row = tk.Frame(contact_lf, bg=BG_COLOR); contact_row.pack(fill="x")
        if not build_contact_buttons(contact_row):
            tk.Label(contact_lf, text=FALLBACK_CONTACT_TEXT, bg=BG_COLOR,
                     fg="#555", justify="left").pack(anchor="w")
        ttk.Button(frm, text="Скопировать шаблон сообщения",
                   command=self.copy_template).pack(fill="x", pady=(0, 6))
        ttk.Button(frm, text="Закрыть", command=self.destroy).pack(fill="x")

    def copy_template(self):
        text = (f"Здравствуйте! Хочу заказать разработку направления "
                f"в программе {APP_TITLE}.\n\n"
                "Направление: ____________________\n"
                "Какие работы/услуги нужно учитывать: ____________________\n"
                "Пожелания по расчёту: ____________________\n\n"
                "Свяжитесь со мной, пожалуйста.")
        try:
            self.clipboard_clear(); self.clipboard_append(text)
            messagebox.showinfo("Готово",
                                "Шаблон сообщения скопирован.\nВставьте его в чат или на email.",
                                parent=self)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


# ─── Активация ключа ───
class ActivationDialog(tk.Toplevel):
    def __init__(self, master, on_success):
        super().__init__(master)
        self.title("Активация подписки")
        self.configure(bg=BG_COLOR)
        self.transient(master); self.grab_set(); self.resizable(False, False)
        self.on_success = on_success
        frm = ttk.Frame(self, padding=20); frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="Введите ключ подписки",
                  font=("", 14, "bold")).pack(pady=(0, 8))
        ttk.Label(frm, text=("Ключ вы получили после оплаты подписки.\n"
                             "Ключ содержит направления и срок действия.\n"
                             "Можно вставить из буфера обмена (Ctrl+V) или нажать кнопку ниже."),
                  foreground="#555555", justify="center").pack(pady=(0, 14))
        txt_wrap = tk.Frame(frm, bg=BG_COLOR)
        txt_wrap.pack(fill="both", expand=True, pady=(0, 8))
        self.key_text = tk.Text(txt_wrap, wrap="char", height=5, width=78,
                                font=("Consolas", 10), bg=BG_INPUT, fg=FG_COLOR,
                                insertbackground=FG_COLOR)
        self.key_text.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(txt_wrap, orient="vertical", command=self.key_text.yview)
        sb.pack(side="right", fill="y")
        self.key_text.configure(yscrollcommand=sb.set)
        self.key_text.focus_set()
        self.key_text.bind("<Control-v>", self._paste)
        self.key_text.bind("<Control-V>", self._paste)
        self._menu = tk.Menu(self.key_text, tearoff=0)
        self._menu.add_command(label="Вставить", command=self.paste_from_clipboard)
        self._menu.add_command(label="Очистить", command=self.clear_key)
        self.key_text.bind("<Button-3>", self._show_menu)
        paste_row = ttk.Frame(frm); paste_row.pack(fill="x", pady=(0, 10))
        ttk.Button(paste_row, text="📋 Вставить из буфера",
                   command=self.paste_from_clipboard).pack(side="left")
        ttk.Button(paste_row, text="Очистить", command=self.clear_key).pack(side="left", padx=(6, 0))
        btns = ttk.Frame(frm); btns.pack(fill="x")
        ttk.Button(btns, text="Активировать", command=self.try_activate).pack(side="left")
        ttk.Button(btns, text="Закрыть", command=self.destroy).pack(side="right")

    def _show_menu(self, event):
        try:
            self._menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._menu.grab_release()

    def _paste(self, _event=None):
        self.paste_from_clipboard(); return "break"

    def paste_from_clipboard(self):
        try:
            data = self.clipboard_get()
        except tk.TclError:
            messagebox.showwarning("Активация", "Буфер обмена пуст.", parent=self)
            return
        self.key_text.delete("1.0", "end")
        self.key_text.insert("1.0", data)

    def clear_key(self):
        self.key_text.delete("1.0", "end")

    def try_activate(self):
        raw = self.key_text.get("1.0", "end")
        key = "".join(raw.split())
        if not key:
            messagebox.showwarning("Активация", "Введите ключ", parent=self)
            return
        ok, msg = license_manager.activate_key(key)
        if ok:
            messagebox.showinfo("Активация", msg, parent=self)
            self.on_success(); self.destroy()
        else:
            messagebox.showerror("Активация", msg, parent=self)


# ─── Окно счёта ───
class InvoiceWindow(tk.Toplevel):
    def __init__(self, master, direction, label, text, html, number, date_iso, date_display):
        super().__init__(master)
        self.title(f"Счёт № {number} от {date_display} — {label}")
        self.configure(bg=BG_COLOR); self.transient(master)
        self.direction = direction; self.text = text; self.html = html
        self.number = number; self.date_iso = date_iso
        frm = ttk.Frame(self, padding=10); frm.pack(fill="both", expand=True)
        txt = tk.Text(frm, wrap="word", height=26, width=78,
                      font=("Consolas", 10), bg=BG_INPUT, fg=FG_COLOR)
        txt.pack(fill="both", expand=True); txt.insert("1.0", text); txt.config(state="disabled")
        btns = ttk.Frame(frm); btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Сохранить .txt", command=self.save_txt).pack(side="left", padx=2)
        ttk.Button(btns, text="Печать (HTML)", command=self.open_print).pack(side="left", padx=2)
        ttk.Button(btns, text="Закрыть", command=self.destroy).pack(side="right", padx=2)

    def _default_filename(self, ext):
        return f"Счёт_№{self.number:04d}_от_{self.date_iso}.{ext}"

    def save_txt(self):
        path = filedialog.asksaveasfilename(parent=self, title="Сохранить счёт",
                                             defaultextension=".txt",
                                             initialfile=self._default_filename("txt"),
                                             filetypes=[("Текстовый файл", "*.txt"), ("Все файлы", "*.*")])
        if not path: return
        try:
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write(self.text)
            messagebox.showinfo("Счёт", f"Сохранено:\n{path}", parent=self)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)

    def open_print(self):
        try:
            path = os.path.join(get_invoice_dir(self.direction), self._default_filename("html"))
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.html)
            webbrowser.open("file:///" + path.replace("\\", "/"))
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


# ─── Настройки прайса ───
class SettingsWindow(tk.Toplevel):
    def __init__(self, master, direction, direction_settings, on_save):
        super().__init__(master)
        self.title(f"Настройки прайса — {DIRECTIONS[direction]['label']}")
        self.geometry("560x440"); self.configure(bg=BG_COLOR)
        self.transient(master); self.grab_set()
        self.direction = direction
        self.settings = {k: dict(v) for k, v in direction_settings.items()}
        self.on_save = on_save
        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        self.trees = {}
        for key, title in [("materials", "Материалы"), ("works", "Работы"), ("services", "Услуги")]:
            frame = ttk.Frame(nb, padding=6); nb.add(frame, text=title); self._build_tab(frame, key)
        btns = ttk.Frame(self); btns.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(btns, text="Сохранить", command=self._save).pack(side="right")
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(side="right", padx=(0, 6))

    def _build_tab(self, parent, key):
        parent.rowconfigure(0, weight=1); parent.columnconfigure(0, weight=1)
        tree = ttk.Treeview(parent, columns=("name", "price"), show="headings", height=10)
        tree.heading("name", text="Вид"); tree.heading("price", text="Цена, ₽")
        tree.column("name", width=320); tree.column("price", width=100, anchor="e")
        tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        sb.grid(row=0, column=1, sticky="ns"); tree.configure(yscrollcommand=sb.set)
        tree.bind("<Double-1>", lambda _e, k=key: self._edit(k))
        btns = ttk.Frame(parent); btns.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(btns, text="Добавить", command=lambda: self._add(key)).pack(side="left")
        ttk.Button(btns, text="Изменить", command=lambda: self._edit(key)).pack(side="left", padx=4)
        ttk.Button(btns, text="Удалить", command=lambda: self._delete(key)).pack(side="left")
        self.trees[key] = tree; self._refresh(key)

    def _refresh(self, key):
        tree = self.trees[key]
        for iid in tree.get_children(): tree.delete(iid)
        for name, price in self.settings[key].items():
            tree.insert("", "end", values=(name, f"{price:g}"))

    def _add(self, key):
        result = self._ask("Новая позиция", name="", price=0)
        if result:
            name, price = result; self.settings[key][name] = price; self._refresh(key)

    def _edit(self, key):
        tree = self.trees[key]; sel = tree.selection()
        if not sel: return
        old_name = tree.item(sel[0], "values")[0]
        old_price = float(str(tree.item(sel[0], "values")[1]).replace(",", "."))
        result = self._ask("Изменить позицию", name=old_name, price=old_price)
        if result:
            new_name, new_price = result
            if new_name != old_name: del self.settings[key][old_name]
            self.settings[key][new_name] = new_price; self._refresh(key)

    def _delete(self, key):
        tree = self.trees[key]; sel = tree.selection()
        if not sel: return
        name = tree.item(sel[0], "values")[0]
        if messagebox.askyesno("Удалить", f"Удалить «{name}»?", parent=self):
            self.settings[key].pop(name, None); self._refresh(key)

    def _ask(self, title, name="", price=0):
        dlg = tk.Toplevel(self); dlg.title(title); dlg.configure(bg=BG_COLOR)
        dlg.transient(self); dlg.grab_set(); dlg.resizable(False, False)
        ttk.Label(dlg, text="Вид:").grid(row=0, column=0, padx=10, pady=(10, 4), sticky="w")
        name_var = tk.StringVar(value=name)
        name_e = ttk.Entry(dlg, textvariable=name_var, width=32)
        name_e.grid(row=0, column=1, padx=(0, 10), pady=(10, 4), sticky="ew")
        ttk.Label(dlg, text="Цена, ₽:").grid(row=1, column=0, padx=10, pady=4, sticky="w")
        price_var = tk.StringVar(value=f"{price:g}" if price else "")
        ttk.Entry(dlg, textvariable=price_var, width=32).grid(
            row=1, column=1, padx=(0, 10), pady=4, sticky="ew")
        result = {"value": None}

        def ok():
            n = name_var.get().strip()
            try: p = float(price_var.get().replace(",", "."))
            except ValueError:
                messagebox.showerror("Ошибка", "Цена должна быть числом", parent=dlg); return
            if not n:
                messagebox.showerror("Ошибка", "Введите название", parent=dlg); return
            result["value"] = (n, p); dlg.destroy()

        btns = ttk.Frame(dlg); btns.grid(row=2, column=0, columnspan=2, padx=10, pady=10, sticky="e")
        ttk.Button(btns, text="OK", command=ok).pack(side="right")
        ttk.Button(btns, text="Отмена", command=dlg.destroy).pack(side="right", padx=(0, 6))
        name_e.focus_set(); dlg.wait_window(); return result["value"]

    def _save(self):
        if not license_manager.can_work(self.direction):
            messagebox.showwarning("Подписка",
                f"Направление «{DIRECTIONS[self.direction]['label']}» не входит в вашу подписку.\n"
                "Оформите подписку в главном меню программы.", parent=self)
            return
        self.on_save(self.settings); self.destroy()


# ─── Окно направления ───
class DirectionWindow(tk.Toplevel):
    def __init__(self, master, direction, all_settings):
        super().__init__(master)
        self.direction = direction
        self.label = DIRECTIONS[direction]["label"]
        self.default_material_unit = DIRECTIONS[direction]["default_material_unit"]
        self.all_settings = all_settings
        self.settings = all_settings[direction]
        self.items = []
        self.title(f"{APP_TITLE} — {self.label}")
        self.configure(bg=BG_COLOR); self.minsize(680, 560)
        last = load_last_client(direction)
        self.client_var = tk.StringVar(value=last.get("client", ""))
        self.phone_var = tk.StringVar(value=last.get("phone", ""))
        self.cat_var = tk.StringVar(value="Работа")
        self.pos_var = tk.StringVar(); self.qty_var = tk.StringVar(value="1")
        self.unit_var = tk.StringVar(value="шт")
        self.price_display_var = tk.StringVar(value="—")
        self.total_var = tk.StringVar(value="0,00 ₽")
        for v in (self.cat_var, self.pos_var):
            v.trace_add("write", lambda *_: self._on_change_cat_or_pos())
        self._build_ui(); self._on_change_cat()

    def _build_ui(self):
        outer = ttk.Frame(self, padding=12); outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1); outer.rowconfigure(3, weight=1)
        cf = ttk.Frame(outer); cf.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        cf.columnconfigure(1, weight=1); cf.columnconfigure(3, weight=1)
        ttk.Label(cf, text="Клиент:").grid(row=0, column=0, sticky="w")
        ttk.Entry(cf, textvariable=self.client_var).grid(row=0, column=1, sticky="ew", padx=(4, 12))
        ttk.Label(cf, text="Телефон:").grid(row=0, column=2, sticky="w")
        ttk.Entry(cf, textvariable=self.phone_var).grid(row=0, column=3, sticky="ew", padx=(4, 0))
        add_lf = ttk.LabelFrame(outer, text="Добавить позицию", padding=8)
        add_lf.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        add_lf.columnconfigure(1, weight=1); add_lf.columnconfigure(3, weight=1)
        ttk.Label(add_lf, text="Категория:").grid(row=0, column=0, sticky="w")
        self.cat_cb = ttk.Combobox(add_lf, textvariable=self.cat_var,
                                   values=[lbl for lbl, _ in CATEGORIES],
                                   state="readonly", width=12)
        self.cat_cb.grid(row=0, column=1, sticky="w", padx=(4, 12))
        ttk.Label(add_lf, text="Позиция:").grid(row=0, column=2, sticky="w")
        self.pos_cb = ttk.Combobox(add_lf, textvariable=self.pos_var, state="readonly")
        self.pos_cb.grid(row=0, column=3, sticky="ew", padx=(4, 0))
        ttk.Label(add_lf, text="Количество:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        qty_wrap = ttk.Frame(add_lf); qty_wrap.grid(row=1, column=1, sticky="w", padx=(4, 12), pady=(6, 0))
        self.qty_spin = ttk.Spinbox(qty_wrap, from_=0.0, to=10000.0, increment=1.0,
                                    textvariable=self.qty_var, width=8)
        self.qty_spin.pack(side="left")
        self.unit_frame = ttk.Frame(add_lf)
        self.unit_frame.grid(row=1, column=2, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(self.unit_frame, text="Единица:").pack(side="left")
        ttk.Radiobutton(self.unit_frame, text="шт", variable=self.unit_var, value="шт",
                        command=self._update_price_display).pack(side="left", padx=(6, 0))
        ttk.Radiobutton(self.unit_frame, text="см (длина)", variable=self.unit_var, value="см",
                        command=self._update_price_display).pack(side="left", padx=(6, 0))
        ttk.Label(add_lf, text="Цена:").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Label(add_lf, textvariable=self.price_display_var, foreground=FG_ACCENT,
                  font=("", 11, "bold")).grid(row=2, column=1, sticky="w", padx=(4, 12), pady=(6, 0))
        ttk.Label(add_lf, text="(подставляется из прайса)", foreground="#666666").grid(
            row=2, column=2, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(add_lf, text="+ Добавить в заказ", command=self.add_item).grid(
            row=3, column=0, columnspan=4, sticky="ew", pady=(8, 0))
        table_lf = ttk.LabelFrame(outer, text="Заказ", padding=8)
        table_lf.grid(row=3, column=0, sticky="nsew")
        table_lf.rowconfigure(0, weight=1); table_lf.columnconfigure(0, weight=1)
        cols = ("cat", "name", "qty", "price", "sum")
        self.tree = ttk.Treeview(table_lf, columns=cols, show="headings", height=8)
        headings = {"cat": ("Категория", 100, "w"), "name": ("Наименование", 240, "w"),
                    "qty": ("Кол-во", 90, "e"), "price": ("Цена", 110, "e"), "sum": ("Сумма", 110, "e")}
        for c in cols:
            text, width, anchor = headings[c]
            self.tree.heading(c, text=text); self.tree.column(c, width=width, anchor=anchor)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(table_lf, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns"); self.tree.configure(yscrollcommand=sb.set)
        tbtns = ttk.Frame(table_lf); tbtns.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(tbtns, text="Удалить строку", command=self.delete_selected).pack(side="left")
        ttk.Button(tbtns, text="Очистить заказ", command=self.clear_all).pack(side="left", padx=(6, 0))
        ttk.Label(tbtns, text="ИТОГО:", font=("", 12, "bold")).pack(side="left", padx=(20, 0))
        ttk.Label(tbtns, textvariable=self.total_var, font=("", 14, "bold"),
                  foreground=FG_ACCENT).pack(side="left", padx=(6, 0))
        bottom = ttk.Frame(outer); bottom.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        bottom.columnconfigure(0, weight=1); bottom.columnconfigure(1, weight=1)
        ttk.Button(bottom, text="Настройки прайса…", command=self.open_settings).grid(
            row=0, column=0, sticky="ew", padx=(0, 3))
        ttk.Button(bottom, text="Счёт", command=self.make_invoice).grid(
            row=0, column=1, sticky="ew", padx=(3, 0))

    def _on_change_cat_or_pos(self):
        cat_key = CAT_BY_LABEL.get(self.cat_var.get(), "works")
        items = list(self.settings[cat_key].keys())
        self.pos_cb["values"] = items
        if not items: self.pos_var.set("")
        elif self.pos_var.get() not in items: self.pos_var.set(items[0])
        if cat_key == "materials":
            self.unit_frame.grid()
            if self.unit_var.get() not in ("шт", "см"): self.unit_var.set(self.default_material_unit)
        else:
            self.unit_frame.grid_remove(); self.unit_var.set("шт")
        self._update_price_display()

    def _update_price_display(self):
        cat_key = CAT_BY_LABEL.get(self.cat_var.get(), "works")
        name = self.pos_var.get()
        if not name or name not in self.settings[cat_key]:
            self.price_display_var.set("—"); return
        price = self.settings[cat_key][name]
        if cat_key == "materials" and self.unit_var.get() == "см":
            self.price_display_var.set(f"{fmt_money(price)} ₽/м")
        else:
            self.price_display_var.set(f"{fmt_money(price)} ₽")

    def _on_change_cat(self):
        self._on_change_cat_or_pos()

    @staticmethod
    def _f(s, default=0.0):
        try: return float(str(s).replace(",", "."))
        except ValueError: return default

    def add_item(self):
        if not license_manager.can_work(self.direction):
            messagebox.showwarning("Режим просмотра",
                f"Направление «{self.label}» не активно.\n"
                "Добавление позиций и выставление счёта недоступны.\n"
                "Оформите или продлите подписку в главном меню.", parent=self)
            return
        cat_key = CAT_BY_LABEL.get(self.cat_var.get()); name = self.pos_var.get()
        if not cat_key or not name:
            messagebox.showwarning("Заказ", "Выберите категорию и позицию.", parent=self); return
        if name not in self.settings[cat_key]:
            messagebox.showwarning("Заказ", "Позиция отсутствует в прайсе.", parent=self); return
        qty = self._f(self.qty_var.get(), 0.0)
        if qty <= 0:
            messagebox.showwarning("Заказ", "Количество должно быть больше нуля.", parent=self); return
        unit = self.unit_var.get() if cat_key == "materials" else "шт"
        price = self.settings[cat_key][name]
        for it in self.items:
            if (it["category"] == cat_key and it["name"] == name
                    and it["unit"] == unit and abs(it["price"] - price) < 1e-9):
                it["qty"] += qty; break
        else:
            self.items.append({"category": cat_key, "name": name,
                               "qty": qty, "unit": unit, "price": price})
        self.qty_var.set("1"); self._render_items()

    def _render_items(self):
        for iid in self.tree.get_children(): self.tree.delete(iid)
        for i, it in enumerate(self.items):
            qty_str = f"{fmt_qty(it['qty'])} {it['unit']}"
            price_str = (f"{fmt_money(it['price'])} ₽/м" if it["unit"] == "см"
                         else f"{fmt_money(it['price'])} ₽")
            sum_str = f"{fmt_money(item_sum(it))} ₽"
            self.tree.insert("", "end", iid=str(i),
                             values=(LABEL_BY_CAT[it["category"]], it["name"],
                                     qty_str, price_str, sum_str))
        total = sum(item_sum(it) for it in self.items)
        self.total_var.set(f"{fmt_money(total)} ₽")

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel: return
        idx = int(sel[0])
        if 0 <= idx < len(self.items):
            del self.items[idx]; self._render_items()

    def clear_all(self):
        if not self.items: return
        if messagebox.askyesno("Очистить заказ", "Удалить все позиции из заказа?", parent=self):
            self.items.clear(); self._render_items()

    def open_settings(self):
        SettingsWindow(self, self.direction, self.settings, self._on_settings_saved)

    def _on_settings_saved(self, new_settings):
        self.settings = new_settings
        self.all_settings[self.direction] = new_settings
        save_settings(self.all_settings)
        self.pos_var.set(""); self._on_change_cat_or_pos()

    def make_invoice(self):
        if not license_manager.can_work(self.direction):
            messagebox.showwarning("Режим просмотра",
                f"Направление «{self.label}» не активно.\n"
                "Выставление счёта недоступно.\n"
                "Оформите или продлите подписку в главном меню.", parent=self)
            return
        if not self.items:
            messagebox.showwarning("Счёт", "Заказ пуст — добавьте хотя бы одну позицию.", parent=self)
            return
        client = self.client_var.get().strip(); phone = self.phone_var.get().strip()
        number = next_invoice_number(self.direction)
        now = datetime.now()
        date_iso = now.strftime("%Y-%m-%d"); date_display = now.strftime("%d.%m.%Y")
        save_last_client(self.direction, client, phone)
        total = sum(item_sum(it) for it in self.items)
        text = self._build_invoice_text(number, date_display, client, phone, total)
        html = self._build_invoice_html(number, date_display, client, phone, total)
        InvoiceWindow(self, self.direction, self.label, text, html, number, date_iso, date_display)

    def _sections_for_invoice(self):
        sections = []
        for lbl, cat in [("Работы", "works"), ("Материалы", "materials"), ("Услуги", "services")]:
            rows = []
            for it in self.items:
                if it["category"] != cat: continue
                qty_str = f"{fmt_qty(it['qty'])} {it['unit']}"
                price_str = (f"{fmt_money(it['price'])} ₽/м" if it["unit"] == "см"
                             else f"{fmt_money(it['price'])} ₽")
                sum_str = f"{fmt_money(item_sum(it))} ₽"
                rows.append((it["name"], qty_str, price_str, sum_str))
            if rows: sections.append((lbl, rows))
        return sections

    def _build_invoice_text(self, number, date, client, phone, total):
        sections = self._sections_for_invoice()
        L = [f"{COMPANY_NAME} · {self.label}", "",
             f"СЧЁТ НА ОПЛАТУ № {number} от {date}", "",
             f"Исполнитель: {COMPANY_NAME}",
             f"Клиент:      {client or '____________________________'}",
             f"Телефон:     {phone or '____________________________'}", "",
             "=" * 60]
        for title, rows in sections:
            L.append(f"{title}:")
            for name, qty_str, price_str, sum_str in rows:
                L.append(f"  {name}"); L.append(f"    {qty_str} × {price_str} = {sum_str}")
            L.append("")
        L.append("=" * 60); L.append(f"{'ИТОГО:':>50} {fmt_money(total)} ₽")
        L.append("=" * 60); L.append(""); L.append("Спасибо за заказ!")
        return "\n".join(L)

    def _build_invoice_html(self, number, date, client, phone, total):
        sections = self._sections_for_invoice()
        rows = []
        for title, items in sections:
            rows.append(f'<tr class="section"><td colspan="4">{html_escape(title)}</td></tr>')
            for name, qty_str, price_str, sum_str in items:
                rows.append("<tr>" f"<td>{html_escape(name)}</td>"
                            f"<td>{html_escape(qty_str)}</td>"
                            f'<td class="num">{html_escape(price_str)}</td>'
                            f'<td class="num">{html_escape(sum_str)}</td>' "</tr>")
        rows_joined = "\n".join(rows)
        client_html = html_escape(client) if client else "&nbsp;"
        phone_html = html_escape(phone) if phone else "&nbsp;"
        return f"""<!DOCTYPE html>
<html lang="ru">
<head><meta charset="UTF-8">
<title>Счёт № {number} от {date} — {html_escape(self.label)}</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; max-width: 780px; margin: 30px auto; color: #222; }}
  h1 {{ text-align: center; font-size: 26px; margin: 0 0 6px; }}
  .sub {{ text-align: center; color: #666; margin-bottom: 24px; }}
  .info div {{ margin: 3px 0; }}
  .info {{ margin-bottom: 20px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 10px 0 20px; }}
  th, td {{ padding: 8px 10px; border-bottom: 1px solid #ccc; text-align: left; }}
  th {{ background: #f0f0f0; }}
  td.num {{ text-align: right; white-space: nowrap; }}
  tr.section td {{ background: #fafafa; font-weight: 600; padding-top: 12px; }}
  tr.total td {{ font-weight: 700; font-size: 17px; background: #f5f5f5;
                 border-top: 2px solid #333; border-bottom: 2px solid #333; }}
  .footer {{ margin-top: 30px; text-align: center; color: #555; font-style: italic; }}
  @media print {{ body {{ margin: 10mm; }} }}
</style></head>
<body>
<h1>Счёт на оплату</h1>
<div class="sub">{html_escape(COMPANY_NAME)} · {html_escape(self.label)} · № {number} от {date}</div>
<div class="info">
  <div><strong>Исполнитель:</strong> {html_escape(COMPANY_NAME)}</div>
  <div><strong>Клиент:</strong> {client_html}</div>
  <div><strong>Телефон:</strong> {phone_html}</div>
</div>
<table>
  <thead><tr><th>Наименование</th><th>Кол-во</th><th>Цена</th><th>Сумма</th></tr></thead>
  <tbody>
{rows_joined}
    <tr class="total"><td colspan="3">ИТОГО</td>
      <td class="num">{html_escape(fmt_money(total))} ₽</td></tr>
  </tbody>
</table>
<div class="footer">Спасибо за заказ!</div>
</body></html>
"""


# ─── Главное меню ───
class MainMenu:
    def __init__(self, root):
        self.root = root
        self.settings = load_settings()
        self.windows = {}
        self.direction_buttons = {}
        root.title(f"{APP_TITLE} v{updater.APP_VERSION}")
        root.configure(bg=BG_COLOR)
        root.geometry("460x720"); root.minsize(440, 680)
        self.banner = tk.Frame(root, pady=10); self.banner.pack(fill="x")
        self.banner_label = tk.Label(self.banner, text="", bg=self.banner["bg"],
                                     fg="#222", wraplength=340, justify="left", anchor="w")
        self.banner_label.pack(side="left", padx=10, fill="x", expand=True)
        self.banner_btn = tk.Button(self.banner, text="", command=self.open_subscription_dialog)
        self.banner_btn.pack(side="right", padx=10)
        header = ttk.Frame(root, padding=(20, 16, 20, 8)); header.pack(fill="x")
        ttk.Label(header, text=APP_TITLE, font=("", 24, "bold")).pack()
        ttk.Label(header, text=APP_TAGLINE, foreground="#555555").pack(pady=(2, 0))
        ttk.Separator(root, orient="horizontal").pack(fill="x", padx=30, pady=(10, 14))
        ttk.Label(root, text="Выберите направление", foreground="#333333").pack(pady=(0, 12))
        btns = ttk.Frame(root, padding=(40, 0, 40, 0)); btns.pack(fill="x")
        for key in DIRECTIONS:
            label = DIRECTIONS[key]["label"]
            btn = ttk.Button(btns, text=label, width=34,
                             command=lambda k=key: self.open_direction(k))
            btn.pack(pady=8, fill="x", ipady=6)
            self.direction_buttons[key] = btn
        prices_btn = ttk.Frame(root, padding=(40, 10, 40, 0)); prices_btn.pack(fill="x")
        ttk.Button(prices_btn, text="Тарифы и оформление подписки",
                   command=self.open_subscription_dialog).pack(fill="x", ipady=4)
        ttk.Button(prices_btn, text="Заказать своё направление",
                   command=self.open_custom_direction_dialog).pack(fill="x", ipady=4, pady=(6, 0))
        contacts_row = tk.Frame(root, bg=BG_COLOR)
        contacts_row.pack(fill="x", padx=40, pady=(12, 0))
        tk.Label(contacts_row, text="Связаться:", bg=BG_COLOR, fg="#555",
                 font=("", 9)).pack(side="left", padx=(0, 8))
        if not build_contact_buttons(contacts_row):
            tk.Label(contacts_row, text="(контакты не настроены)",
                     bg=BG_COLOR, fg="#999", font=("", 9)).pack(side="left")
        footer = ttk.Frame(root, padding=(20, 16, 20, 20)); footer.pack(fill="x", side="bottom")
        ttk.Button(footer, text="Проверить обновления",
                   command=lambda: check_updates_ui(self.root, silent=False)).pack(fill="x")
        self.refresh_banner()
        license_manager.touch_license()
        self.root.after(1000, lambda: check_updates_ui(self.root, silent=True))

    def refresh_banner(self):
        status = license_manager.get_status()
        state = status["state"]
        dirs = status.get("directions", [])
        custom = status.get("custom_directions", [])
        dir_names = [DIRECTIONS[d]["label"] for d in dirs if d in DIRECTIONS]
        if state == "trial":
            bg = "#DFF5D8"
            text = (f"Пробный период: осталось {status['days_left']} дн.\nДоступны все направления.")
            btn_text = "Купить подписку"; cmd = self.open_subscription_dialog
        elif state == "paid":
            bg = "#DFF5D8"; lines = [status["message"] + "."]
            if dir_names: lines.append("Направления: " + ", ".join(dir_names))
            if custom: lines.append("По договоренности: " + ", ".join(custom))
            text = "\n".join(lines); btn_text = "Продлить"; cmd = self.open_subscription_dialog
        elif state == "trial_expired":
            bg = "#FFE6CC"
            text = "Пробный период истёк.\nДанные сохранены, работа в режиме просмотра."
            btn_text = "Купить"; cmd = self.open_subscription_dialog
        elif state == "paid_expired":
            bg = "#FFE6CC"
            text = f"{status['message']}.\nДанные сохранены, работа в режиме просмотра."
            btn_text = "Продлить"; cmd = self.open_subscription_dialog
        elif state == "inactive":
            bg = "#FFCCCC"
            text = "Программа не активирована.\nДанные доступны в режиме просмотра."
            btn_text = "Активировать"; cmd = self.open_activation
        else:
            bg = "#FFCCCC"; text = status.get("message", "Ошибка лицензии")
            btn_text = "Ввести ключ"; cmd = self.open_activation
        self.banner.configure(bg=bg)
        self.banner_label.configure(bg=bg, text=text)
        self.banner_btn.configure(bg=bg, text=btn_text, command=cmd)
        for key, btn in self.direction_buttons.items():
            base_label = DIRECTIONS[key]["label"]
            is_active = (state == "trial") or (key in dirs) or (key in custom)
            if state in ("trial", "paid") and is_active:
                btn.configure(text=base_label); btn.pack(pady=8, fill="x", ipady=6)
            elif state in ("trial_expired", "paid_expired", "inactive"):
                btn.configure(text=f"{base_label}  (просмотр)")
                btn.pack(pady=8, fill="x", ipady=6)
            else:
                btn.pack_forget()

    def open_subscription_dialog(self):
        SubscriptionDialog(self.root, on_success=self.refresh_banner)

    def open_custom_direction_dialog(self):
        CustomDirectionDialog(self.root)

    def open_activation(self):
        ActivationDialog(self.root, on_success=self.refresh_banner)

    def open_direction(self, key):
        w = self.windows.get(key)
        if w is not None:
            try:
                if w.winfo_exists():
                    w.lift(); w.focus_force(); return
            except tk.TclError:
                pass
        w = DirectionWindow(self.root, key, self.settings)
        self.windows[key] = w
        if not license_manager.can_work(key):
            state = license_manager.get_status()["state"]
            if state == "trial_expired":
                msg = ("Пробный период истёк.\nОкно открыто в режиме просмотра — "
                       "данные сохранены, но добавление позиций и счёт недоступны.\n"
                       "Оформите подписку в главном меню.")
            elif state == "paid_expired":
                msg = ("Подписка истекла.\nОкно открыто в режиме просмотра — "
                       "данные сохранены, но работа заблокирована до продления.\n"
                       "Продлите её в главном меню.")
            elif state == "inactive":
                msg = ("Программа не активирована.\nОкно открыто в режиме просмотра. "
                       "Введите ключ в главном меню.")
            else:
                msg = (f"Направление «{DIRECTIONS[key]['label']}» не оплачено.\n"
                       "Окно открыто в режиме просмотра.")
            messagebox.showinfo("Режим просмотра", msg, parent=self.root)


if __name__ == "__main__":
    root = tk.Tk()
    setup_styles(root)
    MainMenu(root)
    root.mainloop()