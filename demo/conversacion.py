"""Entiende lo que escribe el aspirante en lenguaje natural (sin comandos).

Detecta la intención (agendar, cancelar, reprogramar, confirmar, negar o pregunta) y
la fecha/hora cuando la menciona. Las horas válidas son las de atención de la asesoría.
"""

import re
import unicodedata
from datetime import datetime, timedelta

HORAS_VALIDAS = [9, 10, 11, 14, 15, 16]
DIAS = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6}


def sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


def intencion(texto: str) -> str:
    t = sin_tildes(texto)
    if re.search(r"\b(cancelar|cancela|anular|ya no puedo|no puedo asistir)\b", t):
        return "cancelar"
    if re.search(r"\b(reprogram|cambiar|aplazar|mover|otra hora|otro dia|otro día|cambio)\b", t):
        return "reprogramar"
    if re.search(r"\b(agendar|agenda|asesoria|asesoría|reunion|reunión|meet|cita|llamada|hablar con|una asesor)\b", sin_tildes(texto)):
        return "agendar"
    if re.fullmatch(r"\s*(si|sí|ok|okay|dale|confirmo|claro|listo|de acuerdo|perfecto|me sirve)[\s.!]*", t):
        return "confirmar"
    if re.fullmatch(r"\s*(no|no gracias|no me sirve|mejor no)[\s.!]*", t):
        return "negar"
    return "pregunta"


def _hora(texto: str) -> int | None:
    """Hora en formato 24 h a partir de textos como '3 pm', '10:30', 'a las 9', '3 de la tarde'."""
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.?m\.?|p\.?m\.?|de la manana|de la mañana|de la tarde|de la noche)?", texto)
    if not m:
        return None
    hora = int(m.group(1))
    sufijo = (m.group(3) or "").replace(".", "")
    if hora > 23:
        return None
    if sufijo.startswith("p") or "tarde" in sufijo or "noche" in sufijo:
        if hora < 12:
            hora += 12
    elif sufijo.startswith("a") or "manana" in sufijo:
        if hora == 12:
            hora = 0
    elif 1 <= hora <= 7:  # sin indicar, 1 a 7 se entiende como tarde (la atención es 9-11 y 14-16)
        hora += 12
    return hora


def fecha_y_hora(texto: str, ahora: datetime) -> datetime | None:
    """Fecha y hora mencionadas (naive). Devuelve None si no hay día u hora claros."""
    t = sin_tildes(texto)
    hora = _hora(t)
    dia = None
    if "pasado manana" in t:
        dia = (ahora + timedelta(days=2)).date()
    elif "manana" in t:
        dia = (ahora + timedelta(days=1)).date()
    elif "hoy" in t:
        dia = ahora.date()
    else:
        for nombre, numero in DIAS.items():
            if nombre in t:
                delta = (numero - ahora.weekday()) % 7 or 7
                dia = (ahora + timedelta(days=delta)).date()
                break
    if dia is None:
        m = re.search(r"\bel (\d{1,2})\b", t)
        if m:
            try:
                dia = ahora.replace(day=int(m.group(1))).date()
                if dia < ahora.date():
                    mes = ahora.month % 12 + 1
                    anio = ahora.year + (1 if mes == 1 else 0)
                    dia = dia.replace(year=anio, month=mes)
            except ValueError:
                dia = None
    if dia is None or hora is None:
        return None
    return datetime(dia.year, dia.month, dia.day, hora)


def dentro_de_atencion(fecha: datetime) -> bool:
    return fecha.weekday() < 5 and fecha.hour in HORAS_VALIDAS


AFIRMAR = r"^\s*(si|sí|ok|okay|dale|confirmo|claro|listo|de acuerdo|perfecto|me sirve|correcto|hazlo|cancela|cancelala|cancelala|cancelar|cancelo|agendala|agendame)\b"
NEGAR = r"^\s*(no|mejor no|no gracias)\b"


def es_si(texto: str) -> bool:
    return re.match(AFIRMAR, sin_tildes(texto)) is not None


def es_no(texto: str) -> bool:
    return re.match(NEGAR, sin_tildes(texto)) is not None
