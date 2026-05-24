import json
import logging
import keyring
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config.json"
KEYRING_SERVICE = "mailbrief"

logger = logging.getLogger(__name__)


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(data: dict) -> None:
    _validate_config(data)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _validate_config(data: dict) -> None:
    required_general = {"days_back", "snippet_chars", "body_chars_to_api", "max_emails_per_account"}
    if "general" not in data:
        raise ValueError("Chybí sekce 'general'")
    missing = required_general - set(data["general"].keys())
    if missing:
        raise ValueError(f"Chybí pole v 'general': {missing}")
    if "accounts" not in data or not isinstance(data["accounts"], list):
        raise ValueError("Chybí nebo neplatná sekce 'accounts'")
    if "api" not in data:
        raise ValueError("Chybí sekce 'api'")


def get_password(keyring_key: str) -> str | None:
    return keyring.get_password(KEYRING_SERVICE, keyring_key)


def set_password(keyring_key: str, password: str) -> None:
    keyring.set_password(KEYRING_SERVICE, keyring_key, password)
