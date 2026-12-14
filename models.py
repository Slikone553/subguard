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