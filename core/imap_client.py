import imaplib
import email
import email.utils
import logging
import re
import socket
from datetime import datetime, timedelta, timezone
from email.header import decode_header

logger = logging.getLogger(__name__)

TIMEOUT = 15
# Emaily větší než tato velikost dostaneme jako partial fetch (přílohy atd.)
MAX_FULL_FETCH_SIZE = 300 * 1024  # 300 KB


def _decode_header_value(value: str) -> str:
    if value is None:
        return ""
    parts = decode_header(value)
    result = []
    for part, charset in parts:
        if isinstance(part, bytes):
            try:
                result.append(part.decode(charset or "utf-8", errors="replace"))
            except (LookupError, UnicodeDecodeError):
                result.append(part.decode("utf-8", errors="replace"))
        else:
            result.append(part)
    return "".join(result)


def _strip_html(html: str) -> str:
    # Odstraň style a script bloky
    text = re.sub(r"<style[^>]*>.*?</style>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<script[^>]*>.*?</script>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    # Blokové tagy → mezera (ne odřádkování, chceme jeden řádek)
    text = re.sub(r"<(?:br|p|div|tr|li|h[1-6])[^>]*>", " ", text, flags=re.IGNORECASE)
    # Odstraň zbývající tagy
    text = re.sub(r"<[^>]+>", "", text)
    # HTML entity
    entities = {
        "&nbsp;": " ", "&amp;": "&", "&lt;": "<", "&gt;": ">",
        "&quot;": '"', "&apos;": "'", "&#160;": " ",
        "&mdash;": "—", "&ndash;": "–",
        "&laquo;": "«", "&raquo;": "»",
    }
    for ent, char in entities.items():
        text = text.replace(ent, char)
    # Číselné entity &#123; nebo &#x7b;
    text = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), text)
    text = re.sub(r"&#x([0-9a-fA-F]+);", lambda m: chr(int(m.group(1), 16)), text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _clean_text(text: str) -> str:
    """Odstraň citované odpovědi (řádky začínající '>'), smaž přebytečné mezery."""
    lines = text.splitlines()
    clean = [line.strip() for line in lines if not line.strip().startswith(">")]
    result = " ".join(s for s in clean if s)
    return re.sub(r"\s+", " ", result).strip()


def _extract_plain_text(msg: email.message.Message, max_chars: int) -> str:
    """
    Extrahuje plain text z emailové zprávy. Upřednostňuje text/plain,
    fallback na text/html. Správně dekóduje base64 / quoted-printable.
    """
    plain = None
    html = None

    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            if ct == "text/plain" and plain is None:
                payload = part.get_payload(decode=True)  # decode=True zvládne b64 a qp
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    plain = payload.decode(charset, errors="replace")
            elif ct == "text/html" and html is None:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    html = payload.decode(charset, errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                html = text
            else:
                plain = text

    if plain:
        return _clean_text(plain)[:max_chars]
    if html:
        return _clean_text(_strip_html(html))[:max_chars]
    return ""


def _parse_from(raw: str) -> str:
    """
    Z RFC 2822 From headeru vrátí čisté zobrazované jméno.
    Příklady vstupů:
      "Anthropic, PBC" <noreply@anthropic.com>  → Anthropic, PBC
      John Doe <john@example.com>               → John Doe
      noreply@example.com                       → noreply@example.com
    """
    decoded = _decode_header_value(raw)
    name, addr = email.utils.parseaddr(decoded)
    name = name.strip().strip('"')
    return name if name else addr


def _parse_date(date_str: str) -> str:
    if not date_str:
        return ""
    try:
        parsed = email.utils.parsedate_to_datetime(date_str)
        return parsed.astimezone(timezone.utc).isoformat()
    except Exception:
        return date_str


def fetch_emails(account: dict, days_back: int, max_emails: int, snippet_chars: int) -> list[dict]:
    results = []
    host = account["host"]
    port = account.get("port", 993)
    user = account["user"]
    password = account.get("_password")

    if not password:
        logger.error("Chybí heslo pro účet %s", account["name"])
        return results

    socket.setdefaulttimeout(TIMEOUT)
    try:
        imap = imaplib.IMAP4_SSL(host, port)
        imap.login(user, password)
        imap.select("INBOX", readonly=True)

        since_date = (datetime.now() - timedelta(days=days_back)).strftime("%d-%b-%Y")
        status, uids_data = imap.uid("search", None, f"SINCE {since_date}")
        if status != "OK":
            logger.error("IMAP search selhal pro %s", account["name"])
            imap.logout()
            return results

        uids = uids_data[0].split()
        uids = uids[-max_emails:]  # nejnovější

        for uid in reversed(uids):
            try:
                # Načtení velikosti + hlavičky v jednom volání
                status, info_data = imap.uid(
                    "fetch", uid,
                    "(RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"
                )
                if status != "OK" or not info_data or not info_data[0]:
                    continue

                raw_info = info_data[0][0]
                raw_header = info_data[0][1]

                if not isinstance(raw_header, bytes):
                    continue

                # Parsujeme velikost z info řetězce
                info_str = raw_info.decode() if isinstance(raw_info, bytes) else str(raw_info)
                size_match = re.search(r"RFC822\.SIZE\s+(\d+)", info_str)
                msg_size = int(size_match.group(1)) if size_match else 0

                msg_header = email.message_from_bytes(raw_header)
                from_val = _parse_from(msg_header.get("From", ""))
                subject_val = _decode_header_value(msg_header.get("Subject", ""))
                date_val = _parse_date(msg_header.get("Date", ""))

                # Načtení těla
                snippet = ""
                if msg_size <= MAX_FULL_FETCH_SIZE:
                    # Malý email: stáhneme celý → správné dekódování MIME
                    status, msg_data = imap.uid("fetch", uid, "(RFC822)")
                    if status == "OK" and msg_data and msg_data[0]:
                        raw_msg = msg_data[0][1]
                        if isinstance(raw_msg, bytes):
                            full_msg = email.message_from_bytes(raw_msg)
                            snippet = _extract_plain_text(full_msg, snippet_chars)
                else:
                    # Velký email (přílohy): partial fetch jen TEXT části
                    fetch_size = snippet_chars * 8
                    status, body_data = imap.uid("fetch", uid, f"(BODY.PEEK[TEXT]<0.{fetch_size}>)")
                    if status == "OK" and body_data and body_data[0]:
                        raw_body = body_data[0][1] if isinstance(body_data[0], tuple) else b""
                        if isinstance(raw_body, bytes):
                            try:
                                # Zkusíme sestavit a parsovat zprávu
                                combined = msg_header.as_bytes() + b"\r\n" + raw_body
                                full_msg = email.message_from_bytes(combined)
                                snippet = _extract_plain_text(full_msg, snippet_chars)
                            except Exception:
                                # Fallback: raw decode
                                snippet = raw_body.decode("utf-8", errors="replace")[:snippet_chars]

                results.append({
                    "id": uid.decode() if isinstance(uid, bytes) else str(uid),
                    "account": account["name"],
                    "from": from_val,
                    "subject": subject_val,
                    "date": date_val,
                    "snippet": snippet,
                })
            except Exception as e:
                logger.warning("Chyba při zpracování emailu uid=%s v %s: %s", uid, account["name"], e)

        imap.logout()
    except imaplib.IMAP4.error as e:
        logger.error("IMAP chyba pro %s: %s", account["name"], e)
    except socket.timeout:
        logger.error("Timeout při připojení k %s", account["name"])
    except Exception as e:
        logger.error("Neočekávaná chyba pro %s: %s", account["name"], e)
    finally:
        socket.setdefaulttimeout(None)

    return results
