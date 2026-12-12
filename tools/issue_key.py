"""Выпуск лицензионного ключа для paid-подписки.

Примеры:
  python tools/issue_key.py --uid u123 --directions repair,keys --months 3
  python tools/issue_key.py --uid u123 --directions repair,keys,embroidery --months 12
  python tools/issue_key.py --uid u123 --directions repair --months 6 --custom "Мебель"
"""
import os
import sys
import json
import base64
import calendar
import argparse
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization


HERE = os.path.dirname(os.path.abspath(__file__))
PRIV_PATH = os.path.join(os.path.dirname(HERE), "private_key.pem")


def _b64enc(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _add_months(dt: datetime, months: int) -> datetime:
    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def issue_key(private_key, uid: str, directions: list, months: int,
              custom_directions: list = None, mid: str = "") -> str:
    if months not in (3, 6, 9, 12):
        raise ValueError("months должен быть 3, 6, 9 или 12")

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

    payload_bytes = json.dumps(payload, ensure_ascii=False,
                                separators=(",", ":")).encode("utf-8")
    sig = private_key.sign(payload_bytes)
    return f"{_b64enc(payload_bytes)}.{_b64enc(sig)}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--uid", required=True, help="ID пользователя")
    p.add_argument("--directions", required=True,
                   help="Направления через запятую: repair, keys, embroidery")
    p.add_argument("--months", type=int, required=True,
                   choices=[3, 6, 9, 12], help="Срок подписки в месяцах")
    p.add_argument("--custom", default="",
                   help="Направления по договоренности (через запятую), опционально")
    p.add_argument("--mid", default="", help="Machine ID (опционально)")
    p.add_argument("--key", default=PRIV_PATH, help="Путь к private_key.pem")
    args = p.parse_args()

    if not os.path.exists(args.key):
        print(f"Приватный ключ не найден: {args.key}")
        print("Сначала запустите: python tools/gen_keys.py")
        sys.exit(1)

    dirs = [d.strip() for d in args.directions.split(",") if d.strip()]
    valid = {"repair", "keys", "embroidery"}
    bad = [d for d in dirs if d not in valid]
    if bad:
        print(f"Неизвестные направления: {bad}")
        print(f"Допустимые: {sorted(valid)}")
        sys.exit(1)

    custom = [c.strip() for c in args.custom.split(",") if c.strip()]

    with open(args.key, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)

    key = issue_key(private_key, args.uid, dirs, args.months, custom, args.mid)

    print(key)
    print()
    print(f"Тип: paid, направления: {dirs}, срок: {args.months} мес.")
    if custom:
        print(f"По договоренности: {custom}")
    print(f"Длина ключа: {len(key)} символов")


if __name__ == "__main__":
    main()