import logging
import threading
from core import config_manager, imap_client, analyzer

logger = logging.getLogger(__name__)


class Api:
    def fetch_emails(self) -> dict:
        result = {"emails": [], "summary": "", "errors": []}
        event = threading.Event()
        container = {}

        def _run():
            try:
                config = config_manager.load_config()
                general = config.get("general", {})
                days_back = general.get("days_back", 14)
                snippet_chars = general.get("snippet_chars", 500)
                max_emails = general.get("max_emails_per_account", 100)

                all_emails = []
                errors = []

                for account in config.get("accounts", []):
                    if not account.get("enabled", True):
                        continue
                    password = config_manager.get_password(account["keyring_key"])
                    if not password:
                        errors.append(f"Chybí heslo pro účet {account['name']}")
                        continue
                    account_with_pw = {**account, "_password": password}
                    try:
                        fetched = imap_client.fetch_emails(
                            account_with_pw, days_back, max_emails, snippet_chars
                        )
                        all_emails.extend(fetched)
                    except Exception as e:
                        errors.append(f"Chyba načítání {account['name']}: {e}")

                api_key = config_manager.get_password(config["api"]["keyring_key"])
                if not api_key:
                    container["result"] = {
                        "emails": all_emails,
                        "summary": "Chybí Anthropic API klíč.",
                        "errors": errors,
                    }
                    event.set()
                    return

                try:
                    analysis = analyzer.analyze_emails(all_emails, config, api_key)
                except Exception as e:
                    logger.error("Chyba analyzeru: %s", e)
                    errors.append(f"Chyba AI analýzy: {e}")
                    analysis = {
                        "emails": [
                            {
                                "id": em["id"],
                                "importance": "medium",
                                "category": "notification",
                                "reason": "AI analýza nedostupná",
                                "action_needed": False,
                            }
                            for em in all_emails
                        ],
                        "summary": "AI analýza se nezdařila.",
                    }

                # Sloučit AI hodnocení s daty emailů
                ai_map = {item["id"]: item for item in analysis.get("emails", [])}
                merged = []
                for em in all_emails:
                    ai = ai_map.get(em["id"], {})
                    merged.append({
                        **em,
                        "importance": ai.get("importance", "medium"),
                        "category": ai.get("category", "notification"),
                        "reason": ai.get("reason", ""),
                        "action_needed": ai.get("action_needed", False),
                    })

                container["result"] = {
                    "emails": merged,
                    "summary": analysis.get("summary", ""),
                    "errors": errors,
                }
            except Exception as e:
                logger.exception("Neočekávaná chyba v fetch_emails: %s", e)
                container["result"] = {"emails": [], "summary": "", "errors": [str(e)]}
            finally:
                event.set()

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        event.wait()
        return container.get("result", result)

    def get_config(self) -> dict:
        try:
            return config_manager.load_config()
        except Exception as e:
            logger.error("Chyba načítání config: %s", e)
            return {}

    def save_config(self, data: dict) -> dict:
        try:
            config_manager.save_config(data)
            return {"ok": True}
        except Exception as e:
            logger.error("Chyba ukládání config: %s", e)
            return {"ok": False, "error": str(e)}

    def set_password(self, key: str, password: str) -> dict:
        try:
            config_manager.set_password(key, password)
            return {"ok": True}
        except Exception as e:
            logger.error("Chyba ukládání hesla: %s", e)
            return {"ok": False, "error": str(e)}
