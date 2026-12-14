from datetime import datetime, timezone
from flask_login import UserMixin
from extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class KategorieSluzeb(db.Model):
    __tablename__ = "kategorie_sluzeb"

    id_kategorie = db.Column(db.Integer, primary_key=True)
    nazev_kategorie = db.Column(db.String(50), unique=True, nullable=False)
    kod_barvy = db.Column(db.String(7), nullable=False)

    sablony = db.relationship("SablonaPoskytovatele", back_populates="kategorie", lazy=True)
    odbery = db.relationship("OsobniOdber", back_populates="kategorie", lazy=True)


class KurzovniListekCnb(db.Model):
    __tablename__ = "kurzovni_listek_cnb"

    kod_meny = db.Column(db.String(3), primary_key=True)
    kurz_vuci_czk = db.Column(db.Numeric(10, 4), nullable=False)
    datum_synchronizace = db.Column(db.DateTime, nullable=False, default=utc_now)

    class SablonaPoskytovatele(db.Model):
        __tablename__ = "sablona_poskytovatele"

        id_poskytovatele = db.Column(db.Integer, primary_key=True)
        id_kategorie = db.Column(
            db.Integer, db.ForeignKey("kategorie_sluzeb.id_kategorie"), nullable=False
        )
        nazev_sluzby = db.Column(db.String(80), nullable=False)
        webova_domena = db.Column(db.String(100), unique=True, nullable=False)
        url_loga = db.Column(db.String(255), nullable=False, default="")
        url_spravy_odberu = db.Column(db.String(255), nullable=True)
        aktivni_v_katalogu = db.Column(db.Boolean, nullable=False, default=True)

        kategorie = db.relationship("KategorieSluzeb", back_populates="sablony")
        tarify = db.relationship(
            "SablonaTarifu", back_populates="poskytovatel", cascade="all, delete-orphan", lazy=True
        )


class SablonaTarifu(db.Model):
    __tablename__ = "sablona_tarifu"

    id_tarifu = db.Column(db.Integer, primary_key=True)
    id_poskytovatele = db.Column(
        db.Integer, db.ForeignKey("sablona_poskytovatele.id_poskytovatele"), nullable=False
    )
    kod_meny = db.Column(
        db.String(3), db.ForeignKey("kurzovni_listek_cnb.kod_meny"), nullable=False
    )
    nazev_tarifu = db.Column(db.String(60), nullable=False)
    orientacni_cena = db.Column(db.Numeric(10, 2), nullable=False)
    vychozi_cyklus = db.Column(db.Enum("MESIC", "ROK", name="vychozi_cyklus_enum"), nullable=False)
    doporuceny_pocet_osob = db.Column(db.Integer, nullable=False, default=1)

    poskytovatel = db.relationship("SablonaPoskytovatele", back_populates="tarify")
    mena = db.relationship("KurzovniListekCnb")

    class UzivatelskyUcet(UserMixin, db.Model):
        __tablename__ = "uzivatelsky_ucet"

        id_uctu = db.Column(db.Integer, primary_key=True)
        email = db.Column(db.String(120), unique=True, nullable=False)
        prezdivka = db.Column(db.String(60), unique=True, nullable=False)
        heslo_hash = db.Column(db.String(255), nullable=False)
        opravneni = db.Column(
            db.Enum("UZIVATEL", "ADMIN", name="opravneni_enum"),
            nullable=False,
            default="UZIVATEL",
        )
        mesicni_strop = db.Column(db.Numeric(10, 2), nullable=True)
        dny_predstihu_upominky = db.Column(db.Integer, nullable=False, default=3)
        aktivni_ucet = db.Column(db.Boolean, nullable=False, default=True)
        datum_registrace = db.Column(db.DateTime, nullable=False, default=utc_now)

        odbery = db.relationship(
            "OsobniOdber", back_populates="vlastnik", cascade="all, delete-orphan", lazy=True
        )
        upominky = db.relationship(
            "UpominkaPlatby", back_populates="ucet", cascade="all, delete-orphan", lazy=True
        )

        def get_id(self):
            return str(self.id_uctu)

        @property
        def is_active(self):
            return self.aktivni_ucet

        @property
        def is_admin(self):
            return self.opravneni == "ADMIN"

        class OsobniOdber(db.Model):
            __tablename__ = "osobni_odber"

            id_odberu = db.Column(db.Integer, primary_key=True)
            id_vlastnika = db.Column(
                db.Integer, db.ForeignKey("uzivatelsky_ucet.id_uctu"), nullable=False
            )
            id_kategorie = db.Column(
                db.Integer, db.ForeignKey("kategorie_sluzeb.id_kategorie"), nullable=False
            )
            id_sablony_tarifu = db.Column(
                db.Integer, db.ForeignKey("sablona_tarifu.id_tarifu"), nullable=True
            )
            kod_meny = db.Column(
                db.String(3), db.ForeignKey("kurzovni_listek_cnb.kod_meny"), nullable=False
            )
            vlastni_oznaceni = db.Column(db.String(80), nullable=False)
            uctovana_castka = db.Column(db.Numeric(10, 2), nullable=False)
            platebni_cyklus = db.Column(
                db.Enum("MESIC", "CTVRTLETI", "POLOLETI", "ROK", name="platebni_cyklus_enum"),
                nullable=False,
            )
            pocet_podilniku = db.Column(db.Integer, nullable=False, default=1)
            rezim_free_trial = db.Column(db.Boolean, nullable=False, default=False)
            konec_zkusebni_doby = db.Column(db.Date, nullable=True)
            termin_dalsi_platby = db.Column(db.Date, nullable=False)
            stav_odberu = db.Column(
                db.Enum("TRIAL", "AKTIVNI", "POZASTAVENO", "UKONCENO", name="stav_odberu_enum"),
                nullable=False,
                default="AKTIVNI",
            )
            datum_ukonceni = db.Column(db.Date, nullable=True)
            usetrena_castka = db.Column(db.Numeric(10, 2), nullable=True)
            vytvoreno_dne = db.Column(db.DateTime, nullable=False, default=utc_now)

            vlastnik = db.relationship("UzivatelskyUcet", back_populates="odbery")
            kategorie = db.relationship("KategorieSluzeb", back_populates="odbery")
            sablona_tarifu = db.relationship("SablonaTarifu")
            mena = db.relationship("KurzovniListekCnb")
            upominky = db.relationship(
                "UpominkaPlatby", back_populates="odber", cascade="all, delete-orphan", lazy=True
            )

            class UpominkaPlatby(db.Model):
                __tablename__ = "upominka_platby"

                id_upominky = db.Column(db.Integer, primary_key=True)
                id_uctu = db.Column(
                    db.Integer, db.ForeignKey("uzivatelsky_ucet.id_uctu"), nullable=False
                )
                id_odberu = db.Column(
                    db.Integer, db.ForeignKey("osobni_odber.id_odberu"), nullable=False
                )
                typ_udalosti = db.Column(
                    db.Enum("KONEC_TRIALU", "BLIZICI_SE_PLATBA", name="typ_udalosti_enum"),
                    nullable=False,
                )
                text_upozorneni = db.Column(db.String(255), nullable=False)
                datum_udalosti = db.Column(db.Date, nullable=False)
                precteno_v_aplikaci = db.Column(db.Boolean, nullable=False, default=False)

                ucet = db.relationship("UzivatelskyUcet", back_populates="upominky")
                odber = db.relationship("OsobniOdber", back_populates="upominky")