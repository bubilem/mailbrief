# Mailbrief

Desktopová mini-aplikace pro Windows, která se spouští při startu PC, načte emaily z IMAP schránek, nechá je zanalyzovat přes Claude API a zobrazí přehlednou tabulku s filtrací a řazením.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

![Screenshot](img/screenshot_260524.webp)

---

## Obsah

- [Funkce](#funkce)
- [Požadavky](#pozadavky)
- [Instalace](#instalace)
- [Konfigurace](#konfigurace)
- [Nastavení hesel](#nastaveni-hesel)
- [Spuštění při startu Windows](#spusteni-pri-startu-windows)
- [Komunikace s Claude API](#komunikace-s-claude-api)
- [Architektura](#architektura)
- [Bezpečnost](#bezpecnost)
- [Řešení problémů](#reseni-problemu)
- [Závislosti](#zavislosti)
- [Licence](#licence)

---

## Funkce

- **Více IMAP schránek** — Gmail, Seznam, vlastní server, libovolný počet paralelně
- **AI hodnocení** — Claude přiřadí každému emailu důležitost, kategorii a navrhne, zda je potřeba akce
- **Přehledná tabulka** — řazení klikem na hlavičku, rozbalení detailu kliknutím na řádek
- **Filtry** — podle schránky, důležitosti, kategorie a potřeby akce; live fulltextové hledání podle odesílatele a předmětu
- **Souhrn dne** — 2–3 větný přehled od AI ve spodní liště
- **Nastavení v GUI** — přidávání/odebírání schránek a úprava limitů bez ruční editace JSON
- **Bezpečná správa hesel** — hesla výhradně v systémovém keychain (Windows Credential Manager)
- **Offline-first GUI** — žádné CDN, žádné externí závislosti v HTML, funguje bez internetu (kromě IMAP a API volání)

---

## Požadavky <a id="pozadavky"></a>

| Požadavek | Verze / poznámka |
|-----------|-----------------|
| Windows | 10 nebo 11 |
| Python | 3.10+ |
| WebView2 Runtime | součást Windows 11; pro Win 10 ke stažení zdarma z [microsoft.com](https://developer.microsoft.com/en-us/microsoft-edge/webview2/) |
| Anthropic API klíč | získáte na [console.anthropic.com](https://console.anthropic.com) |

---

## Instalace

### 1. Klonování repozitáře

```powershell
git clone https://github.com/bubilem/mailbrief.git
cd mailbrief
```

### 2. Virtuální prostředí (doporučeno)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Instalace závislostí

```powershell
pip install -r requirements.txt
```

### 4. Konfigurace schránek

Zkopírujte šablonu a upravte emailové adresy a IMAP servery:

```powershell
copy config.example.json config.json
```

Otevřete `config.json` v textovém editoru a vyplňte své údaje (viz sekce [Konfigurace](#konfigurace)). Hesla do souboru **nepište** — nastaví se v dalším kroku.

### 5. Nastavení hesel

```powershell
python setup.py
```

Průvodce vás provede:
- zadáním hesla pro každou schránku (uloženo do Windows Credential Manageru)
- zadáním Anthropic API klíče
- ověřením IMAP připojení ke každé schránce
- volitelným přidáním do automatického spouštění při startu

### 6. Spuštění

```powershell
python main.py
```

---

## Konfigurace

Konfigurace je v souboru `config.json` (gitignored — neverzujete ho). Šablona je v `config.example.json`.

```json
{
  "general": {
    "days_back": 14,
    "snippet_chars": 500,
    "body_chars_to_api": 300,
    "max_emails_per_account": 100
  },
  "accounts": [
    {
      "name": "Gmail",
      "host": "imap.gmail.com",
      "port": 993,
      "user": "vas@gmail.com",
      "enabled": true,
      "keyring_key": "mailbrief_gmail"
    },
    {
      "name": "Seznam",
      "host": "imap.seznam.cz",
      "port": 993,
      "user": "vas@seznam.cz",
      "enabled": true,
      "keyring_key": "mailbrief_seznam"
    }
  ],
  "api": {
    "model": "claude-haiku-4-5",
    "max_tokens": 8000,
    "keyring_key": "mailbrief_anthropic"
  }
}
```

### Pole `general`

| Pole | Výchozí | Popis |
|------|---------|-------|
| `days_back` | `14` | Kolik dní zpět načítat emaily |
| `snippet_chars` | `500` | Maximální délka snippetu extrahovaného z emailu (zobrazuje se v UI) |
| `body_chars_to_api` | `300` | Kolik znaků těla posílat do Claude (šetří tokeny) |
| `max_emails_per_account` | `100` | Limit emailů na jednu schránku za dané období |

### Pole `accounts[]`

| Pole | Popis |
|------|-------|
| `name` | Zobrazovaný název schránky v GUI |
| `host` | Adresa IMAP serveru |
| `port` | Port (obvykle `993` pro SSL) |
| `user` | Přihlašovací jméno / emailová adresa |
| `enabled` | `true` / `false` — schránku lze dočasně vypnout bez smazání |
| `keyring_key` | Unikátní klíč pro uložení hesla v keychain. **Neměňte po prvním `setup.py`** — heslo by se ztratilo. |

### Pole `api`

| Pole | Popis |
|------|-------|
| `model` | ID Claude modelu (viz [Dostupné modely](#dostupne-modely)) |
| `max_tokens` | Maximální délka odpovědi v tokenech |
| `keyring_key` | Klíč pro uložení Anthropic API klíče v keychain |

### Nastavení specifická pro poskytovatele

**Gmail — osobní účet (@gmail.com)**

Od roku 2025 je IMAP ve všech osobních Gmail účtech **zapnuté automaticky** — přepínač v nastavení Gmailu zmizel. Stačí vytvořit Heslo pro aplikace:

> **Podmínka:** účet musí mít zapnuté Dvoufázové ověření (2FA).

1. Zapněte 2FA: [myaccount.google.com/security](https://myaccount.google.com/security) → *Dvoufázové ověření*
2. Vytvořte heslo pro aplikace: [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) → pojmenujte ho (např. „Mailbrief") → **Vytvořit**
3. Zobrazí se **16znakové heslo** — zkopírujte ho a zadejte do `setup.py`. Znovu se nezobrazí.

```json
{ "host": "imap.gmail.com", "port": 993 }
```

> ⚠️ **Google Workspace (firemní @firma.cz přes Google):** Od března 2025 Workspace **nepodporuje App Passwords ani hesla pro IMAP** — vyžaduje OAuth 2.0. Mailbrief v aktuální verzi Workspace účty nepodporuje. Jako alternativu použijte osobní Gmail nebo jiného poskytovatele.

**Seznam.cz**

1. Přihlaste se → *Nastavení* → *Nastavení schránky* → *Přeposílání a POP3/IMAP* → zapněte IMAP
2. Heslo je vaše běžné přihlašovací heslo k Seznamu

```json
{ "host": "imap.seznam.cz", "port": 993 }
```

**Outlook.com / Hotmail (osobní účet Microsoft)**

IMAP je zapnuté automaticky. Pokud máte dvoufaktorové přihlášení, vytvořte App Password v nastavení Microsoft účtu (*account.microsoft.com → Zabezpečení → Rozšířené možnosti zabezpečení → Hesla aplikací*).

```json
{ "host": "outlook.office365.com", "port": 993 }
```

**Vlastní IMAP server**

Zadejte `host` a `port` dle dokumentace vašeho poskytovatele. Mailbrief podporuje pouze SSL na portu `993` (ne STARTTLS na `143`).

---

## Nastavení hesel <a id="nastaveni-hesel"></a>

Mailbrief nikdy neukládá hesla do souborů. Využívá **Windows Credential Manager** přes knihovnu `keyring`.

### Přes `setup.py` (doporučeno při prvním spuštění)

```powershell
python setup.py
```

Průvodce projde každou schránku, vyžádá heslo přes `getpass` (nezobrazuje se při psaní) a na konci ověří IMAP připojení.

### Přes GUI Nastavení

V běžící aplikaci klikněte na **⚙ Nastavení** → u každé schránky zadejte heslo do pole a klikněte **Uložit heslo**.

### Ruční správa přes PowerShell

```powershell
# Přidat / přepsat heslo
$cred = [System.Net.NetworkCredential]::new("mailbrief_gmail", (Read-Host -AsSecureString "Heslo"))
[Windows.Security.Credentials.PasswordVault]::new().Add(
    [Windows.Security.Credentials.PasswordCredential]::new("mailbrief", "mailbrief_gmail", $cred.Password)
)

# Zobrazit uložené záznamy (bez hesel)
cmdkey /list | Select-String "mailbrief"

# Smazat záznam
cmdkey /delete:mailbrief
```

---

## Spuštění při startu Windows <a id="spusteni-pri-startu-windows"></a>

`setup.py` na konci nabídne automatické přidání. Vytvoří soubor `start_mailbrief.bat` a zkopíruje ho do:

```
%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Mailbrief.bat
```

Obsah `.bat` souboru:
```bat
@echo off
start /min "" "C:\cesta\k\python.exe" "C:\cesta\k\mailbrief\main.py"
```

Aplikace se spustí minimalizovaná na pozadí a zobrazí okno. Pro odebrání ze startupu stačí smazat `.bat` ze Startup složky.

---

## Komunikace s Claude API

### Co se posílá

Mailbrief posílá do Anthropic API **pouze tyto údaje** z každého emailu:

| Pole | Příklad | Poznámka |
|------|---------|----------|
| Odesílatel | `Jan Novák` | z hlavičky `From` — parsováno na zobrazované jméno (nebo email, pokud jméno chybí) |
| Předmět | `Nabídka spolupráce` | z hlavičky `Subject` |
| Datum | `2026-05-24T08:15:00+00:00` | z hlavičky `Date`, převedeno na ISO 8601 |
| Náhled těla | `Dobrý den, rád bych...` | max `body_chars_to_api` znaků (výchozí 300) |

Nikdy se neposílají: přílohy, URL z těla, celé tělo emailu, metadata schránky.

### Struktura promptu

```
Jsi asistent, který analyzuje emaily a hodnotí jejich důležitost.
Analyzuj následující emaily a vrať VÝHRADNĚ validní JSON...

1. ID: 42
   Schránka: Gmail
   Od: Jan Novák
   Předmět: Nabídka spolupráce
   Datum: 2026-05-24T08:15:00+00:00
   Náhled: Dobrý den, rád bych...

[další emaily...]

Vrať JSON v přesně tomto formátu: { "emails": [...], "summary": "..." }
```

### Očekávaná odpověď

```json
{
  "emails": [
    {
      "id": "42",
      "importance": "high",
      "category": "work",
      "reason": "Osobní pracovní poptávka vyžadující odpověď.",
      "action_needed": true
    }
  ],
  "summary": "Dnes přišly 3 pracovní emaily a 2 newslettery. Jedna nabídka spolupráce vyžaduje odpověď."
}
```

### Dostupné modely <a id="dostupne-modely"></a>

Mailbrief funguje s libovolným Claude modelem. Doporučené:

| Model | ID | Vhodné pro |
|-------|-----|------------|
| Claude Haiku 4.5 | `claude-haiku-4-5` | **výchozí** — rychlý, levný, pro klasifikaci plně dostačující |
| Claude Sonnet 4.6 | `claude-sonnet-4-6` | lepší porozumění kontextu, vyšší náklady |
| Claude Opus 4.7 | `claude-opus-4-7` | nejpřesnější hodnocení, nejvyšší náklady |

Model nastavíte v `config.json` v poli `api.model`.

### Orientační náklady

Při 60 emailech denně (3 schránky × 20) s náhledem 250 znaků:
- **Input:** ~6 000 tokenů / den
- **Output:** ~1 500 tokenů / den
- Při Haiku 4.5: cca **$0.014 / den** (≈ 0,40 USD / měsíc)
- Při Sonnet 4.6: cca **$0.04 / den** (≈ 1,20 USD / měsíc)

---

## Architektura

```
mailbrief/
├── main.py                  # Vstupní bod — spouští pywebview okno
├── config.json              # Vaše konfigurace (gitignored)
├── config.example.json      # Šablona konfigurace (commitováno)
├── setup.py                 # Jednorázový průvodce nastavením
├── requirements.txt
├── core/
│   ├── config_manager.py    # Čtení/zápis config.json + keychain operace
│   ├── imap_client.py       # IMAP4_SSL připojení a stahování emailů
│   └── analyzer.py          # Sestavení promptu + volání Claude API
└── gui/
    ├── api.py               # pywebview JS bridge (Python funkce volané z JS)
    └── app.html             # Celé GUI — HTML + CSS + JS v jednom souboru
```

### Datový tok

```
Spuštění
  └─ main.py
       └─ pywebview → gui/app.html (HTML/JS)
                           │
              window.pywebview.api.fetch_emails()
                           │
                      gui/api.py
                      ├── core/config_manager.py  →  config.json + keychain
                      ├── core/imap_client.py     →  IMAP servery (SSL 993)
                      └── core/analyzer.py        →  Anthropic API
                           │
              { emails: [...], summary: "...", errors: [...] }
                           │
                    Vykreslení tabulky v JS
```

### JS ↔ Python bridge

| JS volání | Python metoda | Popis |
|-----------|--------------|-------|
| `window.pywebview.api.fetch_emails()` | `Api.fetch_emails()` | Načte emaily + spustí AI analýzu |
| `window.pywebview.api.get_config()` | `Api.get_config()` | Vrátí aktuální config.json jako objekt |
| `window.pywebview.api.save_config(obj)` | `Api.save_config(data)` | Uloží config.json (validuje strukturu) |
| `window.pywebview.api.set_password(key, pw)` | `Api.set_password(key, pw)` | Uloží heslo do keychain |

---

## Bezpečnost <a id="bezpecnost"></a>

- **Hesla nikdy v souborech** — výhradně Windows Credential Manager přes DPAPI
- **Minimální data do API** — odesílatel, předmět, datum, max 300 znaků náhledu; žádné přílohy, žádná URL
- **`config.json` v `.gitignore`** — reálné emailové adresy nelze omylem commitovat
- **IMAP read-only** — přístup ke schránce je pouze pro čtení (`SELECT`, ne `STORE`/`DELETE`)
- **Timeout 15 s** — IMAP připojení se automaticky ukončí, nezablokuje aplikaci

---

## Řešení problémů <a id="reseni-problemu"></a>

**Okno se nespustí / chyba WebView2**
```
pip install pywebview --upgrade
```
Pokud WebView2 Runtime chybí, stáhněte ho z [microsoft.com/edge/webview2](https://developer.microsoft.com/en-us/microsoft-edge/webview2/).

**IMAP připojení selhává**
- Ověřte, že je IMAP povoleno v nastavení emailového účtu
- Gmail: použijte Heslo pro aplikace, ne běžné heslo
- Zkontrolujte firewall — port 993 musí být otevřený

**`keyring` nenalezne heslo**
- Spusťte znovu `python setup.py` — průvodce heslo přepíše
- Ověřte v Credential Manageru: *Control Panel → Credential Manager → Windows Credentials*

**Chyba Anthropic API**
- Ověřte API klíč: `python setup.py` → sekce API klíč
- Zkontrolujte kredit na [console.anthropic.com](https://console.anthropic.com)
- Zkuste jiný model v `config.json` (`api.model`)

---

## Závislosti <a id="zavislosti"></a>

| Balíček | Verze | Účel |
|---------|-------|------|
| `pywebview` | ≥ 5.0 | Nativní okno s WebView2 enginem na Windows |
| `anthropic` | ≥ 0.25.0 | Oficiální Python klient pro Claude API |
| `keyring` | ≥ 25.0 | Bezpečné ukládání hesel do systémového keychain |

Vestavěné moduly Pythonu (bez `pip`): `imaplib`, `email`, `json`, `threading`, `logging`, `getpass`, `socket`

---

## Licence

[MIT](LICENSE)
