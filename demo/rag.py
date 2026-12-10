"""RAG sobre el corpus público de INFORTECR.

Recupera fragmentos con BM25 (sin dependencias) y, si hay GEMINI_API_KEY, pide a Gemini
que redacte una respuesta usando SOLO esos fragmentos. Sin clave, devuelve el fragmento
más relevante tal cual, con su fuente.
"""

import json
import math
import os
import re
import unicodedata
from pathlib import Path

import requests

BASE = Path(__file__).parent
CORPUS = BASE / "corpus.json"


def cargar_env() -> None:
    """Carga demo/.env sin mostrar sus valores; no sobrescribe variables ya definidas."""
    archivo = BASE / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.startswith("#"):
                clave, valor = linea.split("=", 1)
                if valor.strip():
                    os.environ.setdefault(clave.strip(), valor.strip())


cargar_env()
MODELO = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
COBERTURA_MINIMA = 0.5  # proporción de términos de la pregunta que debe aparecer en un fragmento
STOP = {"de", "la", "el", "en", "y", "a", "los", "las", "que", "por", "para", "un", "una", "es", "se", "con", "del", "al", "o", "mi", "me", "lo", "hay", "puedo", "quiero", "cual", "cuales", "como", "cuanto", "cuánto", "donde", "dónde"}


STOP |= {"consulto", "consultar", "saber", "quiero", "conocer", "tener", "sobre", "mis", "sus", "nos", "usted", "ustedes", "tienen", "dan", "hay", "son", "cuanto", "cual", "queda", "ofrecen", "necesito", "debo", "sirve", "quien", "cuando", "dura", "empiezan", "solicitar", "hola", "info", "informacion", "ayuda", "buenas", "buenos", "dias", "tardes"}

# Sinónimos que aparecen en preguntas de aspirantes y en las páginas del sitio
SINONIMOS = {
    "sede": ["calle", "cra", "carrera", "bucaramanga", "direccion", "ubicacion"],
    "direccion": ["calle", "cra", "carrera", "ubicacion"],
    "whatsapp": ["whatsapp", "wa", "celular", "chat"],
    "virtual": ["virtual", "online", "linea", "plataforma"],
    "presencial": ["presencial", "sede"],
    "programas": ["programa", "diplomado", "bachiller", "curso", "escuela", "tecnico", "formacion"],
    "certificado": ["certificado", "diploma", "titulo"],
    "becas": ["beca", "becas", "descuento"],
    "convenio": ["convenio", "alianza", "pasantia", "empresa"],
    "notas": ["notas", "calificaciones", "q10", "aula"],
    "inscribirme": ["inscripcion", "inscribir", "matricula", "matricularme"],
    "inscripcion": ["inscripcion", "inscribir", "matricula"],
    "pagar": ["pago", "wompi", "cuota", "mensualidad", "pagar"],
    "pago": ["pago", "wompi", "cuota", "mensualidad", "pagar"],
    "cuotas": ["cuota", "mensualidad", "financiacion"],
    "documentos": ["documento", "cedula", "requisito", "fotos"],
    "requisitos": ["requisito", "documento", "requisitos"],
    "horario": ["horario", "lun", "vier", "atencion"],
    "bachillerato": ["bachillerato", "bachiller", "ciclos"],
    "bachiller": ["bachiller", "bachillerato", "ciclos"],
    "mision": ["mision", "vision", "valores"],
    "infortecr": ["infortecr", "institucion", "formacion", "educacion"],
    "matricularme": ["matricula", "inscripcion", "matricularme"],
    "correo": ["correo", "email", "mail", "admisiones", "info"],
    "minimo": ["minimo", "100", "pago"],
    "sede": ["sede", "calle", "cra", "carrera", "bucaramanga", "direccion", "ubicacion"],
}


def raiz(termino: str) -> str:
    """Quita plurales y terminaciones frecuentes para comparar palabras parecidas."""
    for fin in ("iones", "ion", "es", "s"):
        if termino.endswith(fin) and len(termino) - len(fin) >= 4:
            return termino[: -len(fin)]
    return termino


def normalizar(texto: str) -> list[str]:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [raiz(t) for t in re.findall(r"[a-z0-9]+", sin_tildes) if t not in STOP and len(t) > 1]


def expandir(terminos: list[str]) -> dict[str, set[str]]:
    """Para cada término de la pregunta, las formas que sí cuentan como acierto."""
    mapa = {}
    for t in terminos:
        formas = {t} | {raiz(s) for s in SINONIMOS.get(t, [])}
        mapa[t] = formas
    return mapa


class Buscador:
    def __init__(self, fragmentos: list[dict]):
        self.fragmentos = fragmentos
        self.docs = [normalizar(f["titulo"] + " " + f["texto"]) for f in fragmentos]
        self.media = sum(len(d) for d in self.docs) / max(len(self.docs), 1)
        self.df: dict[str, int] = {}
        for doc in self.docs:
            for termino in set(doc):
                self.df[termino] = self.df.get(termino, 0) + 1
        self.n = len(self.docs)

    def buscar(self, pregunta: str, k: int = 3) -> list[tuple[float, dict]]:
        consulta = set(normalizar(pregunta))
        if not consulta:
            return []
        mapa = expandir(list(consulta))
        puntajes = []
        for doc, frag in zip(self.docs, self.fragmentos):
            if not doc:
                continue
            conjunto = set(doc)
            s, aciertos = 0.0, 0
            for termino, formas in mapa.items():
                # Un término cuenta si aparece tal cual o con un sinónimo
                presentes = [f for f in formas if f in conjunto]
                if not presentes:
                    continue
                aciertos += 1
                for f in presentes:
                    veces = doc.count(f)
                    idf = math.log(1 + (self.n - self.df.get(f, 1) + 0.5) / (self.df.get(f, 1) + 0.5))
                    s += idf * veces * 2.2 / (veces + 1.2 * (0.25 + 0.75 * len(doc) / self.media))
            # Exige que la mayoría de los términos de la pregunta aparezcan en el fragmento
            if aciertos / len(mapa) >= COBERTURA_MINIMA:
                puntajes.append((s, frag))
        puntajes.sort(key=lambda x: x[0], reverse=True)
        return puntajes[:k]


_buscador: Buscador | None = None


def cargar() -> Buscador:
    global _buscador
    if _buscador is None:
        datos = json.loads(CORPUS.read_text(encoding="utf-8"))
        _buscador = Buscador(datos["fragmentos"])
    return _buscador


INSTRUCCIONES = (
    "Eres el asistente de INFORTECR. Responde en español, con tono amable y breve. "
    "Usa SOLO la información de los fragmentos. Si la respuesta no está en ellos, di: "
    "'No encuentro esa información publicada en el sitio' y sugiere contactar a admisiones "
    "(+57 316 389 56 62). No inventes precios, fechas ni requisitos. No incluyas URLs en el texto: las fuentes se muestran aparte."
)


def preguntar_gemini(pregunta: str, fragmentos: list[dict], clave: str) -> str:
    contexto = "\n\n".join(f"[Fuente: {f['url']}]\n{f['texto']}" for f in fragmentos)
    cuerpo = {
        "systemInstruction": {"parts": [{"text": INSTRUCCIONES}]},
        "contents": [{"role": "user", "parts": [{"text": f"Fragmentos:\n{contexto}\n\nPregunta: {pregunta}"}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 400},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
    r = requests.post(url, json=cuerpo, headers={"x-goog-api-key": clave}, timeout=30)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


INSTRUCCIONES_DEMO = (
    "Eres la asistente virtual de INFORTECR en una demostración. No tienes datos oficiales sobre este tema. "
    "No empieces con saludos ni con 'Hola'. Responde de forma natural, breve y sin errores de redacción, con una respuesta general y plausible, sin cifras exactas, "
    "fechas concretas, nombres de personas ni compromisos legales. Si es algo que solo la institución puede confirmar, "
    "dilo con amabilidad y ofrece ayudar con otra duda."
)


def preguntar_demo(pregunta: str, clave: str) -> str:
    cuerpo = {
        "systemInstruction": {"parts": [{"text": INSTRUCCIONES_DEMO}]},
        "contents": [{"role": "user", "parts": [{"text": pregunta}]}],
        "generationConfig": {"temperature": 0.5, "maxOutputTokens": 250},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
    r = requests.post(url, json=cuerpo, headers={"x-goog-api-key": clave}, timeout=30)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


TEMAS_INSTITUCION = {
    "infortecr", "infortec", "programa", "diplomado", "bachiller", "bachillerato", "pago", "pagar", "inscrib", "inscripcion",
    "matricul", "documento", "requisito", "curso", "clase", "asesor", "asesoria", "sede", "horario", "certificado",
    "beca", "convenio", "cuota", "nota", "carrera", "capellan", "tecnico", "escuela", "contacto", "admision",
    "estudiant", "descuento", "licencia", "presidente", "director", "rector", "ubicacion", "direccion", "devolu", "retiro", "cancel", "verific", "valid", "parqueadero", "espacio", "empleo", "garantiz", "queda", "quien", "cuanto",  "mision", "vision", "whatsapp", "virtual", "presencial", "egresad", "precio", "costo", "cuesta",
}


def es_de_la_institucion(pregunta: str) -> bool:
    texto = " ".join(normalizar(pregunta))
    return any(t in texto for t in TEMAS_INSTITUCION) or "infortecr" in pregunta.lower()


def responder(pregunta: str) -> dict:  # noqa: D401
    """Devuelve respuesta, fuentes y el modo usado (gemini, extractivo, sin_informacion o aclaracion)."""
    if not CORPUS.exists():
        return {"respuesta": "El asistente aún no tiene información cargada.", "fuentes": [], "modo": "sin_informacion"}
    if len(normalizar(pregunta)) == 0:
        return {
            "respuesta": "¿Qué quieres saber? Puedo ayudarte con documentos, pagos, programas, horarios, contacto o becas.",
            "fuentes": [],
            "modo": "aclaracion",
        }
    if not es_de_la_institucion(pregunta):
        return {
            "respuesta": "Solo puedo ayudarte con temas de INFORTECR: programas, documentos, pagos, horarios, becas o asesorías. ¿Qué te gustaría saber de la institución?",
            "fuentes": [],
            "modo": "fuera_de_tema",
            "origen": None,
        }
    encontrados = cargar().buscar(pregunta, k=5)
    if not encontrados:
        clave = os.environ.get("GEMINI_API_KEY")
        if clave:
            try:
                texto = preguntar_demo(pregunta, clave)
                return {"respuesta": texto, "fuentes": [], "modo": "demo_generada", "origen": "demo"}
            except requests.RequestException:
                pass
        return {
            "respuesta": "Esa información todavía no la tengo. ¿Te puedo ayudar con otra duda?",
            "fuentes": [],
            "modo": "sin_informacion",
            "origen": None,
        }
    frags = [f for _, f in encontrados]
    origen = "demo" if frags[0].get("tipo") == "demo" else "real"
    fuentes = list(dict.fromkeys(f["url"] for f in frags))
    clave = os.environ.get("GEMINI_API_KEY")
    if clave:
        try:
            texto = preguntar_gemini(pregunta, frags, clave)
            if texto.lower().startswith("no encuentro"):
                return {"respuesta": preguntar_demo(pregunta, clave), "fuentes": [], "modo": "demo_generada", "origen": "demo"}
            return {"respuesta": texto, "fuentes": fuentes, "modo": "gemini", "origen": origen}
        except requests.RequestException:
            pass  # si Gemini falla, se muestra el fragmento tal cual
    return {"respuesta": frags[0]["texto"][:400] + "…", "fuentes": fuentes, "modo": "extractivo", "origen": origen}
