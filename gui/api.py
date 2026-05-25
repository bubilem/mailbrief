import logging
import threading
from core import config_manager, imap_client, analyzer

logger = logging.getLogger(__name__)


class Api:
    _job_done: bool = True
    _job_progress: str = ""
    _job_result: dict = {}

    def get_status(self) -> dict:
        return {
            "done": self._job_done,
            "progress": self._job_progress,
            "result": self._job_result if self._job_done else {},
        }

    def start_fetch(self) -> dict:
        if not self._job_done:
            return {"error": "Operace již probíhá."}
        self._job_done = False
        self._job_result = {}
        self._job_progress = "Připravuji…"

        def _run():
            try:
                config = config_manager.load_config()
                general = config.get("general", {})
                days_back = general.get("days_back", 14)
                snippet_chars = general.get("snippet_chars", 500)
                max_emails = general.get("max_emails_per_account", 100)
                auto_analyze = general.get("auto_analyze", True)

                all_emails = []
                errors = []
                color_map = {a["name"]: a.get("color", "#888888") for a in config.get("accounts", [])}

                for account in config.get("accounts", []):
                    if not account.get("enabled", True):
                        continue
                    password = config_manager.get_password(account["keyring_key"])
                    if not password:
                        errors.append(f"Chybí heslo pro účet {account['name']}")
                        continue
                    account_with_pw = {**account, "_password": password}
                    self._job_progress = f"Načítám {account['name']}…"
                    try:
                        fetched = imap_client.fetch_emails(
                            account_with_pw, days_back, max_emails, snippet_chars
                        )
                        color = color_map.get(account["name"], "#888888")
                        for em in fetched:
                            em["color"] = color
                        all_emails.extend(fetched)
                    except Exception as e:
                        errors.append(f"Chyba načítání {account['name']}: {e}")

                if not auto_analyze:
                    self._job_result = {
                        "emails": all_emails,
                        "summary": "",
                        "errors": errors,
                        "analyzed": False,
                    }
                    return

                self._job_progress = "Analyzuji pomocí AI…"
                merged, summary, errors = self._run_analysis(all_emails, config, errors)
                self._job_result = {
                    "emails": merged,
                    "summary": summary,
                    "errors": errors,
                    "analyzed": True,
                }
            except Exception as e:
                logger.exception("Neočekávaná chyba v start_fetch: %s", e)
                self._job_result = {"emails": [], "summary": "", "errors": [str(e)], "analyzed": False}
            finally:
                self._job_done = True

        threading.Thread(target=_run, daemon=True).start()
        return {"started": True}

    def start_analyze(self, emails: list) -> dict:
        if not self._job_done:
            return {"error": "Operace již probíhá."}
        self._job_done = False
        self._job_result = {}
        self._job_progress = "Analyzuji pomocí AI…"

        def _run():
            try:
                config = config_manager.load_config()
                merged, summary, errors = self._run_analysis(emails, config, [])
                self._job_result = {
                    "emails": merged,
                    "summary": summary,
                    "errors": errors,
                    "analyzed": True,
                }
            except Exception as e:
                logger.exception("Neočekávaná chyba v start_analyze: %s", e)
                self._job_result = {"emails": emails, "summary": "", "errors": [str(e)], "analyzed": False}
            finally:
                self._job_done = True

        threading.Thread(target=_run, daemon=True).start()
        return {"started": True}

    def _run_analysis(self, all_emails: list, config: dict, errors: list):
        api_key = config_manager.get_password(config["api"]["keyring_key"])
        if not api_key:
            errors.append("Chybí Anthropic API klíč.")
            return all_emails, "Chybí Anthropic API klíč.", errors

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

        return merged, analysis.get("summary", ""), errors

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
