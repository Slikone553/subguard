# SubGuard – Chytrý správce předplatných

Webová aplikace v Pythonu (Flask) pro evidenci a optimalizaci osobních i sdílených předplatných, hlídání zkušebních období (Free Trial), přepočet cizích měn podle kurzovního lístku ČNB a hlídání měsíčního rozpočtového stropu (Budget Cap).

## Hlavní funkce
- **Veřejná část:** úvodní stránka, katalog šablon poskytovatelů s vyhledáváním a filtrem kategorií, detail poskytovatele s tarify, interaktivní kalkulačka předplatných (JSON výpočet bez registrace).
- **Autentizace a zabezpečení:** registrace s validací e-mailu, přihlášení, odhlášení, hashování hesel pomocí **Argon2**, kontrola rolí (`UZIVATEL` / `ADMIN`) a vlastnictví záznamů (`403 Forbidden`).
- **Osobní portfolio (CRUD):** evidence předplatných, předvyplnění formuláře ze šablony katalogu, rozdělení ceny mezi 1–10 podílníků, změna stavů (`TRIAL`, `AKTIVNI`, `POZASTAVENO`, `UKONCENO`) s výpočtem ušetřené částky.
- **Hlídač Free Trialů a upomínky:** automatické přepnutí prošlého Free Trialu na aktivní odběr, generování upozornění podle nastaveného předstihu ve dnech, označování přečtených upomínek přes `fetch` API.
- **Finanční přehled (Dashboard):** souhrnné metriky (měsíční náklad, roční projekce, nejdražší služba, úspora), ukazatel měsíčního rozpočtového stropu (varování při 80 % a 100 %) a graf rozložení nákladů dle kategorií (**Chart.js**).
- **Externí zdroje:** automatická synchronizace kurzů EUR/USD z **ČNB** (s 24h cache a fallbackem) a serverové načítání log poskytovatelů přes **Brandfetch API** (`BRANDFETCH_API_KEY` pouze na serveru, při absenci klíče nebo nedostupnosti se zobrazí písmeno služby).
- **Administrace:** správa šablon poskytovatelů a orientačních tarifů (přidání, úprava, skrytí, smazání), ruční aktualizace ČNB a log, blokování/odblokování uživatelů.

## Použité technologie
- **Backend:** Python 3, Flask, Flask-SQLAlchemy, Flask-Login, Argon2-cffi, Requests
- **Databáze:** SQLite (7 relačních tabulek)
- **Frontend:** HTML5 (Jinja2), Bootstrap 5, JavaScript (`fetch` API), Chart.js

## Instalace a spuštění

1. Vytvořte a aktivujte virtuální prostředí:

        python3 -m venv .venv
        source .venv/bin/activate

2. Nainstalujte závislosti:

        pip install -r requirements.txt

3. Zkopírujte konfigurační soubor `.env.example` na `.env` a případně doplňte vlastní `SECRET_KEY` (volitelně `BRANDFETCH_API_KEY` pro načítání log ze serveru):

        cp .env.example .env

4. Inicializujte databázi výchozími daty:

        python seed.py

5. Spusťte aplikaci:

        python app.py

   Aplikace poběží na `[http://127.0.0.1:5000](http://127.0.0.1:5000)`.

## Testovací účty (po spuštění `seed.py`)
- **Administrátor:** `admin@subguard.cz` / `Admin1234`
- **Běžný uživatel:** `jan.novak@email.cz` / `Heslo1234`




#### Windows (CMD / PowerShell)

```bash
python -m venv .venv
.venv\Scripts\activate
# (v PowerShell případně: .venv\Scripts\Activate.ps1)
pip install -r requirements.txt
copy .env.example .env
python seed.py
python app.py




