"""Хеширование паролей и генерация токенов сессий.

Используется только стандартная библиотека, чтобы не добавлять зависимостей
ради двух операций. Формат хеша самодостаточен и включает параметры, поэтому
при необходимости их можно изменить, не ломая уже сохранённые пароли.
"""

import hashlib
import hmac
import secrets

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 260_000
_SALT_BYTES = 16
_TOKEN_BYTES = 32


def hash_password(password: str, *, iterations: int = _ITERATIONS) -> str:
    """Вернуть хеш пароля в формате ``pbkdf2_sha256$<iterations>$<salt>$<hash>``."""

    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{_ALGORITHM}${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    """Проверить пароль против сохранённого хеша за постоянное время."""

    try:
        algorithm, iterations_raw, salt_hex, digest_hex = password_hash.split("$")
        iterations = int(iterations_raw)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False

    if algorithm != _ALGORITHM:
        return False

    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest, expected)


def generate_token() -> str:
    """Сгенерировать непредсказуемый токен сессии."""

    return secrets.token_urlsafe(_TOKEN_BYTES)
