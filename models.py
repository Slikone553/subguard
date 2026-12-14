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