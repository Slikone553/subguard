from decimal import Decimal
from app import app
from extensions import db
from models import (
    KategorieSluzeb,
    KurzovniListekCnb,
    SablonaPoskytovatele,
    SablonaTarifu,
    UzivatelskyUcet,
)
from services.security import hash_password


def seed_database():
    with app.app_context():
        db.create_all()

        # 1. Meny (CZK musi mit vzdy kurz 1.0000)
        meny_data = [
            ("CZK", Decimal("1.0000")),
            ("EUR", Decimal("25.3000")),
            ("USD", Decimal("23.4000")),
        ]
        for kod, kurz in meny_data:
            if not db.session.get(KurzovniListekCnb, kod):
                db.session.add(KurzovniListekCnb(kod_meny=kod, kurz_vuci_czk=kurz))

        # 2. Kategorie
        kategorie_data = [
            ("Video", "#e50914"),
            ("Hudba", "#1db954"),
            ("Cloud", "#0d6efd"),
            ("AI", "#6f42c1"),
            ("Hry", "#198754"),
        ]
        kategorie_map = {}
        for nazev, barva in kategorie_data:
            kat = KategorieSluzeb.query.filter_by(nazev_kategorie=nazev).first()
            if not kat:
                kat = KategorieSluzeb(nazev_kategorie=nazev, kod_barvy=barva)
                db.session.add(kat)
                db.session.flush()
            kategorie_map[nazev] = kat.id_kategorie

        # 3. Sablony poskytovatelu a orientacni tarify
        poskytovatele_data = [
            {
                "nazev": "Netflix",
                "domena": "netflix.com",
                "kategorie": "Video",
                "url_spravy": "https://www.netflix.com/account",
                "tarify": [
                    ("Basic", Decimal("239.00"), "CZK", "MESIC", 1),
                    ("Standard", Decimal("309.00"), "CZK", "MESIC", 2),
                    ("Premium", Decimal("379.00"), "CZK", "MESIC", 4),
                ],
            },
            {
                "nazev": "Spotify",
                "domena": "spotify.com",
                "kategorie": "Hudba",
                "url_spravy": "https://www.spotify.com/account",
                "tarify": [
                    ("Individual", Decimal("169.00"), "CZK", "MESIC", 1),
                    ("Duo", Decimal("229.00"), "CZK", "MESIC", 2),
                    ("Family", Decimal("269.00"), "CZK", "MESIC", 6),
                ],
            },
            {
                "nazev": "YouTube Premium",
                "domena": "youtube.com",
                "kategorie": "Video",
                "url_spravy": "https://www.youtube.com/paid_memberships",
                "tarify": [
                    ("Individual", Decimal("209.00"), "CZK", "MESIC", 1),
                    ("Family", Decimal("389.00"), "CZK", "MESIC", 5),
                ],
            },
            {
                "nazev": "Disney+",
                "domena": "disneyplus.com",
                "kategorie": "Video",
                "url_spravy": "https://www.disneyplus.com/account",
                "tarify": [
                    ("Standard", Decimal("199.00"), "CZK", "MESIC", 2),
                    ("Premium", Decimal("299.00"), "CZK", "MESIC", 4),
                ],
            },
            {
                "nazev": "ChatGPT Plus",
                "domena": "openai.com",
                "kategorie": "AI",
                "url_spravy": "https://chatgpt.com",
                "tarify": [
                    ("Plus", Decimal("20.00"), "USD", "MESIC", 1),
                ],
            },
            {
                "nazev": "iCloud+",
                "domena": "icloud.com",
                "kategorie": "Cloud",
                "url_spravy": "https://www.icloud.com",
                "tarify": [
                    ("50 GB", Decimal("25.00"), "CZK", "MESIC", 1),
                    ("200 GB", Decimal("79.00"), "CZK", "MESIC", 4),
                    ("2 TB", Decimal("249.00"), "CZK", "MESIC", 6),
                ],
            },
            {
                "nazev": "Google One",
                "domena": "one.google.com",
                "kategorie": "Cloud",
                "url_spravy": "https://one.google.com",
                "tarify": [
                    ("100 GB", Decimal("59.99"), "CZK", "MESIC", 1),
                    ("2 TB", Decimal("299.99"), "CZK", "MESIC", 5),
                ],
            },
            {
                "nazev": "Xbox Game Pass",
                "domena": "xbox.com",
                "kategorie": "Hry",
                "url_spravy": "https://account.microsoft.com/services",
                "tarify": [
                    ("PC Game Pass", Decimal("299.00"), "CZK", "MESIC", 1),
                    ("Ultimate", Decimal("439.00"), "CZK", "MESIC", 1),
                ],
            },
        ]

        for p in poskytovatele_data:
            existuje = SablonaPoskytovatele.query.filter_by(webova_domena=p["domena"]).first()
            if not existuje:
                novy = SablonaPoskytovatele(
                    id_kategorie=kategorie_map[p["kategorie"]],
                    nazev_sluzby=p["nazev"],
                    webova_domena=p["domena"],
                    url_loga="",
                    url_spravy_odberu=p["url_spravy"],
                    aktivni_v_katalogu=True,
                )
                db.session.add(novy)
                db.session.flush()

                for nazev_t, cena, mena, cyklus, osob in p["tarify"]:
                    db.session.add(
                        SablonaTarifu(
                            id_poskytovatele=novy.id_poskytovatele,
                            kod_meny=mena,
                            nazev_tarifu=nazev_t,
                            orientacni_cena=cena,
                            vychozi_cyklus=cyklus,
                            doporuceny_pocet_osob=osob,
                        )
                    )

        # 4. Testovaci ucty (Admin a bezny uzivatel)
        if not UzivatelskyUcet.query.filter_by(email="admin@subguard.cz").first():
            db.session.add(
                UzivatelskyUcet(
                    email="admin@subguard.cz",
                    prezdivka="admin",
                    heslo_hash=hash_password("Admin1234"),
                    opravneni="ADMIN",
                    mesicni_strop=Decimal("2000.00"),
                    dny_predstihu_upominky=3,
                    aktivni_ucet=True,
                )
            )

        if not UzivatelskyUcet.query.filter_by(email="jan.novak@email.cz").first():
            db.session.add(
                UzivatelskyUcet(
                    email="jan.novak@email.cz",
                    prezdivka="jan_novak",
                    heslo_hash=hash_password("Heslo1234"),
                    opravneni="UZIVATEL",
                    mesicni_strop=Decimal("1000.00"),
                    dny_predstihu_upominky=3,
                    aktivni_ucet=True,
                )
            )

        db.session.commit()
        print("Databaze byla uspesne naplnena zakladnimi daty.")


if __name__ == "__main__":
    seed_database()