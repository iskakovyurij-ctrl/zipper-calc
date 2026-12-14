"""Управление лицензией: автоматический trial 7 дней + оплаченные подписки по направлениям."""
import os
import sys
import json
import base64
import hashlib
import uuid
import calendar
from datetime import datetime, timezone, timedelta

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey  # noqa
    from cryptography.hazmat.primitives import serialization
    from cryptography.exceptions import InvalidSignature
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False


# ═══ СЮДА вставьте публичный ключ из tools/gen_keys.py ═══
# Пока стоит плейсхолдер — программа работает в dev-режиме (без лицензирования).
PUBLIC_KEY_PEM = b"""
-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAlPifu7GPDtQJv4Rx9wdVUaOfa9isxKuclO5oRQCFs3A=
-----END PUBLIC KEY-----
"""

# ═══════════════════════════════════════════════════════════


ALL_DIRECTIONS = ["repair", "keys", "embroidery"]
TRIAL_DAYS = 7

LICENSE_FILE = None
TRIAL_FILE = None


def set_paths(license_path: str, trial_path: str):
    global LICENSE_FILE, TRIAL_FILE
    LICENSE_FILE = license_path
    TRIAL_FILE = trial_path


def get_machine_id() -> str:
    raw = f"{uuid.getnode()}-{sys.platform}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _b64enc(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64dec(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def _is_configured() -> bool:
    """Проверяет, что публичный ключ вставлен (не плейсхолдер)."""
    if b"-----BEGIN PUBLIC KEY-----" not in PUBLIC_KEY_PEM:
        return False
    if b"REPLACE_WITH_PUBLIC_KEY" in PUBLIC_KEY_PEM:
        return False
    return True


def verify_key(key: str):
    """Проверяет подпись и возвращает payload (dict) или None."""
    if not HAS_CRYPTO or not key or not _is_configured():
        return None
    try:
        parts = key.strip().split(".")
        if len(parts) != 2:
            return None
        payload_bytes = _b64dec(parts[0])
        sig_bytes = _b64dec(parts[1])

        public_key = serialization.load_pem_public_key(PUBLIC_KEY_PEM)
        public_key.verify(sig_bytes, payload_bytes)
        return json.loads(payload_bytes.decode("utf-8"))
    except (InvalidSignature, Exception):
        return None


# ─── Файлы лицензии и trial ───
def load_license():
    """Возвращает словарь с полями keys, per_direction_exp, machine_id,
    last_seen, activated_at. Мигрирует старые форматы на лету.
    """
    if not LICENSE_FILE or not os.path.exists(LICENSE_FILE):
        return None
    try:
        with open(LICENSE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None

    # Миграция самого старого формата: {key, payload, ...}
    if "key" in data and "keys" not in data:
        key = data["key"]
        payload = data.get("payload", {}) or {}
        per_dir = {}
        try:
            exp = datetime.fromisoformat(payload.get("exp_iso", ""))
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            for d in payload.get("directions", []):
                per_dir[d] = exp.isoformat()
            for c in payload.get("custom_directions", []) or []:
                per_dir[c] = exp.isoformat()
        except Exception:
            pass
        data = {
            "keys": [key],
            "per_direction_exp": per_dir,
            "machine_id": data.get("machine_id", ""),
            "last_seen": data.get("last_seen", ""),
            "activated_at": data.get("activated_at", ""),
        }

    # Миграция: keys есть, per_direction_exp нет
    if "keys" in data and "per_direction_exp" not in data:
        per_dir = {}
        for key in data.get("keys", []):
            payload = verify_key(key)
            if not payload or payload.get("t") != "paid":
                continue
            try:
                exp = datetime.fromisoformat(payload.get("exp_iso", ""))
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            names = list(payload.get("directions", [])) + list(payload.get("custom_directions", []) or [])
            for name in names:
                prev = per_dir.get(name)
                if prev:
                    try:
                        prev_dt = datetime.fromisoformat(prev)
                        if prev_dt.tzinfo is None:
                            prev_dt = prev_dt.replace(tzinfo=timezone.utc)
                        if exp > prev_dt:
                            per_dir[name] = exp.isoformat()
                    except Exception:
                        per_dir[name] = exp.isoformat()
                else:
                    per_dir[name] = exp.isoformat()
        data["per_direction_exp"] = per_dir

    data.setdefault("keys", [])
    data.setdefault("per_direction_exp", {})
    data.setdefault("machine_id", "")
    data.setdefault("last_seen", "")
    data.setdefault("activated_at", "")
    return data


def save_license(keys, per_direction_exp, machine_id, last_seen=None, activated_at=None):
    """Сохраняет license.json с ключами и per_direction_exp."""
    if not LICENSE_FILE:
        return
    now_iso = datetime.now(timezone.utc).isoformat()
    data = {
        "keys": list(keys),
        "per_direction_exp": dict(per_direction_exp),
        "machine_id": machine_id,
        "last_seen": last_seen or now_iso,
        "activated_at": activated_at or now_iso,
    }
    with open(LICENSE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def touch_license():
    lic = load_license()
    if lic and LICENSE_FILE:
        lic["last_seen"] = datetime.now(timezone.utc).isoformat()
        try:
            with open(LICENSE_FILE, "w", encoding="utf-8") as f:
                json.dump(lic, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


def get_trial_start():
    """Возвращает дату первого запуска. Создаёт trial.json при первом обращении."""
    if not TRIAL_FILE:
        return None
    if not os.path.exists(TRIAL_FILE):
        now = datetime.now(timezone.utc)
        try:
            with open(TRIAL_FILE, "w", encoding="utf-8") as f:
                json.dump({"first_run": now.isoformat(),
                           "machine_id": get_machine_id()},
                          f, indent=2)
        except Exception:
            return None
        return now
    try:
        with open(TRIAL_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        dt = datetime.fromisoformat(data["first_run"])
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _add_months(dt: datetime, months: int) -> datetime:
    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


# ─── Статус ───
def _payload_expiry(payload):
    """Возвращает datetime (UTC) из payload['exp_iso'] или None."""
    try:
        exp = datetime.fromisoformat(payload.get("exp_iso", ""))
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return exp
    except Exception:
        return None


def get_status() -> dict:
    empty = {
        "state": "inactive", "directions": [], "custom_directions": [],
        "expires_at": None, "days_left": 0,
        "message": "Программа не активирована",
    }

    if not HAS_CRYPTO:
        return {**empty, "state": "error",
                "message": "Модуль cryptography не установлен"}

    if not _is_configured():
        return {"state": "paid", "directions": list(ALL_DIRECTIONS),
                "custom_directions": [], "expires_at": None, "days_left": 0,
                "message": "Dev-режим: лицензирование не настроено"}

    now = datetime.now(timezone.utc)
    lic = load_license()

    if lic:
        # Защита от перевода системного времени назад
        try:
            last_seen = datetime.fromisoformat(lic.get("last_seen", ""))
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=timezone.utc)
            if now < last_seen - timedelta(days=1):
                return {**empty, "state": "paid_expired",
                        "message": "Обнаружено изменение системного времени"}
        except Exception:
            pass

        per_dir = lic.get("per_direction_exp", {}) or {}
        active_dirs = []
        active_custom = []
        max_exp = None

        for name, exp_str in per_dir.items():
            try:
                exp = datetime.fromisoformat(exp_str)
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            if exp <= now:
                continue
            if name in ALL_DIRECTIONS:
                active_dirs.append(name)
            else:
                active_custom.append(name)
            if max_exp is None or exp > max_exp:
                max_exp = exp

        if active_dirs or active_custom:
            return {
                "state": "paid",
                "directions": active_dirs,
                "custom_directions": active_custom,
                "expires_at": max_exp,
                "days_left": (max_exp - now).days,
                "message": f"Подписка активна до {max_exp.strftime('%d.%m.%Y')}",
            }

        if per_dir:
            return {**empty, "state": "paid_expired",
                    "message": "Подписка истекла. Оформите продление."}

    # Trial fallback
    trial_start = get_trial_start()
    if trial_start is None:
        return {**empty, "state": "error",
                "message": "Не удалось создать файл пробного периода"}

    trial_end = trial_start + timedelta(days=TRIAL_DAYS)
    if now < trial_end:
        return {
            "state": "trial",
            "directions": list(ALL_DIRECTIONS),
            "custom_directions": [],
            "expires_at": trial_end,
            "days_left": (trial_end - now).days,
            "message": f"Пробный период: осталось {(trial_end - now).days} дн.",
        }

    return {**empty, "state": "trial_expired",
            "expires_at": trial_end, "directions": [],
            "message": "Пробный период истёк. Оформите подписку."}


def can_work(direction: str = None) -> bool:
    st = get_status()
    if st["state"] not in ("trial", "paid"):
        return False
    custom = st.get("custom_directions", []) or []
    if direction is None:
        return bool(st["directions"]) or bool(custom)
    return direction in st["directions"] or direction in custom


def get_active_directions():
    return get_status()["directions"]


# ─── Активация paid-ключа ───
def activate_key(key: str):
    """Проверяет и добавляет paid-ключ с аддитивной активацией.

    - Если ключ содержит "months" — продлевает срок каждого направления
      от текущего максимума (или от now для новых направлений).
    - Если ключ содержит только "exp_iso" (старый формат) — использует
      фиксированный срок, но не меньше текущего.
    """
    if not HAS_CRYPTO:
        return False, "Модуль cryptography не установлен."
    if not _is_configured():
        return False, "Лицензирование не настроено (dev-режим)."

    payload = verify_key(key)
    if not payload:
        return False, "Ключ недействителен. Проверьте правильность ввода."

    if payload.get("t") != "paid":
        return False, "Это не подписочный ключ. Введите ключ оплаченной подписки."

    dirs = [d for d in payload.get("directions", []) if d in ALL_DIRECTIONS]
    custom = payload.get("custom_directions", []) or []
    if not dirs and not custom:
        return False, "Ключ не содержит ни одного направления."

    months = payload.get("months")
    exp_from_key = _payload_expiry(payload)

    if not months and not exp_from_key:
        return False, "Ключ повреждён (нет срока действия)."

    now = datetime.now(timezone.utc)
    lic = load_license() or {}
    old_keys = list(lic.get("keys", []))
    old_per_dir = dict(lic.get("per_direction_exp", {}) or {})

    if key in old_keys:
        st = get_status()
        exp_str = st["expires_at"].strftime("%d.%m.%Y") if st.get("expires_at") else "—"
        return True, f"Этот ключ уже активирован. Подписка действует до {exp_str}."

    new_per_dir = dict(old_per_dir)

    for name in list(dirs) + list(custom):
        current_dt = None
        prev = old_per_dir.get(name)
        if prev:
            try:
                current_dt = datetime.fromisoformat(prev)
                if current_dt.tzinfo is None:
                    current_dt = current_dt.replace(tzinfo=timezone.utc)
            except Exception:
                current_dt = None
        # Просроченный срок не учитываем при продлении
        if current_dt is not None and current_dt <= now:
            current_dt = None

        if months:
            base = current_dt if current_dt and current_dt > now else now
            new_exp = _add_months(base, int(months))
        else:
            new_exp = exp_from_key
            if current_dt and current_dt > new_exp:
                new_exp = current_dt

        new_per_dir[name] = new_exp.isoformat()

    # Убираем из keys явно битые ключи (необязательно — просто почистим)
    cleaned_keys = []
    for k in old_keys:
        if verify_key(k):
            cleaned_keys.append(k)
    if key not in cleaned_keys:
        cleaned_keys.append(key)

    save_license(cleaned_keys, new_per_dir, get_machine_id(),
                 last_seen=now.isoformat(),
                 activated_at=lic.get("activated_at", ""))

    st = get_status()
    total = len(st.get("directions", [])) + len(st.get("custom_directions", []))
    exp_str = st["expires_at"].strftime("%d.%m.%Y") if st.get("expires_at") else "—"

    if total == 1:
        return True, f"Ключ активирован. Доступно направлений: 1. Подписка до {exp_str}."
    return True, f"Ключ активирован. Доступно направлений: {total}. Подписка до {exp_str}."