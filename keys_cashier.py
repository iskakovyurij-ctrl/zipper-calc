"""Кассир для выдачи ключей активации.

Открывает keys_inventory.csv, позволяет найти свободный ключ,
скопировать его в буфер обмена и пометить проданным.

Запуск:
    py keys_cashier.py
"""
import os
import csv
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime

# ─── Цвета (в стиле основного приложения) ───
BG_COLOR          = "#A8E4A0"
BG_INPUT          = "#FFFFFF"
BG_BUTTON         = "#E8DDC8"
BG_BUTTON_ACTIVE  = "#D8CCB3"
FG_COLOR          = "#222222"
FG_ACCENT         = "#0066cc"
SEPARATOR_COLOR   = "#AAAAAA"

# ─── Пути ───
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(BASE_DIR, "keys_inventory.csv")
SETTINGS_FILE = os.path.join(BASE_DIR, "keys_cashier_settings.json")

FIELDNAMES = [
    "id", "bundle", "period_months", "directions", "custom_directions",
    "key", "issued_at", "expires_at", "status", "sold_to", "sold_at",
    "price_rub", "notes",
]

# Русские названия наборов (в CSV остаются английские ключи)
BUNDLE_LABELS = {
    "repair":                 "Ремонт обуви",
    "keys":                   "Дубликаты ключей",
    "embroidery":             "Вышивка",
    "pair_repair_keys":       "Ремонт обуви + Ключи",
    "pair_repair_embroidery": "Ремонт обуви + Вышивка",
    "pair_keys_embroidery":   "Ключи + Вышивка",
    "all_three":              "Все три направления",
    "custom":                 "Своё направление",
    # Кастомные направления (появятся в CSV, когда добавите в generate_keys.py)
    "furniture":              "Ремонт мебели",
    "curtains":               "Шторы",
}
BUNDLE_LABELS_BY_RU = {v: k for k, v in BUNDLE_LABELS.items()}


def bundle_ru(key):
    """Английский ключ → русское название (для отображения)."""
    if not key:
        return ""
    return BUNDLE_LABELS.get(key, key)


def bundle_key(ru_or_key):
    """Русское название → английский ключ (для внутренних сравнений)."""
    if not ru_or_key:
        return ""
    return BUNDLE_LABELS_BY_RU.get(ru_or_key, ru_or_key)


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
    style.configure("TCombobox", fieldbackground=BG_INPUT, background=BG_COLOR,
                    foreground=FG_COLOR, arrowcolor=FG_COLOR)
    style.map("TCombobox",
              fieldbackground=[("readonly", BG_INPUT)],
              selectbackground=[("readonly", BG_INPUT)],
              selectforeground=[("readonly", FG_COLOR)])
    style.configure("TButton", background=BG_BUTTON, foreground=FG_COLOR, borderwidth=1)
    style.map("TButton", background=[("active", BG_BUTTON_ACTIVE)])
    style.configure("Treeview", background=BG_INPUT, fieldbackground=BG_INPUT,
                    foreground=FG_COLOR, rowheight=24)
    style.configure("Treeview.Heading", background=BG_BUTTON, foreground=FG_COLOR)
    style.configure("TNotebook", background=BG_COLOR, borderwidth=0)
    style.configure("TNotebook.Tab", background=BG_BUTTON, foreground=FG_COLOR, padding=(12, 5))
    style.map("TNotebook.Tab", background=[("selected", BG_INPUT)])
    style.configure("TSeparator", background=SEPARATOR_COLOR)


def fmt_money(v):
    try:
        v = float(v)
        return f"{v:,.2f}".replace(",", " ").replace(".", ",")
    except (ValueError, TypeError):
        return ""


# ─── Работа с CSV ───
def load_csv(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            return list(reader)
    except Exception:
        return []


def save_csv(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


# ─── Диалог продажи ───
class SellDialog(tk.Toplevel):
    def __init__(self, master, row, on_confirm):
        super().__init__(master)
        self.title(f"Продажа ключа #{row['id']}")
        self.configure(bg=BG_COLOR)
        self.transient(master)
        self.grab_set()
        self.resizable(False, False)
        self.row = row
        self.on_confirm = on_confirm

        frm = ttk.Frame(self, padding=16)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text=f"Ключ #{row['id']}  ({bundle_ru(row['bundle'])}, {row['period_months']} мес.)",
                  font=("", 12, "bold")).pack(anchor="w", pady=(0, 10))

        # Префикс ключа (для контроля, что нужный)
        key_preview = row["key"][:50] + "…" if len(row["key"]) > 50 else row["key"]
        tk.Label(frm, text=key_preview, bg=BG_COLOR, fg="#555",
                 font=("Consolas", 9), justify="left").pack(anchor="w", pady=(0, 10))

        form = ttk.Frame(frm)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Кому (имя / телефон):").grid(row=0, column=0, sticky="w", pady=2)
        self.sold_to_var = tk.StringVar()
        e_to = ttk.Entry(form, textvariable=self.sold_to_var, width=42)
        e_to.grid(row=0, column=1, sticky="ew", pady=2, padx=(6, 0))

        ttk.Label(form, text="Цена, ₽:").grid(row=1, column=0, sticky="w", pady=2)
        self.price_var = tk.StringVar(value=str(row.get("price_rub", "") or ""))
        ttk.Entry(form, textvariable=self.price_var, width=42).grid(row=1, column=1, sticky="ew", pady=2, padx=(6, 0))

        ttk.Label(form, text="Заметки:").grid(row=2, column=0, sticky="w", pady=2)
        self.notes_var = tk.StringVar(value=row.get("notes", "") or "")
        ttk.Entry(form, textvariable=self.notes_var, width=42).grid(row=2, column=1, sticky="ew", pady=2, padx=(6, 0))

        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(12, 0))
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)
        ttk.Button(btns, text="✓ Продать и скопировать ключ",
                   command=self.confirm).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ttk.Button(btns, text="Отмена",
                   command=self.destroy).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        e_to.focus_set()

    def confirm(self):
        sold_to = self.sold_to_var.get().strip()
        if not sold_to:
            messagebox.showwarning("Продажа", "Укажите, кому продан ключ.", parent=self)
            return
        self.on_confirm(sold_to,
                        self.price_var.get().strip(),
                        self.notes_var.get().strip())
        self.destroy()


# ─── Просмотр ключа ───
class ViewKeyDialog(tk.Toplevel):
    def __init__(self, master, row):
        super().__init__(master)
        self.title(f"Ключ #{row['id']}")
        self.configure(bg=BG_COLOR)
        self.transient(master)
        self.grab_set()
        self.resizable(False, False)
        self.row = row

        frm = ttk.Frame(self, padding=16)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text=f"Набор: {bundle_ru(row['bundle'])} · период: {row['period_months']} мес. · "
                            f"статус: {row['status']}",
                  font=("", 10)).pack(anchor="w", pady=(0, 8))

        tk.Text(frm, height=5, width=80, wrap="char", bg=BG_INPUT, fg=FG_COLOR,
                font=("Consolas", 9)).pack(fill="both", expand=True)
        # Вставляем полный ключ
        txt = frm.winfo_children()[-1]
        txt.insert("1.0", row["key"])
        txt.config(state="disabled")

        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="📋 Скопировать",
                   command=self.copy).pack(side="left")
        ttk.Button(btns, text="Закрыть", command=self.destroy).pack(side="right")

    def copy(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.row["key"])
            messagebox.showinfo("Готово", "Ключ скопирован в буфер.", parent=self)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


# ─── Основное окно ───
class CashierApp:
    def __init__(self, root):
        self.root = root
        self.rows = load_csv(CSV_FILE)
        self.filtered_rows = []
        self.selected_row_id = None

        root.title("Кассир ключей · MasterPro")
        root.configure(bg=BG_COLOR)
        root.geometry("1040x680")
        root.minsize(900, 600)

        # Верхняя панель
        header = ttk.Frame(root, padding=(16, 12, 16, 8))
        header.pack(fill="x")
        ttk.Label(header, text="Кассир ключей", font=("", 18, "bold")).pack(side="left")
        ttk.Label(header, text=f"  ·  {os.path.basename(CSV_FILE)}",
                  foreground="#555").pack(side="left")
        ttk.Button(header, text="📂 Открыть CSV",
                   command=self.open_csv_in_os).pack(side="right")
        ttk.Button(header, text="🔄 Обновить",
                   command=self.reload_csv).pack(side="right", padx=(0, 6))

        # Вкладки
        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=10, pady=(4, 10))

        self._build_sell_tab(nb)
        self._build_inventory_tab(nb)
        self._build_stats_tab(nb)

        self.refresh_all()

    # ─── Вкладка «Продажа» ───
    def _build_sell_tab(self, nb):
        frm = ttk.Frame(nb, padding=12)
        nb.add(frm, text="Продажа")

        ttk.Label(frm, text="Выберите набор и период — получите свободный ключ",
                  font=("", 11, "bold")).pack(anchor="w", pady=(0, 12))

        # Фильтры
        filter_row = ttk.Frame(frm)
        filter_row.pack(fill="x", pady=(0, 12))

        ttk.Label(filter_row, text="Набор:").pack(side="left")
        self.sell_bundle_var = tk.StringVar()
        self.sell_bundle_cb = ttk.Combobox(filter_row, textvariable=self.sell_bundle_var,
                                           state="readonly", width=22)
        self.sell_bundle_cb.pack(side="left", padx=(6, 20))
        self.sell_bundle_cb.bind("<<ComboboxSelected>>", lambda *_: self._update_sell_preview())

        ttk.Label(filter_row, text="Период:").pack(side="left")
        self.sell_period_var = tk.StringVar()
        self.sell_period_cb = ttk.Combobox(filter_row, textvariable=self.sell_period_var,
                                           state="readonly", width=8)
        self.sell_period_cb.pack(side="left", padx=(6, 20))
        self.sell_period_cb.bind("<<ComboboxSelected>>", lambda *_: self._update_sell_preview())

        # Блок с превью ключа
        prev_lf = ttk.LabelFrame(frm, text="Следующий свободный ключ", padding=12)
        prev_lf.pack(fill="x", pady=(0, 12))

        self.sell_preview_var = tk.StringVar(value="—")
        tk.Label(prev_lf, textvariable=self.sell_preview_var,
                 bg=BG_COLOR, fg="#222", font=("Consolas", 9),
                 justify="left", anchor="w", wraplength=900).pack(fill="x")

        self.sell_info_var = tk.StringVar(value="")
        tk.Label(prev_lf, textvariable=self.sell_info_var,
                 bg=BG_COLOR, fg="#555", font=("", 9)).pack(anchor="w", pady=(6, 0))

        # Кнопки
        btns = ttk.Frame(frm)
        btns.pack(fill="x")
        ttk.Button(btns, text="📋 Скопировать ключ",
                   command=self.sell_copy_key).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="✓ Продать этот ключ…",
                   command=self.sell_this_key).pack(side="left")
        ttk.Button(btns, text="Просмотреть все…",
                   command=lambda: self.sell_copy_key(show_full=True)).pack(side="left", padx=(8, 0))

        # Инструкция
        instr = ("1. Выберите набор (bundle) и период.\n"
                 "2. В поле выше появится первый свободный ключ.\n"
                 "3. Нажмите «Скопировать» — ключ в буфере обмена.\n"
                 "4. Нажмите «Продать» — укажете покупателя и цену, ключ автоматически "
                 "скопируется и будет помечен как проданный.\n"
                 "5. Отправьте ключ покупателю (в чат или на email).")
        tk.Label(frm, text=instr, bg=BG_COLOR, fg="#555",
                 justify="left", anchor="w").pack(fill="x", pady=(16, 0))

    def _update_sell_preview(self):
        bundle = bundle_key(self.sell_bundle_var.get())
        period = self.sell_period_var.get()
        if not bundle or not period:
            self.sell_preview_var.set("—")
            self.sell_info_var.set("")
            return
        try:
            period_int = int(period)
        except ValueError:
            return

        free = [r for r in self.rows
                if r["bundle"] == bundle
                and r["period_months"] == str(period_int)
                and r["status"] == "free"]

        if not free:
            self.sell_preview_var.set("Нет свободных ключей для выбранного набора/периода.")
            self.sell_info_var.set("")
            return

        row = free[0]
        preview = row["key"][:60] + "…" if len(row["key"]) > 60 else row["key"]
        self.sell_preview_var.set(preview)
        self.sell_info_var.set(
            f"id: {row['id']} · цена: {fmt_money(row['price_rub'])} ₽ · "
            f"истекает: {row['expires_at'][:10]} · "
            f"свободно: {len(free)} шт."
        )

    def sell_copy_key(self, show_full=False):
        row = self._get_sell_key_row()
        if not row:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(row["key"])
            if show_full:
                ViewKeyDialog(self.root, row)
            else:
                messagebox.showinfo("Готово",
                                    f"Ключ #{row['id']} скопирован в буфер.\n"
                                    f"Можете вставить его в чат или на email.",
                                    parent=self.root)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def _get_sell_key_row(self):
        bundle = bundle_key(self.sell_bundle_var.get())
        period = self.sell_period_var.get()
        if not bundle or not period:
            return None
        try:
            period_int = int(period)
        except ValueError:
            return None
        for r in self.rows:
            if (r["bundle"] == bundle
                    and r["period_months"] == str(period_int)
                    and r["status"] == "free"):
                return r
        messagebox.showinfo("Продажа", "Нет свободных ключей.", parent=self.root)
        return None

    def sell_this_key(self):
        row = self._get_sell_key_row()
        if not row:
            return
        SellDialog(self.root, row, on_confirm=lambda to, price, notes: self._do_sell(row, to, price, notes))

    def _do_sell(self, row, sold_to, price, notes):
        # Подтверждение перед записью в CSV
        try:
            price_display = fmt_money(price) if price else "—"
        except Exception:
            price_display = str(price)
        confirm_text = (
            f"Продать ключ #{row['id']}?\n\n"
            f"Набор:  {bundle_ru(row['bundle'])}\n"
            f"Период: {row['period_months']} мес.\n"
            f"Кому:   {sold_to}\n"
            f"Цена:   {price_display} ₽\n\n"
            f"Ключ будет помечен как проданный и скопирован в буфер обмена."
        )
        if not messagebox.askyesno("Подтверждение продажи", confirm_text,
                                    parent=self.root, default=messagebox.NO):
            return

        row["status"] = "sold"
        row["sold_to"] = sold_to
        row["sold_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if price:
            row["price_rub"] = price
        if notes:
            row["notes"] = notes

        try:
            save_csv(CSV_FILE, self.rows)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить CSV:\n{e}", parent=self.root)
            return

        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(row["key"])
        except Exception:
            pass

        messagebox.showinfo(
            "Продано",
            f"Ключ #{row['id']} помечен как проданный.\n"
            f"Кому: {sold_to}\n"
            f"Цена: {fmt_money(price)} ₽\n"
            f"Ключ уже в буфере обмена — вставьте его покупателю.",
            parent=self.root)
        self.refresh_all()
        self._update_sell_preview()

    # ─── Вкладка «Инвентарь» ───
    def _build_inventory_tab(self, nb):
        frm = ttk.Frame(nb, padding=12)
        nb.add(frm, text="Инвентарь")

        # Фильтры
        frow = ttk.Frame(frm)
        frow.pack(fill="x", pady=(0, 8))

        ttk.Label(frow, text="Набор:").pack(side="left")
        self.inv_bundle_var = tk.StringVar(value="(все)")
        self.inv_bundle_cb = ttk.Combobox(frow, textvariable=self.inv_bundle_var,
                                          state="readonly", width=20)
        self.inv_bundle_cb.pack(side="left", padx=(6, 12))
        self.inv_bundle_cb.bind("<<ComboboxSelected>>", lambda *_: self.refresh_inventory())

        ttk.Label(frow, text="Период:").pack(side="left")
        self.inv_period_var = tk.StringVar(value="(все)")
        self.inv_period_cb = ttk.Combobox(frow, textvariable=self.inv_period_var,
                                          state="readonly", width=8)
        self.inv_period_cb.pack(side="left", padx=(6, 12))
        self.inv_period_cb.bind("<<ComboboxSelected>>", lambda *_: self.refresh_inventory())

        ttk.Label(frow, text="Статус:").pack(side="left")
        self.inv_status_var = tk.StringVar(value="(все)")
        self.inv_status_cb = ttk.Combobox(frow, textvariable=self.inv_status_var,
                                          state="readonly", width=10,
                                          values=["(все)", "free", "sold"])
        self.inv_status_cb.pack(side="left", padx=(6, 12))
        self.inv_status_cb.bind("<<ComboboxSelected>>", lambda *_: self.refresh_inventory())

        ttk.Button(frow, text="Сбросить фильтры",
                   command=self.reset_inv_filters).pack(side="left")

        # Таблица
        table_lf = ttk.LabelFrame(frm, text="Ключи", padding=6)
        table_lf.pack(fill="both", expand=True)
        table_lf.rowconfigure(0, weight=1)
        table_lf.columnconfigure(0, weight=1)

        cols = ("id", "bundle", "period_months", "status", "sold_to", "sold_at", "price_rub", "expires_at")
        self.inv_tree = ttk.Treeview(table_lf, columns=cols, show="headings", height=15)
        headings = {
            "id": ("#", 50, "e"),
            "bundle": ("Набор", 210, "w"),
            "period_months": ("Мес.", 55, "e"),
            "status": ("Статус", 70, "w"),
            "sold_to": ("Кому", 170, "w"),
            "sold_at": ("Когда", 130, "w"),
            "price_rub": ("Цена, ₽", 90, "e"),
            "expires_at": ("Истекает", 100, "w"),
        }
        for c in cols:
            text, width, anchor = headings[c]
            self.inv_tree.heading(c, text=text)
            self.inv_tree.column(c, width=width, anchor=anchor)
        self.inv_tree.grid(row=0, column=0, sticky="nsew")

        sb = ttk.Scrollbar(table_lf, orient="vertical", command=self.inv_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.inv_tree.configure(yscrollcommand=sb.set)

        self.inv_tree.bind("<Double-1>", self._on_inv_double)

        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="👁 Показать ключ",
                   command=self._inv_view_key).pack(side="left")
        ttk.Button(btns, text="📋 Скопировать ключ",
                   command=self._inv_copy_key).pack(side="left", padx=(6, 0))
        ttk.Button(btns, text="↩ Вернуть в свободные",
                   command=self._inv_return_free).pack(side="left", padx=(6, 0))
        self.inv_count_var = tk.StringVar(value="")
        tk.Label(btns, textvariable=self.inv_count_var, bg=BG_COLOR,
                 fg="#555", font=("", 9)).pack(side="right")

    def _on_inv_double(self, _event=None):
        row = self._get_inv_row()
        if row:
            ViewKeyDialog(self.root, row)

    def _get_inv_row(self):
        sel = self.inv_tree.selection()
        if not sel:
            return None
        try:
            idx = int(sel[0])
            if 0 <= idx < len(self.filtered_rows):
                return self.filtered_rows[idx]
        except (ValueError, IndexError):
            pass
        return None

    def _inv_view_key(self):
        row = self._get_inv_row()
        if row:
            ViewKeyDialog(self.root, row)

    def _inv_copy_key(self):
        row = self._get_inv_row()
        if not row:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(row["key"])
            messagebox.showinfo("Готово", f"Ключ #{row['id']} скопирован в буфер.",
                                parent=self.root)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def _inv_return_free(self):
        row = self._get_inv_row()
        if not row:
            return
        if row["status"] != "sold":
            messagebox.showinfo("Возврат", "Ключ не продан.", parent=self.root)
            return
        if not messagebox.askyesno("Возврат в свободные",
                                    f"Вернуть ключ #{row['id']} в свободные?\n"
                                    f"Поля «Кому», «Когда» и «Заметки» будут очищены.",
                                    parent=self.root):
            return
        row["status"] = "free"
        row["sold_to"] = ""
        row["sold_at"] = ""
        row["notes"] = ""
        try:
            save_csv(CSV_FILE, self.rows)
            messagebox.showinfo("Возврат", f"Ключ #{row['id']} возвращён в свободные.",
                                parent=self.root)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self.root)
        self.refresh_all()

    def reset_inv_filters(self):
        self.inv_bundle_var.set("(все)")
        self.inv_period_var.set("(все)")
        self.inv_status_var.set("(все)")
        self.refresh_inventory()

    # ─── Вкладка «Статистика» ───
    def _build_stats_tab(self, nb):
        frm = ttk.Frame(nb, padding=12)
        nb.add(frm, text="Статистика")

        ttk.Label(frm, text="Сводка по ключам", font=("", 12, "bold")).pack(anchor="w", pady=(0, 8))

        self.stats_text = tk.Text(frm, height=25, wrap="word",
                                  font=("Consolas", 10),
                                  bg=BG_INPUT, fg=FG_COLOR)
        self.stats_text.pack(fill="both", expand=True)

    # ─── Общие методы ───
    def reload_csv(self):
        if messagebox.askyesno("Обновить", "Перезагрузить keys_inventory.csv с диска?\n"
                                            "Несохранённые изменения будут потеряны.",
                                parent=self.root):
            self.rows = load_csv(CSV_FILE)
            self.refresh_all()

    def open_csv_in_os(self):
        if not os.path.exists(CSV_FILE):
            messagebox.showwarning("CSV", f"Файл не найден:\n{CSV_FILE}", parent=self.root)
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(CSV_FILE)  # type: ignore[attr-defined]
            else:
                messagebox.showinfo("CSV", f"Откройте файл вручную:\n{CSV_FILE}", parent=self.root)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def refresh_all(self):
        # Обновить списки bundle/period (русские названия для отображения)
        bundles_raw = sorted(set(r["bundle"] for r in self.rows))
        bundles_ru = [bundle_ru(b) for b in bundles_raw]
        periods = sorted(set(r["period_months"] for r in self.rows),
                         key=lambda s: int(s) if s.isdigit() else 0)

        self.sell_bundle_cb["values"] = bundles_ru
        self.sell_period_cb["values"] = periods
        if bundles_ru and not self.sell_bundle_var.get():
            self.sell_bundle_var.set(bundles_ru[0])
        if periods and not self.sell_period_var.get():
            self.sell_period_var.set(periods[0])

        self.inv_bundle_cb["values"] = ["(все)"] + bundles_ru
        self.inv_period_cb["values"] = ["(все)"] + periods
        if not self.inv_bundle_var.get():
            self.inv_bundle_var.set("(все)")
        if not self.inv_period_var.get():
            self.inv_period_var.set("(все)")

        self.refresh_inventory()
        self.refresh_stats()
        self._update_sell_preview()

    def refresh_inventory(self):
        for iid in self.inv_tree.get_children():
            self.inv_tree.delete(iid)

        bundle_f = self.inv_bundle_var.get()
        if bundle_f != "(все)":
            bundle_f = bundle_key(bundle_f)
        period_f = self.inv_period_var.get()
        status_f = self.inv_status_var.get()

        self.filtered_rows = []
        for r in self.rows:
            if bundle_f != "(все)" and r["bundle"] != bundle_f:
                continue
            if period_f != "(все)" and r["period_months"] != period_f:
                continue
            if status_f != "(все)" and r["status"] != status_f:
                continue
            self.filtered_rows.append(r)

        for i, r in enumerate(self.filtered_rows):
            self.inv_tree.insert("", "end", iid=str(i),
                                 values=(r["id"], bundle_ru(r["bundle"]), r["period_months"],
                                         r["status"], r["sold_to"], r["sold_at"],
                                         fmt_money(r["price_rub"]) if r["price_rub"] else "",
                                         r["expires_at"][:10]))

        self.inv_count_var.set(f"Показано: {len(self.filtered_rows)} из {len(self.rows)}")

    def refresh_stats(self):
        total = len(self.rows)
        free = sum(1 for r in self.rows if r["status"] == "free")
        sold = sum(1 for r in self.rows if r["status"] == "sold")

        revenue = 0.0
        for r in self.rows:
            if r["status"] == "sold" and r["price_rub"]:
                try:
                    revenue += float(r["price_rub"])
                except ValueError:
                    pass

        lines = [
            f"Всего ключей:     {total}",
            f"Свободных:        {free}",
            f"Продано:          {sold}",
            f"Выручка (сумма цен проданных): {fmt_money(revenue)} ₽",
            "",
            "— По наборам и периодам —",
            "",
        ]

        # Сводка по bundle x period: free / total
        combos = {}
        for r in self.rows:
            key = (r["bundle"], r["period_months"])
            combos.setdefault(key, {"free": 0, "sold": 0, "total": 0})
            combos[key]["total"] += 1
            if r["status"] == "free":
                combos[key]["free"] += 1
            elif r["status"] == "sold":
                combos[key]["sold"] += 1

        lines.append(f"{'Набор':<26} {'Мес.':>5} {'Свободно':>10} {'Продано':>10} {'Всего':>8}")
        lines.append("-" * 64)
        for (bundle, period) in sorted(combos.keys(),
                                        key=lambda x: (x[0], int(x[1]) if x[1].isdigit() else 0)):
            s = combos[(bundle, period)]
            lines.append(f"{bundle_ru(bundle):<26} {period:>5} {s['free']:>10} {s['sold']:>10} {s['total']:>8}")

        lines.append("")
        lines.append("— Продажи за последние 7 дней —")
        lines.append("")
        sold_rows = [r for r in self.rows if r["status"] == "sold" and r["sold_at"]]
        sold_rows.sort(key=lambda r: r["sold_at"], reverse=True)
        lines.append(f"{'Дата':<18} {'Ключ':<6} {'Набор':<22} {'Кому':<24} {'Цена':>10}")
        lines.append("-" * 84)
        for r in sold_rows[:15]:
            lines.append(f"{r['sold_at']:<18} #{r['id']:<5} {bundle_ru(r['bundle']):<22} "
                         f"{r['sold_to'][:22]:<24} {fmt_money(r['price_rub']):>10}")

        self.stats_text.config(state="normal")
        self.stats_text.delete("1.0", "end")
        self.stats_text.insert("1.0", "\n".join(lines))
        self.stats_text.config(state="disabled")


def main():
    if not os.path.exists(CSV_FILE):
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Кассир ключей",
            f"Файл keys_inventory.csv не найден рядом с программой:\n{CSV_FILE}\n\n"
            "Сначала сгенерируйте ключи:\n"
            "  py tools/generate_keys.py\n"
            "и положите keys_inventory.csv рядом с keys_cashier.py.")
        return

    root = tk.Tk()
    setup_styles(root)
    CashierApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()