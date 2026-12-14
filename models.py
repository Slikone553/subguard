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