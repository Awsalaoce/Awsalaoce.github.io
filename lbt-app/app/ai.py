"""AI-funktioner: läsa regnummer från foto och skriva dagens sammanfattning."""
import base64
import logging
import os
import re

MODELL = os.getenv("LBT_AI_MODELL", "claude-3-5-haiku-latest")
logger = logging.getLogger(__name__)


def _klient():
    # Kräver en API-nyckel: sätt miljövariabeln ANTHROPIC_API_KEY.
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    import anthropic
    return anthropic.Anthropic()


def stada_regnr(text: str) -> str:
    """Behåller bara bokstäver och siffror: 'abc 123' -> 'ABC123'."""
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def las_regnr(bild: bytes, mediatyp: str = "image/jpeg") -> str | None:
    """Skickar fotot till AI:n och får tillbaka regnumret, eller None."""
    klient = _klient()
    if klient is None:
        return None
    try:
        svar = klient.messages.create(
            model=MODELL,
            max_tokens=20,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": mediatyp,
                                             "data": base64.b64encode(bild).decode()}},
                {"type": "text", "text": "Läs den svenska registreringsskylten på bilden. "
                                         "Svara ENDAST med regnumret, t.ex. ABC123. "
                                         "Om ingen skylt syns, svara INGEN."},
            ]}],
        )
        text = stada_regnr(svar.content[0].text)
        return None if not text or text == "INGEN" else text
    except Exception:
        logger.exception("Could not read the registration plate with the AI service.")
        return None


def dagens_sammanfattning(siffror: dict) -> str:
    """Kort text till ägaren. Utan API-nyckel används en enkel mall."""
    mall = (f"Idag: {siffror['antal']} bilar, {siffror['intakt']} kr in, "
            f"{siffror['obetalda']} obetalda ({siffror['obetalt_kr']} kr).")
    klient = _klient()
    if klient is None:
        return mall
    try:
        svar = klient.messages.create(
            model=MODELL, max_tokens=200,
            messages=[{"role": "user", "content":
                       "Skriv en kort, vänlig dagssammanfattning på svenska (max 3 meningar) "
                       f"till ägaren av en biltvätt utifrån dessa siffror: {siffror}. "
                       "Hitta inte på några siffror."}],
        )
        return svar.content[0].text.strip()
    except Exception:
        logger.exception("Could not generate the daily summary with the AI service.")
        return mall
