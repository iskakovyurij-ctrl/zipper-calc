import os
import sys
import json
import tkinter as tk
from tkinter import ttk, messagebox
import updater

SETTINGS_FILE = os.path.join(updater.get_base_dir(), "settings.json")

DEFAULT_SETTINGS = {
    "materials": {
        "Нейлон (спираль)": 80,
        "Металл": 150,
        "Тракторная": 120,
        "Потайная": 100,
    },
    "works": {
        "Замена молнии (пара)": 400,
        "Замена молнии (штука)": 200,
    },
    "services": {
        "Бегунок": 100,
        "Установка хольнитена": 50,
        "Удлинение молнии": 150,
    },
}


def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k in DEFAULT_SETTINGS:
                data.setdefault(k, dict(DEFAULT_SETTINGS[k]))
            return data
        except Exception:
            pass
    return {k: dict(v) for k, v in DEFAULT_SETTINGS.items()}


def save_settings(settings):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)


# ---------- Окно настроек ----------

class SettingsWindow(tk.Toplevel):
    def __init__(self, master, settings, on_save):
        super().__init__(master)
        self.title("Настройки прайса")
        self.geometry("560x440")
        self.transient(master)
        self.grab_set()

        self.settings = {k: dict(v) for k, v in settings.items()}
        self.on_save = on_save

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=(10, 4))

        self.trees = {}
        for key, title in [("materials", "Материалы"),
                            ("works", "Работы"),
                            ("services", "Услуги")]:
            frame = ttk.Frame(nb, padding=6)
            nb.add(frame, text=title)
            self._build_tab(frame, key)

        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(btns, text="Сохранить", command=self._save).pack(side="right")
        ttk.Button(btns, text="Отмена", command=self.destroy).pack(side="right", padx=(0, 6))

    def _build_tab(self, parent, key):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

        tree = ttk.Treeview(parent, columns=("name", "price"), show="headings", height=10)
        tree.heading("name", text="Вид")
        tree.heading("price", text="Цена, ₽")
        tree.column("name", width=320)
        tree.column("price", width=100, anchor="e")
        tree.grid(row=0, column=0, sticky="nsew")

        sb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=sb.set)
        tree.bind("<Double-1>", lambda _e, k=key: self._edit(k))

        btns = ttk.Frame(parent)
        btns.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(btns, text="Добавить", command=lambda: self._add(key)).pack(side="left")
        ttk.Button(btns, text="Изменить", command=lambda: self._edit(key)).pack(side="left", padx=4)
        ttk.Button(btns, text="Удалить", command=lambda: self._delete(key)).pack(side="left")

        self.trees[key] = tree
        self._refresh(key)

    def _refresh(self, key):
        tree = self.trees[key]
        for iid in tree.get_children():
            tree.delete(iid)
        for name, price in self.settings[key].items():
            tree.insert("", "end", values=(name, f"{price:g}"))

    def _add(self, key):
        result = self._ask("Новая позиция", name="", price=0)
        if result:
            name, price = result
            self.settings[key][name] = price
            self._refresh(key)

    def _edit(self, key):
        tree = self.trees[key]
        sel = tree.selection()
        if not sel:
            return
        old_name = tree.item(sel[0], "values")[0]
        old_price = float(str(tree.item(sel[0], "values")[1]).replace(",", "."))
        result = self._ask("Изменить позицию", name=old_name, price=old_price)
        if result:
            new_name, new_price = result
            if new_name != old_name:
                del self.settings[key][old_name]
            self.settings[key][new_name] = new_price
            self._refresh(key)

    def _delete(self, key):
        tree = self.trees[key]
        sel = tree.selection()
        if not sel:
            return
        name = tree.item(sel[0], "values")[0]
        if messagebox.askyesno("Удалить", f"Удалить «{name}»?", parent=self):
            self.settings[key].pop(name, None)
            self._refresh(key)

    def _ask(self, title, name="", price=0):
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        dlg.grab_set()
        dlg.resizable(False, False)

        ttk.Label(dlg, text="Вид:").grid(row=0, column=0, padx=10, pady=(10, 4), sticky="w")
        name_var = tk.StringVar(value=name)
        name_e = ttk.Entry(dlg, textvariable=name_var, width=32)
        name_e.grid(row=0, column=1, padx=(0, 10), pady=(10, 4), sticky="ew")

        ttk.Label(dlg, text="Цена, ₽:").grid(row=1, column=0, padx=10, pady=4, sticky="w")
        price_var = tk.StringVar(value=f"{price:g}" if price else "")
        ttk.Entry(dlg, textvariable=price_var, width=32).grid(row=1, column=1, padx=(0, 10), pady=4, sticky="ew")

        result = {"value": None}

        def ok():
            n = name_var.get().strip()
            try:
                p = float(price_var.get().replace(",", "."))
            except ValueError:
                messagebox.showerror("Ошибка", "Цена должна быть числом", parent=dlg)
                return
            if not n:
                messagebox.showerror("Ошибка", "Введите название", parent=dlg)
                return
            result["value"] = (n, p)
            dlg.destroy()

        btns = ttk.Frame(dlg)
        btns.grid(row=2, column=0, columnspan=2, padx=10, pady=10, sticky="e")
        ttk.Button(btns, text="OK", command=ok).pack(side="right")
        ttk.Button(btns, text="Отмена", command=dlg.destroy).pack(side="right", padx=(0, 6))

        name_e.focus_set()
        dlg.wait_window()
        return result["value"]

    def _save(self):
        self.on_save(self.settings)
        self.destroy()


# ---------- Главное окно ----------

class ZipperCalc:
    def __init__(self, root):
        self.root = root
        root.title(f"Замена молнии — калькулятор v{updater.APP_VERSION}")
        self.settings = load_settings()

        self.material_var = tk.StringVar()
        self.length_var = tk.StringVar(value="30")
        self.price_m_var = tk.StringVar()
        self.work_var = tk.StringVar()
        self.work_price_var = tk.StringVar()
        self.service_var = tk.StringVar()
        self.service_qty_var = tk.StringVar(value="1")
        self.service_price_var = tk.StringVar()
        self.detail_var = tk.StringVar()
        self.result_var = tk.StringVar()

        for v in (self.length_var, self.price_m_var, self.work_price_var,
                  self.service_qty_var, self.service_price_var):
            v.trace_add("write", lambda *_: self.recalc())

        self._build_ui()
        self._refresh_from_settings()

        # Через секунду после старта — тихая проверка обновлений в фоне
        self.root.after(1000, lambda: updater.check_async(self.root, silent=True))

    def _build_ui(self):
        frm = ttk.Frame(self.root, padding=15)
        frm.grid()
        frm.columnconfigure(1, weight=1)
        row = 0

        ttk.Label(frm, text="Материал:").grid(row=row, column=0, sticky="w", pady=2)
        self.material_cb = ttk.Combobox(frm, textvariable=self.material_var, state="readonly")
        self.material_cb.grid(row=row, column=1, sticky="ew", pady=2)
        self.material_cb.bind("<<ComboboxSelected>>", self.on_material_change)
        row += 1

        ttk.Label(frm, text="Длина молнии, см:").grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(frm, textvariable=self.length_var).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        ttk.Label(frm, text="Цена за 1 м, ₽:").grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(frm, textvariable=self.price_m_var).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        ttk.Label(frm, text="Работа:").grid(row=row, column=0, sticky="w", pady=2)
        self.work_cb = ttk.Combobox(frm, textvariable=self.work_var, state="readonly")
        self.work_cb.grid(row=row, column=1, sticky="ew", pady=2)
        self.work_cb.bind("<<ComboboxSelected>>", self.on_work_change)
        row += 1

        ttk.Label(frm, text="Цена работы, ₽:").grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(frm, textvariable=self.work_price_var).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        ttk.Label(frm, text="Услуга:").grid(row=row, column=0, sticky="w", pady=2)
        self.service_cb = ttk.Combobox(frm, textvariable=self.service_var, state="readonly")
        self.service_cb.grid(row=row, column=1, sticky="ew", pady=2)
        self.service_cb.bind("<<ComboboxSelected>>", self.on_service_change)
        row += 1

        ttk.Label(frm, text="Услуги, шт:").grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(frm, textvariable=self.service_qty_var).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        ttk.Label(frm, text="Цена услуги, ₽/шт:").grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(frm, textvariable=self.service_price_var).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        ttk.Separator(frm, orient="horizontal").grid(row=row, column=0, columnspan=2, sticky="ew", pady=10)
        row += 1

        ttk.Label(frm, textvariable=self.detail_var, justify="left",
                  foreground="#555").grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1

        ttk.Label(frm, text="ИТОГО:", font=("", 12, "bold")).grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Label(frm, textvariable=self.result_var, font=("", 14, "bold"),
                  foreground="#0066cc").grid(row=row, column=1, sticky="e", pady=(8, 0))
        row += 1

        ttk.Button(frm, text="Настройки прайса…", command=self.open_settings).grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        row += 1

        ttk.Button(frm, text="Проверить обновления",
                   command=lambda: updater.check_async(self.root, silent=False)).grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    # --- Синхронизация с настройками ---

    def _refresh_from_settings(self):
        pairs = [
            ("materials", self.material_cb, self.material_var, self.price_m_var),
            ("works", self.work_cb, self.work_var, self.work_price_var),
            ("services", self.service_cb, self.service_var, self.service_price_var),
        ]
        for key, cb, var, price_var in pairs:
            items = list(self.settings[key].keys())
            cb["values"] = items
            cur = var.get()
            if not cur or cur not in items:
                var.set(items[0] if items else "")
            if var.get() in self.settings[key]:
                price_var.set(f"{self.settings[key][var.get()]:g}")
        self.recalc()

    def on_material_change(self, _e=None):
        name = self.material_var.get()
        if name in self.settings["materials"]:
            self.price_m_var.set(f"{self.settings['materials'][name]:g}")

    def on_work_change(self, _e=None):
        name = self.work_var.get()
        if name in self.settings["works"]:
            self.work_price_var.set(f"{self.settings['works'][name]:g}")

    def on_service_change(self, _e=None):
        name = self.service_var.get()
        if name in self.settings["services"]:
            self.service_price_var.set(f"{self.settings['services'][name]:g}")

    def open_settings(self):
        SettingsWindow(self.root, self.settings, self._on_settings_saved)

    def _on_settings_saved(self, new_settings):
        self.settings = new_settings
        save_settings(self.settings)
        self._refresh_from_settings()

    # --- Расчёт ---

    @staticmethod
    def _f(s, default=0.0):
        try:
            return float(str(s).replace(",", "."))
        except ValueError:
            return default

    def recalc(self):
        length = self._f(self.length_var.get())
        price_m = self._f(self.price_m_var.get())
        work_price = self._f(self.work_price_var.get())
        svc_qty = self._f(self.service_qty_var.get())
        svc_price = self._f(self.service_price_var.get())

        length_cost = (length / 100) * price_m
        service_cost = svc_qty * svc_price
        total = work_price + length_cost + service_cost

        self.detail_var.set(
            f"Работа: {work_price:.2f} ₽\n"
            f"Молния ({length:.0f} см × {price_m:.2f} ₽/м): {length_cost:.2f} ₽\n"
            f"Услуги ({svc_qty:.0f} шт × {svc_price:.2f} ₽): {service_cost:.2f} ₽"
        )
        self.result_var.set(f"{total:.2f} ₽")


if __name__ == "__main__":
    root = tk.Tk()
    ZipperCalc(root)
    root.mainloop()