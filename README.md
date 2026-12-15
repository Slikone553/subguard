# SubGuard – Chytrý správce předplatných

Webová aplikace v Pythonu (Flask) pro evidenci a optimalizaci osobních i sdílených předplatných, hlídání zkušebních období (Free Trial), přepočet cizích měn podle kurzovního lístku ČNB a hlídání měsíčního rozpočtového stropu (Budget Cap).

## Hlavní funkce
- **Veřejná část:** úvodní stránka, katalog šablon poskytovatelů s vyhledáváním a filtrem kategorií, detail poskytovatele s tarify, interaktivní kalkulačka předplatných (JSON výpočet bez registrace).
- **Autentizace a zabezpečení:** registrace, přihlášení, odhlášení, hashování hesel pomocí **Argon2**, kontrola rolí (`UZIVATEL` / `ADMIN`) a vlastnictví záznamů (`403 Forbidden`).
- **Osobní portfolio (CRUD):** evidence předplatných, předvyplnění formuláře ze šablony katalogu, rozdělení ceny mezi více podílníků, změna stavů (`TRIAL`, `AKTIVNI`, `POZASTAVENO`, `UKONCENO`) s výpočtem ušetřené částky.
- **Hlídač Free Trialů a upomínky:** automatické přepnutí prošlého Free Trialu na aktivní odběr, generování upozornění podle nastaveného předstihu ve dnech, označování přečtených upomínek přes `fetch` API.
- **Finanční přehled (Dashboard):** souhrnné metriky (měsíční náklad, roční projekce, úspora), ukazatel měsíčního rozpočtového stropu (varování při 80 % a 100 %) a graf rozložení nákladů dle kategorií (**Chart.js**).
- **Externí zdroje:** automatická synchronizace kurzů EUR/USD z **ČNB** (s 24h cache a fallbackem) a stahování log poskytovatelů podle domény (Brandfetch Logo API s fallbackem).
- **Administrace:** správa šablon poskytovatelů a tarifů, ruční aktualizace ČNB a log, blokování/odblokování uživatelů.

## Použité technologie
- **Backend:** Python 3, Flask, Flask-SQLAlchemy, Flask-Login, Argon2-cffi, Requests
- **Databáze:** SQLite (7 relačních tabulek)
- **Frontend:** HTML5 (Jinja2), Bootstrap 5, JavaScript (`fetch` API), Chart.js

## Instalace a spuštění

1. Vytvořte a aktivujte virtuální prostředí:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate