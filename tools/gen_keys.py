"""Одноразовый генератор пары ключей для лицензирования.

Запускается ОДИН раз. Создаёт:
  private_key.pem — СЕКРЕТНЫЙ ключ. Хранить в тайне. На сервере сайта.
  public_key.pem  — публичный ключ. Вставить в license_manager.py.
"""
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import os


HERE = os.path.dirname(os.path.abspath(__file__))
PRIV_PATH = os.path.join(os.path.dirname(HERE), "private_key.pem")
PUB_PATH = os.path.join(os.path.dirname(HERE), "public_key.pem")

if os.path.exists(PRIV_PATH):
    print(f"Файл {PRIV_PATH} уже существует. Удалите его, если хотите сгенерировать новую пару.")
    raise SystemExit(1)

private_key = Ed25519PrivateKey.generate()

with open(PRIV_PATH, "wb") as f:
    f.write(private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ))

public_pem = private_key.public_key().public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo,
)

with open(PUB_PATH, "wb") as f:
    f.write(public_pem)

print("=" * 60)
print(f"Приватный ключ сохранён: {PRIV_PATH}")
print("⚠️  ХРАНИТЕ ЕГО В СЕКРЕТЕ. Не коммитьте в Git.")
print("=" * 60)
print(f"Публичный ключ сохранён: {PUB_PATH}")
print()
print("Скопируйте это в license_manager.py:")
print()
print('PUBLIC_KEY_PEM = b"""' + public_pem.decode() + '"""')
print("=" * 60)