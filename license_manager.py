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
    if not LICENSE_FILE or not os.path.exists(LICENSE_FILE):
        return None
    try:
        with open(LICENSE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_license(key: str, payload: dict):
    if not LICENSE_FILE:
        return
    data = {
        "key": key,
        "payload": payload,
        "machine_id": get_machine_id(),
        "activated_at": datetime.now(timezone.utc).isoformat(),
        "last_seen": datetime.now(timezone.utc).isoformat(),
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
        # Dev-режим: всё разрешено
        return {"state": "paid", "directions": list(ALL_DIRECTIONS),
                "custom_directions": [], "expires_at": None, "days_left": 0,
                "message": "Dev-режим: лицензирование не настроено"}

    now = datetime.now(timezone.utc)

    # 1) Активная paid-лицензия
    lic = load_license()
    if lic:
        payload = verify_key(lic.get("key", ""))
        if payload and payload.get("t") == "paid":
            try:
                exp = datetime.fromisoformat(payload.get("exp_iso", ""))
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
            except Exception:
                exp = None

            if exp is not None:
                try:
                    last_seen = datetime.fromisoformat(lic.get("last_seen", ""))
                    if last_seen.tzinfo is None:
                        last_seen = last_seen.replace(tzinfo=timezone.utc)
                    if now < last_seen - timedelta(days=1):
                        return {**empty, "state": "paid_expired",
                                "expires_at": exp,
                                "message": "Обнаружено изменение системного времени"}
                except Exception:
                    pass

                dirs = [d for d in payload.get("directions", [])
                        if d in ALL_DIRECTIONS]
                custom = payload.get("custom_directions", []) or []

                if exp > now:
                    return {
                        "state": "paid",
                        "directions": dirs,
                        "custom_directions": custom,
                        "expires_at": exp,
                        "days_left": (exp - now).days,
                        "message": f"Подписка активна до {exp.strftime('%d.%m.%Y')}",
                    }
                return {**empty, "state": "paid_expired", "expires_at": exp,
                        "directions": dirs, "custom_directions": custom,
                        "message": f"Подписка истекла {exp.strftime('%d.%m.%Y')}"}

    # 2) Иначе — trial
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
    if direction is None:
        return bool(st["directions"])
    return direction in st["directions"]


def get_active_directions():
    return get_status()["directions"]


# ─── Активация paid-ключа ───
def activate_key(key: str):
    """Проверяет и сохраняет paid-ключ. Возвращает (успех, сообщение)."""
    if not HAS_CRYPTO:
        return False, "Модуль cryptography не установлен."
    if not _is_configured():
        return False, "Лицензирование не настроено (dev-режим)."

    payload = verify_key(key)
    if not payload:
        return False, "Ключ недействителен. Проверьте правильность ввода."

    if payload.get("t") != "paid":
        return False, "Это не подписочный ключ. Введите ключ оплаченной подписки."

    try:
        exp = datetime.fromisoformat(payload.get("exp_iso", ""))
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
    except Exception:
        return False, "Ключ повреждён (нет даты окончания)."

    now = datetime.now(timezone.utc)
    if exp <= now:
        return False, f"Ключ просрочен ({exp.strftime('%d.%m.%Y')})."

    dirs = [d for d in payload.get("directions", []) if d in ALL_DIRECTIONS]
    if not dirs and not payload.get("custom_directions"):
        return False, "Ключ не содержит ни одного направления."

    save_license(key, payload)
    return True, f"Подписка активирована до {exp.strftime('%d.%m.%Y')}"