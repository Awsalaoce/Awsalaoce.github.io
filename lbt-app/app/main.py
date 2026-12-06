"""LBT Bilservice: webbappen. Starta med:  uvicorn app.main:app --reload"""

import os
from pathlib import Path
import re
import secrets

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from . import ai
from .models import STATUSAR, TZ, nu, Besok, BesokTjanst, Tjanst, engine, skapa_databas

app = FastAPI(title="LBT Bilservice")
APP_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
mallar = Jinja2Templates(directory=str(APP_DIR / "templates"))
mallar.env.globals["tz"] = TZ
skapa_databas()

basic_auth = HTTPBasic(auto_error=False)


def autentisera(credentials: HTTPBasicCredentials | None = Depends(basic_auth)) -> None:
    password = os.getenv("LBT_APP_PASSWORD")
    if not password:
        if os.getenv("RENDER"):
            raise HTTPException(status_code=503, detail="Appen är inte konfigurerad. Sätt LBT_APP_PASSWORD.")
        return
    expected_user = os.getenv("LBT_APP_USER", "owner")
    if credentials is None or not (
        secrets.compare_digest(credentials.username, expected_user)
        and secrets.compare_digest(credentials.password, password)
    ):
        raise HTTPException(
            status_code=401,
            detail="Logga in för att fortsätta.",
            headers={"WWW-Authenticate": "Basic"},
        )


secure_router = APIRouter(dependencies=[Depends(autentisera)])


def alla_besok(s: Session) -> list[Besok]:
    return list(s.exec(select(Besok).order_by(Besok.ankomst)))


def hitta_bil(s: Session, bid: int) -> Besok:
    b = s.get(Besok, bid)
    if b is None:
        raise HTTPException(status_code=404, detail="Bilen hittades inte.")
    return b


@app.get("/health")
def health():
    return {"status": "ok", "app": "LBT Bilservice"}


# ---------- Skärmar (samma tre flikar som i AppSheet) ----------

@secure_router.get("/", response_class=HTMLResponse)
def idag(request: Request):
    with Session(engine) as s:
        bilar = [b for b in alla_besok(s) if b.aktiv]
        grupper = {st: [b for b in bilar if b.status == st] for st in STATUSAR}
        rakna = {"Väntar": len(grupper["Väntar"]), "Pågår": len(grupper["Pågår"]),
                 "Ej betald": sum(1 for b in bilar if b.status == "Klar")}
        return mallar.TemplateResponse(request, "idag.html",
                                       {"grupper": grupper, "rakna": rakna, "flik": "idag"})


@secure_router.get("/ej-betald", response_class=HTMLResponse)
def ej_betald(request: Request):
    with Session(engine) as s:
        bilar = [b for b in alla_besok(s) if b.status == "Klar" and not b.betald]
        return mallar.TemplateResponse(request, "lista.html",
                                       {"bilar": bilar, "rubrik": "Ej betald", "flik": "ej"})


@secure_router.get("/historik", response_class=HTMLResponse)
def historik(request: Request, sok: str = ""):
    with Session(engine) as s:
        bilar = list(reversed(alla_besok(s)))
        if sok:
            bilar = [b for b in bilar if ai.stada_regnr(sok) in b.regnr]
        return mallar.TemplateResponse(request, "lista.html",
                                       {"bilar": bilar, "rubrik": "Historik", "flik": "hist", "sok": sok})


# ---------- Ny bil ----------

@secure_router.get("/ny", response_class=HTMLResponse)
def ny_bil(request: Request):
    with Session(engine) as s:
        tjanster = list(s.exec(select(Tjanst)))
        return mallar.TemplateResponse(request, "ny.html", {"tjanster": tjanster, "flik": ""})


@secure_router.post("/ny")
def spara_ny(regnr: str = Form(...), tjanst_id: list[int] = Form(default=[]),
             anteckningar: str = Form(""), kund_telefon: str = Form("")):
    stadat_regnr = ai.stada_regnr(regnr)
    if len(stadat_regnr) < 5:
        raise HTTPException(status_code=400, detail="Ange ett giltigt registreringsnummer.")
    with Session(engine) as s:
        besok = Besok(regnr=stadat_regnr, anteckningar=anteckningar.strip(),
                      kund_telefon=kund_telefon)
        for tid in tjanst_id:
            t = s.get(Tjanst, tid)
            if t is not None:
                besok.tjanster.append(BesokTjanst(namn=t.namn, pris=t.pris))
        s.add(besok)
        s.commit()
    return RedirectResponse("/", status_code=303)


@secure_router.post("/las-skylt")
async def las_skylt(foto: UploadFile = File(...)):
    """AI: fotot på bilen -> regnummer, som fylls i formuläret automatiskt."""
    if foto.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(status_code=400, detail="Välj en JPEG-, PNG- eller WebP-bild.")
    bild = await foto.read()
    if len(bild) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Bilden får vara max 10 MB.")
    regnr = ai.las_regnr(bild, foto.content_type or "image/jpeg")
    return JSONResponse({"regnr": regnr})


# ---------- En bil: knapparna Starta och Klar och betald ----------

@secure_router.get("/bil/{bid}", response_class=HTMLResponse)
def visa_bil(request: Request, bid: int):
    with Session(engine) as s:
        b = hitta_bil(s, bid)
        return mallar.TemplateResponse(request, "bil.html", {"b": b, "tjanster": b.tjanster, "flik": ""})


@secure_router.post("/bil/{bid}/starta")
def starta(bid: int):
    with Session(engine) as s:
        b = hitta_bil(s, bid)
        if b.status == "Väntar":
            b.status = "Pågår"
            s.commit()
    return RedirectResponse(f"/bil/{bid}", status_code=303)


@secure_router.post("/bil/{bid}/klar")
def markera_klar(bid: int):
    with Session(engine) as s:
        b = hitta_bil(s, bid)
        b.status = "Klar"
        s.commit()
    return RedirectResponse(f"/bil/{bid}", status_code=303)


@secure_router.post("/bil/{bid}/betald")
def markera_betald(bid: int):
    with Session(engine) as s:
        b = hitta_bil(s, bid)
        if b.status != "Klar":
            raise HTTPException(status_code=400, detail="Bilen måste vara klar innan den kan markeras som betald.")
        b.betald = True
        s.commit()
    return RedirectResponse(f"/bil/{bid}", status_code=303)


@secure_router.post("/bil/{bid}/klar-betald")
def klar_betald(bid: int):
    """Bakåtkompatibilitet för befintliga integrationslänkar."""
    markera_klar(bid)
    markera_betald(bid)
    return RedirectResponse("/", status_code=303)


@secure_router.post("/bil/{bid}/ta-bort")
def ta_bort_bil(bid: int):
    with Session(engine) as s:
        b = hitta_bil(s, bid)
        for rad in list(b.tjanster):
            s.delete(rad)
        s.delete(b)
        s.commit()
    return RedirectResponse("/", status_code=303)


@secure_router.post("/bil/{bid}/pris/{tid}")
def andra_pris(bid: int, tid: int, pris: int = Form(...)):
    """Priset är bara ett förslag: arbetaren kan ändra det för just den här bilen."""
    with Session(engine) as s:
        hitta_bil(s, bid)
        rad = s.get(BesokTjanst, tid)
        if rad is None or rad.besok_id != bid:
            raise HTTPException(status_code=404, detail="Tjänstraden hittades inte.")
        rad.pris = max(0, pris)
        s.commit()
    return RedirectResponse(f"/bil/{bid}", status_code=303)


@secure_router.post("/bil/{bid}/detaljer")
def spara_detaljer(bid: int, kund_telefon: str = Form(default="", max_length=32),
                   anteckningar: str = Form(default="", max_length=1000)):
    telefon = kund_telefon.strip()
    if telefon and not re.fullmatch(r"[0-9+() \-]{5,32}", telefon):
        raise HTTPException(status_code=400, detail="Kontrollera telefonnumret.")
    with Session(engine) as s:
        b = hitta_bil(s, bid)
        b.kund_telefon = telefon
        b.anteckningar = anteckningar.strip()
        s.commit()
    return RedirectResponse(f"/bil/{bid}", status_code=303)


# ---------- Tjänsteprislista ----------

@secure_router.get("/tjanster", response_class=HTMLResponse)
def tjanster(request: Request):
    with Session(engine) as s:
        lista = list(s.exec(select(Tjanst).order_by(Tjanst.namn)))
        return mallar.TemplateResponse(request, "tjanster.html",
                                       {"tjanster": lista, "flik": "tjanster"})


@secure_router.post("/tjanster")
def spara_tjanst(namn: str = Form(...), pris: int = Form(...)):
    namn = namn.strip()
    if not namn:
        raise HTTPException(status_code=400, detail="Ange ett namn på tjänsten.")
    with Session(engine) as s:
        befintlig = s.exec(select(Tjanst).where(Tjanst.namn == namn)).first()
        if befintlig is not None:
            raise HTTPException(status_code=400, detail="Tjänsten finns redan.")
        s.add(Tjanst(namn=namn, pris=max(0, pris)))
        s.commit()
    return RedirectResponse("/tjanster", status_code=303)


@secure_router.post("/tjanster/{tid}/pris")
def andra_tjanstpris(tid: int, pris: int = Form(...)):
    with Session(engine) as s:
        tjanst = s.get(Tjanst, tid)
        if tjanst is None:
            raise HTTPException(status_code=404, detail="Tjänsten hittades inte.")
        tjanst.pris = max(0, pris)
        s.commit()
    return RedirectResponse("/tjanster", status_code=303)


@secure_router.post("/tjanster/{tid}/ta-bort")
def ta_bort_tjanst(tid: int):
    with Session(engine) as s:
        tjanst = s.get(Tjanst, tid)
        if tjanst is None:
            raise HTTPException(status_code=404, detail="Tjänsten hittades inte.")
        s.delete(tjanst)
        s.commit()
    return RedirectResponse("/tjanster", status_code=303)


# ---------- Dagens sammanfattning (AI) ----------

@secure_router.get("/sammanfattning", response_class=HTMLResponse)
def sammanfattning(request: Request):
    with Session(engine) as s:
        idag_ = [b for b in alla_besok(s) if b.ankomst.astimezone(TZ).date() == nu().date()]
        obetalda = [b for b in idag_ if not b.betald]
        siffror = {"antal": len(idag_),
                   "intakt": sum(b.totalt for b in idag_ if b.betald),
                   "obetalda": len(obetalda),
                   "obetalt_kr": sum(b.totalt for b in obetalda)}
        text = ai.dagens_sammanfattning(siffror)
        return mallar.TemplateResponse(request, "sammanfattning.html",
                                       {"s": siffror, "text": text, "flik": "sum"})


app.include_router(secure_router)
