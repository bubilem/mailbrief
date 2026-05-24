import json
import logging
import anthropic

logger = logging.getLogger(__name__)


def _build_prompt(emails: list[dict], body_chars_to_api: int) -> str:
    lines = []
    for i, em in enumerate(emails, 1):
        snippet = em.get("snippet", "")[:body_chars_to_api]
        lines.append(
            f"{i}. ID: {em['id']}\n"
            f"   Schránka: {em['account']}\n"
            f"   Od: {em['from']}\n"
            f"   Předmět: {em['subject']}\n"
            f"   Datum: {em['date']}\n"
            f"   Náhled: {snippet}"
        )
    emails_text = "\n\n".join(lines)

    return f"""Jsi asistent, který analyzuje emaily a hodnotí jejich důležitost.

Analyzuj následující emaily a vrať VÝHRADNĚ validní JSON bez markdown backticks, bez jakéhokoliv dalšího textu.

Emaily:
{emails_text}

Vrať JSON v přesně tomto formátu:
{{
  "emails": [
    {{
      "id": "<ID emailu>",
      "importance": "high" nebo "medium" nebo "low",
      "category": "personal" nebo "work" nebo "finance" nebo "notification" nebo "promo",
      "reason": "1-větné vysvětlení důležitosti česky",
      "action_needed": true nebo false
    }}
  ],
  "summary": "2-3 větný souhrn dnešní emailové schránky česky"
}}

Pravidla hodnocení důležitosti:
- high: osobní komunikace vyžadující reakci, důležité finanční nebo pracovní záležitosti
- medium: informační emaily, které stojí za přečtení
- low: newslettery, promo, automatická oznámení

Odpověz POUZE JSON, žádný jiný text."""


def analyze_emails(emails: list[dict], config: dict, api_key: str) -> dict:
    if not emails:
        return {"emails": [], "summary": "Žádné emaily k analýze."}

    api_cfg = config.get("api", {})
    model = api_cfg.get("model", "claude-sonnet-4-6")
    max_tokens = api_cfg.get("max_tokens", 2000)
    body_chars_to_api = config.get("general", {}).get("body_chars_to_api", 300)

    prompt = _build_prompt(emails, body_chars_to_api)

    try:
        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()

        # Odstranit případné backtick bloky
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        result = json.loads(raw)
        return result
    except json.JSONDecodeError as e:
        logger.error("API vrátilo nevalidní JSON: %s", e)
        return {
            "emails": [
                {
                    "id": em["id"],
                    "importance": "medium",
                    "category": "notification",
                    "reason": "AI analýza nedostupná",
                    "action_needed": False,
                }
                for em in emails
            ],
            "summary": "AI analýza se nezdařila — emaily zobrazeny bez hodnocení.",
        }
    except anthropic.APIError as e:
        logger.error("Anthropic API chyba: %s", e)
        raise
