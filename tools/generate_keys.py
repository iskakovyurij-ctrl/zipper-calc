"""Генерация партий ключей активации по наборам направлений.

По умолчанию генерирует все наборы:
  - repair, keys, embroidery              (по одному направлению)
  - pair_repair_keys, pair_repair_embroidery, pair_keys_embroidery  (пары)
  - all_three                              (все три)
  - custom                                 (своё направление, без доступа к окнам)

Примеры:
  # всё по умолчанию (8 наборов × 4 периода × 10 = 320 ключей)
  python tools/generate_keys.py

  # только одиночные направления
  python tools/generate_keys.py --bundles repair,keys,embroidery

  # только пары, по 5 на каждый период
  python tools/generate_keys.py --bundles pair_repair_keys,pair_repair_embroidery,pair_keys_embroidery --count 5

  # своё направление с названием
  python tools/generate_keys.py --bundles custom --custom-label "Ремонт сумок"
"""
import os
import sys
import csv
import json
import base64
import calendar
import argparse
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
PRIV_PATH = os.path.join(PROJECT_ROOT, "private_key.pem")

# Наборы направлений
BUNDLES = {
    "repair":                  {"directions": ["repair"], "custom": []},
    "keys":                    {"directions": ["keys"], "custom": []},
    "embroidery":              {"directions": ["embroidery"], "custom": []},
    "pair_repair_keys":        {"directions": ["repair", "keys"], "custom": []},
    "pair_repair_embroidery":  {"directions": ["repair", "embroidery"], "custom": []},
    "pair_keys_embroidery":    {"directions": ["keys", "embroidery"], "custom": []},
    "all_three":               {"directions": ["repair", "keys", "embroidery"], "custom": []},
    "custom":                  {"directions": [], "custom": ["__CUSTOM_LABEL__"]},
    "furniture":               {"directions": [], "custom": ["furniture"]},
    "curtains":                {"directions": [], "custom": ["curtains"]},
}

# Цены по наборам и периодам
PRICES = {
    "repair":                 {3: 1990, 6: 3490, 9: 4990, 12: 5990},
    "keys":                   {3: 1490, 6: 2490, 9: 3490, 12: 4490},
    "embroidery":             {3: 1490, 6: 2490, 9: 3490, 12: 4490},
    "pair_repair_keys":       {3: 3190, 6: 5490, 9: 7690, 12: 9490},
    "pair_repair_embroidery": {3: 3190, 6: 5490, 9: 7690, 12: 9490},
    "pair_keys_embroidery":   {3: 2790, 6: 4490, 9: 6390, 12: 8190},
    "all_three":              {3: 3990, 6: 6790, 9: 9490, 12: 11990},
    "custom":                 {3: "", 6: "", 9: "", 12: ""},  # цена по договоренности
}


def _b64enc(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _add_months(dt: datetime, months: int) -> datetime:
    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def issue_key(private_key, uid, directions, months, custom_directions=None, mid=""):
    now = datetime.now(timezone.utc)
    exp = _add_months(now, months)
    payload = {
        "t": "paid",
        "plan": f"m{months}",
        "months": months,
        "iat": now.isoformat(),
        "exp_iso": exp.isoformat(),
        "uid": uid,
        "directions": directions,
        "custom_directions": custom_directions or [],
        "mid": mid,
        "nonce": _b64enc(os.urandom(8)),
        "sub_id": f"sub_{uid}_{now.strftime('%Y%m%d')}",
    }
    payload_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    sig = private_key.sign(payload_bytes)
    return f"{_b64enc(payload_bytes)}.{_b64enc(sig)}", exp


def main():
    p = argparse.ArgumentParser(description="Генерация партий ключей по наборам")
    p.add_argument("--bundles", default="all",
                   help="Наборы через запятую или 'all'. Доступные: " + ", ".join(BUNDLES.keys()))
    p.add_argument("--periods", default="3,6,9,12",
                   help="Периоды в месяцах через запятую")
    p.add_argument("--count", type=int, default=10,
                   help="Количество ключей на каждый набор/период")
    p.add_argument("--custom-label", default="Свое направление",
                   help="Название для набора 'custom'")
    p.add_argument("--output", default="keys_inventory.csv",
                   help="Файл CSV для сохранения")
    p.add_argument("--key", default=PRIV_PATH,
                   help="Путь к private_key.pem")
    p.add_argument("--append", action="store_true",
                   help="Добавить ключи в существующий CSV (не перезаписывать)")
    args = p.parse_args()

    if not os.path.exists(args.key):
        print(f"Приватный ключ не найден: {args.key}")
        print("Сначала запустите: python tools/gen_keys.py")
        sys.exit(1)

    # Какие наборы генерируем
    if args.bundles.strip() == "all":
        bundle_keys = list(BUNDLES.keys())
    else:
        bundle_keys = [b.strip() for b in args.bundles.split(",") if b.strip()]
        bad = [b for b in bundle_keys if b not in BUNDLES]
        if bad:
            print(f"Неизвестные наборы: {bad}")
            print(f"Доступные: {list(BUNDLES.keys())}")
            sys.exit(1)

    periods = [int(x.strip()) for x in args.periods.split(",") if x.strip()]

    with open(args.key, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)

    rows = []
    batch_date = datetime.now().strftime("%Y%m%d")
    now = datetime.now(timezone.utc)

    for bundle in bundle_keys:
        cfg = BUNDLES[bundle]
        dirs = cfg["directions"]
        custom = [args.custom_label if c == "__CUSTOM_LABEL__" else c for c in cfg["custom"]]
        for months in periods:
            for i in range(1, args.count + 1):
                uid = f"batch_{batch_date}_{bundle}_{months}m_{i:02d}"
                key, exp = issue_key(private_key, uid, dirs, months, custom)
                price = PRICES.get(bundle, {}).get(months, "")
                rows.append({
                    "id": len(rows) + 1,
                    "bundle": bundle,
                    "period_months": months,
                    "directions": ",".join(dirs) if dirs else "",
                    "custom_directions": ",".join(custom) if custom else "",
                    "key": key,
                    "issued_at": now.isoformat(),
                    "expires_at": exp.isoformat(),
                    "status": "free",
                    "sold_to": "",
                    "sold_at": "",
                    "price_rub": price,
                    "notes": "",
                })

    out_path = os.path.join(PROJECT_ROOT, args.output)
    fields = ["id", "bundle", "period_months", "directions", "custom_directions",
              "key", "issued_at", "expires_at", "status", "sold_to", "sold_at",
              "price_rub", "notes"]

    # Если режим --append: дочитать существующие и дописать новые
    if args.append and os.path.exists(out_path):
        with open(out_path, "r", encoding="utf-8-sig") as f:
            existing = list(csv.DictReader(f))
        # перенумеровать id: старые + новые
        start_id = len(existing) + 1
        for i, r in enumerate(rows):
            r["id"] = start_id + i
        # исключить дубликаты ключей (теоретически)
        existing_keys = {r.get("key", "") for r in existing}
        rows = [r for r in rows if r["key"] not in existing_keys]
        all_rows = existing + rows
        print(f"Режим --append: старых {len(existing)}, новых {len(rows)}, итого {len(all_rows)}")
    else:
        all_rows = rows
        # Сделать бэкап существующего файла перед перезаписью
        if os.path.exists(out_path):
            import shutil
            backup = out_path + ".backup_" + datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.copy2(out_path, backup)
            print(f"Бэкап существующего файла: {backup}")

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"Сгенерировано {len(all_rows)} ключей в {out_path}")
    print(f"Наборы в этот запуск: {bundle_keys}")
    print(f"Периоды: {periods}, по {args.count} на каждый")
    print()
    print("Сводка по наборам (всего в файле):")
    from collections import Counter
    cnt = Counter(r["bundle"] for r in all_rows)
    for b, n in sorted(cnt.items()):
        print(f"  {b:25s} {n:>4d}")


if __name__ == "__main__":
    main()