"""
Jednorázové nastavení hesel a konfigurace Mailbrief.
Spustit: python setup.py
"""
import getpass
import imaplib
import json
import os
import sys

try:
    import keyring
except ImportError:
    print("Chyba: nainstalujte závislosti: pip install pywebview anthropic keyring")
    sys.exit(1)

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
CONFIG_EXAMPLE_PATH = os.path.join(os.path.dirname(__file__), "config.example.json")
KEYRING_SERVICE = "mailbrief"
STARTUP_DIR = os.path.join(
    os.environ.get("APPDATA", ""),
    r"Microsoft\Windows\Start Menu\Programs\Startup"
)


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_to_keyring(key: str, value: str) -> None:
    keyring.set_password(KEYRING_SERVICE, key, value)


def test_imap(host: str, port: int, user: str, password: str) -> bool:
    import socket
    socket.setdefaulttimeout(15)
    try:
        imap = imaplib.IMAP4_SSL(host, port)
        imap.login(user, password)
        imap.logout()
        return True
    except Exception as e:
        print(f"  Chyba: {e}")
        return False
    finally:
        socket.setdefaulttimeout(None)


def setup_accounts(config: dict) -> None:
    print("\n=== Nastavení hesel pro email schránky ===\n")
    for account in config.get("accounts", []):
        name = account["name"]
        user = account["user"]
        host = account["host"]
        port = account.get("port", 993)
        keyring_key = account["keyring_key"]

        print(f"Schránka: {name} ({user} @ {host})")
        existing = keyring.get_password(KEYRING_SERVICE, keyring_key)
        if existing:
            change = input("  Heslo již existuje. Změnit? (y/N): ").strip().lower()
            if change != "y":
                print("  Přeskočeno.")
                continue

        password = getpass.getpass(f"  Heslo pro {user}: ")
        if not password:
            print("  Prázdné heslo, přeskočeno.")
            continue

        save_to_keyring(keyring_key, password)
        print(f"  Heslo uloženo. Ověřuji připojení...")
        ok = test_imap(host, port, user, password)
        if ok:
            print(f"  ✓ Připojení k {host} úspěšné.")
        else:
            print(f"  ✗ Připojení selhalo — zkontrolujte heslo a nastavení.")


def setup_api_key(config: dict) -> None:
    print("\n=== Anthropic API klíč ===\n")
    keyring_key = config["api"]["keyring_key"]
    existing = keyring.get_password(KEYRING_SERVICE, keyring_key)
    if existing:
        change = input("  API klíč již existuje. Změnit? (y/N): ").strip().lower()
        if change != "y":
            print("  Přeskočeno.")
            return

    api_key = getpass.getpass("  Anthropic API klíč: ")
    if not api_key:
        print("  Prázdný klíč, přeskočeno.")
        return

    save_to_keyring(keyring_key, api_key)
    print("  ✓ API klíč uložen.")


def offer_startup_shortcut() -> None:
    print("\n=== Spuštění při startu Windows ===\n")
    answer = input("  Přidat do automatického spouštění při startu? (y/N): ").strip().lower()
    if answer != "y":
        return

    app_dir = os.path.dirname(os.path.abspath(__file__))
    bat_path = os.path.join(app_dir, "start_mailbrief.bat")
    python_exe = sys.executable

    bat_content = f'@echo off\nstart /min "" "{python_exe}" "{os.path.join(app_dir, "main.py")}"\n'
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)
    print(f"  Vytvořen: {bat_path}")

    if os.path.isdir(STARTUP_DIR):
        shortcut_path = os.path.join(STARTUP_DIR, "Mailbrief.bat")
        try:
            import shutil
            shutil.copy2(bat_path, shortcut_path)
            print(f"  ✓ Zkopírováno do Startup: {shortcut_path}")
        except Exception as e:
            print(f"  ✗ Nepodařilo se zkopírovat do Startup: {e}")
            print(f"  Ručně zkopírujte: {bat_path} → {STARTUP_DIR}")
    else:
        print(f"  Startup složka nenalezena. Ručně přidejte: {bat_path}")


def main():
    print("╔══════════════════════════════════════╗")
    print("║        Mailbrief — Setup             ║")
    print("╚══════════════════════════════════════╝")

    if not os.path.exists(CONFIG_PATH):
        if os.path.exists(CONFIG_EXAMPLE_PATH):
            import shutil
            shutil.copy2(CONFIG_EXAMPLE_PATH, CONFIG_PATH)
            print(f"\n✓ Vytvořen config.json z config.example.json.")
            print("  Upravte ho dle potřeby před pokračováním.\n")
        else:
            print(f"\nChyba: config.json ani config.example.json nenalezen.")
            sys.exit(1)

    try:
        config = load_config()
    except json.JSONDecodeError as e:
        print(f"\nChyba při čtení config.json: {e}")
        sys.exit(1)

    setup_accounts(config)
    setup_api_key(config)
    offer_startup_shortcut()

    print("\n✓ Nastavení dokončeno. Spusťte: python main.py\n")


if __name__ == "__main__":
    main()
