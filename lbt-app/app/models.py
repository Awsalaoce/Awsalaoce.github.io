"""Databasens tabeller. Samma idé som i Google Sheets, men som Python-klasser."""
from datetime import datetime
import os
from pathlib import Path
from zoneinfo import ZoneInfo
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel, create_engine, Session, select

STATUSAR = ["Väntar", "Pågår", "Klar"]
TZ = ZoneInfo("Europe/Stockholm")


def nu() -> datetime:
    """Svensk tid, med tidszon."""
    return datetime.now(TZ)


class Tjanst(SQLModel, table=True):
    """Prislistan (fliken 'Tjänster' i arket)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    namn: str = Field(unique=True)
    pris: int  # föreslaget pris i kr


class BesokTjanst(SQLModel, table=True):
    """En rad per tjänst i ett besök. Här kan priset ändras för just den bilen."""
    id: Optional[int] = Field(default=None, primary_key=True)
    besok_id: int = Field(foreign_key="besok.id")
    namn: str
    pris: int
    besok: "Besok" = Relationship(back_populates="tjanster")


class Besok(SQLModel, table=True):
    """En rad per bil som kommer in (fliken 'Visits')."""
    id: Optional[int] = Field(default=None, primary_key=True)
    regnr: str = Field(index=True)
    ankomst: datetime = Field(default_factory=nu)
    status: str = "Väntar"
    betald: bool = False
    anteckningar: str = ""
    arbetare: str = ""          # framtida tillägg: vem jobbade på bilen
    kund_telefon: str = ""      # framtida tillägg: SMS när bilen är klar
    tjanster: list[BesokTjanst] = Relationship(back_populates="besok")

    @property
    def totalt(self) -> int:
        return sum(t.pris for t in self.tjanster)

    @property
    def aktiv(self) -> bool:
        """Samma regel som slicen 'Aktiva' i AppSheet."""
        return self.status != "Klar" or not self.betald


DB_FILE = Path(__file__).resolve().parent.parent / "lbt.db"
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("LBT_DATABASE_URL")
    or f"sqlite:///{DB_FILE}"
)
if os.getenv("RENDER") and (
    not os.getenv("DATABASE_URL") or DATABASE_URL.startswith("sqlite")
):
    raise RuntimeError("Configure a persistent PostgreSQL DATABASE_URL for production.")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

engine_options = {"pool_pre_ping": True}
if DATABASE_URL.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}
engine = create_engine(DATABASE_URL, **engine_options)


def skapa_databas() -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        if not s.exec(select(Tjanst)).first():
            for namn, pris in [("Utvändig tvätt", 300), ("Invändig tvätt", 300),
                               ("Komplett tvätt", 450), ("Polering", 1000),
                               ("Däckbyte", 400), ("Oljebyte", 700), ("Reparation", 0)]:
                s.add(Tjanst(namn=namn, pris=pris))
            s.commit()
