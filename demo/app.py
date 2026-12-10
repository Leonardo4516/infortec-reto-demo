"""Panel de seguimiento de consultas (demo ficticia para el reto INFORTECR).

Todos los datos son simulados. No se conecta a WhatsApp, Telegram ni a sistemas de INFORTEC.
"""

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).parent
DB_PATH = BASE / "data.db"
SLA_HOURS = 24

# Estado -> porcentaje de avance que muestra el panel
STATUS_PROGRESS = {
    "recibida": 20,
    "asignada": 40,
    "en_respuesta": 70,
    "respondida": 90,
    "cerrada": 100,
}
NEXT_STATUS = {
    "recibida": "asignada",
    "asignada": "en_respuesta",
    "en_respuesta": "respondida",
    "respondida": "cerrada",
}
AREAS = ["Admisiones", "Presidencia", "Escuelas de formación", "Asesoría jurídica"]

# Reglas de enrutamiento simples por palabras clave
ROUTING_RULES = [
    ("Asesoría jurídica", ["jurídic", "juridic", "asesoría legal", "contrato", "tutela"]),
    ("Escuelas de formación", ["diplomado", "curso", "capellan", "bachiller", "escuela", "teolog"]),
    ("Admisiones", ["inscri", "matrícul", "matricul", "documento", "requisito", "pag", "cuota", "admisi"]),
    ("Presidencia", ["convenio", "alianza", "directiva", "presidencia"]),
]

SEED = [
    ("Laura Gómez", "Bachiller por ciclos", "Buenas, ¿qué papeles necesito para el bachiller?", 26, "respondida"),
    ("Andrés Ruiz", "Auxiliar en Salud Oral", "¿Cuánto es la inscripción del auxiliar en salud oral?", 4, "en_respuesta"),
    ("Camila Torres", "Inscripción general", "Ya pagué, ¿y ahora qué hago con los documentos?", 30, "asignada"),
    ("Juan Pablo Ríos", "Diplomado en Capellanía", "¿Cuándo empiezan las clases del diplomado?", 52, "recibida"),
    ("Valentina Peña", "Asesoría jurídica", "Necesito asesoría sobre un contrato de trabajo", 8, "cerrada"),
    ("Santiago Mora", "Escuela de formación ministerial", "¿Dan becas para la escuela ministerial?", 12, "respondida"),
    ("Daniela Ortiz", "Inscripción general", "¿Puedo pagar la matrícula en cuotas?", 2, "recibida"),
    ("Felipe Castro", "Diplomado en Psicopedagogía", "¿Es virtual o presencial?", 40, "asignada"),
    ("Sofía Herrera", "Bachiller por ciclos", "¿Cuánto dura el bachiller?", 3, "cerrada"),
    ("Mateo Vargas", "Consulta general", "hola, quiero info", 6, "recibida"),
]


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="minutes")


def route(message: str, program: str) -> str | None:
    text = f"{message} {program}".lower()
    for area, words in ROUTING_RULES:
        if any(w in text for w in words):
            return area
    # Una consulta concreta siempre llega a Admisiones; solo los mensajes muy vagos quedan sin área
    palabras = [p for p in re.findall(r"\w+", text) if len(p) > 2]
    return "Admisiones" if len(palabras) >= 3 else None


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS procesos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                aspirante TEXT,
                canal TEXT,
                programa TEXT,
                mensaje TEXT,
                area TEXT,
                estado TEXT,
                creado TEXT,
                primera_respuesta TEXT
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS asesorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                aspirante TEXT,
                canal TEXT,
                fecha TEXT,
                estado TEXT,
                enlace TEXT
            )"""
        )
        columnas = {r["name"] for r in conn.execute("PRAGMA table_info(asesorias)")}
        if "chat_id" not in columnas:
            conn.execute("ALTER TABLE asesorias ADD COLUMN chat_id TEXT")
        if conn.execute("SELECT COUNT(*) FROM asesorias").fetchone()[0] == 0:
            for i, (nombre, dias, hora) in enumerate([("Laura Gómez", 1, 10), ("Santiago Mora", 2, 15), ("Felipe Castro", 3, 9)], start=1):
                fecha = (now_utc() + timedelta(days=dias)).replace(hour=hora, minute=0, second=0, microsecond=0)
                conn.execute(
                    "INSERT INTO asesorias (codigo, aspirante, canal, fecha, estado, enlace) VALUES (?, ?, ?, ?, 'agendada', ?)",
                    (f"ASE-{i:03d}", nombre, "Telegram (simulado)", iso(fecha), f"https://meet.example.test/infortecr-{i:03d}"),
                )
        if conn.execute("SELECT COUNT(*) FROM procesos").fetchone()[0] == 0:
            base = now_utc()
            for i, (aspirante, programa, mensaje, horas, estado) in enumerate(SEED, start=1):
                creado = base - timedelta(hours=horas)
                area = route(mensaje, programa) or "Sin área"
                primera = iso(creado + timedelta(hours=2)) if estado not in ("recibida", "asignada") else None
                conn.execute(
                    """INSERT INTO procesos (codigo, aspirante, canal, programa, mensaje, area, estado, creado, primera_respuesta)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (f"INF-{i:04d}", aspirante, "Telegram (simulado)", programa, mensaje, area, estado, iso(creado), primera),
                )


HORAS_ASESORIA = [9, 10, 11, 14, 15, 16]  # horarios de atención simulados
DIAS_ASESORIA = 5  # próximos días hábiles que se ofrecen


def slots_libres(conn: sqlite3.Connection) -> list[datetime]:
    """Próximos horarios de asesoría que no están ocupados, empezando mañana."""
    ocupados = {r["fecha"] for r in conn.execute("SELECT fecha FROM asesorias WHERE estado = 'agendada'")}
    libres, dia = [], now_utc().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    while len(libres) < DIAS_ASESORIA * len(HORAS_ASESORIA) and dia < now_utc() + timedelta(days=30):
        if dia.weekday() < 5:
            for hora in HORAS_ASESORIA:
                candidato = dia.replace(hour=hora)
                if iso(candidato) not in ocupados:
                    libres.append(candidato)
        dia += timedelta(days=1)
    return libres


def asesoria_dict(row: sqlite3.Row) -> dict:
    fecha = datetime.fromisoformat(row["fecha"])
    return {
        "codigo": row["codigo"],
        "aspirante": row["aspirante"],
        "canal": row["canal"],
        "fecha": fecha.strftime("%Y-%m-%d"),
        "hora": fecha.strftime("%H:%M"),
        "estado": row["estado"],
        "enlace": row["enlace"],
    }


def alert_info(row: sqlite3.Row) -> dict:
    """Calcula si el proceso está en alerta por tiempo o por falta de área."""
    creado = datetime.fromisoformat(row["creado"])
    horas = (now_utc() - creado).total_seconds() / 3600
    motivo = None
    if row["area"] == "Sin área" and row["estado"] != "cerrada":
        motivo = "Sin área asignada"
    elif row["estado"] in ("recibida", "asignada") and horas > SLA_HOURS:
        motivo = f"Lleva más de {SLA_HOURS} h sin respuesta"
    return {"alerta": motivo is not None, "motivo": motivo, "horas": round(horas, 1)}


def to_dict(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["avance"] = STATUS_PROGRESS[row["estado"]]
    data.update(alert_info(row))
    return data


class NuevaConsulta(BaseModel):
    aspirante: str
    canal: str = "Telegram (simulado)"
    programa: str = ""
    mensaje: str


app = FastAPI(title="Panel de seguimiento INFORTECR (demo)")
init_db()


@app.get("/api/procesos")
def listar(area: str | None = None, estado: str | None = None):
    query = "SELECT * FROM procesos WHERE 1=1"
    params: list[str] = []
    if area:
        query += " AND area = ?"
        params.append(area)
    if estado:
        query += " AND estado = ?"
        params.append(estado)
    query += " ORDER BY creado DESC"
    with connect() as conn:
        return [to_dict(r) for r in conn.execute(query, params)]


@app.get("/api/resumen")
def resumen():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM procesos").fetchall()
    items = [to_dict(r) for r in rows]
    activos = [i for i in items if i["estado"] != "cerrada"]
    respondidos = [i for i in items if i["primera_respuesta"]]
    tiempos = []
    for i in respondidos:
        creado = datetime.fromisoformat(i["creado"])
        primera = datetime.fromisoformat(i["primera_respuesta"])
        tiempos.append((primera - creado).total_seconds() / 3600)
    por_area = {a: 0 for a in AREAS + ["Sin área"]}
    for i in items:
        por_area[i["area"]] = por_area.get(i["area"], 0) + 1
    return {
        "total": len(items),
        "activos": len(activos),
        "cerrados": len(items) - len(activos),
        "avance_promedio": round(sum(i["avance"] for i in items) / len(items)) if items else 0,
        "en_alerta": sum(1 for i in items if i["alerta"]),
        "tiempo_primera_respuesta_h": round(sum(tiempos) / len(tiempos), 1) if tiempos else None,
        "sla_horas": SLA_HOURS,
        "por_area": por_area,
        "areas": AREAS,
    }


@app.post("/api/procesos", status_code=201)
def crear(nueva: NuevaConsulta):
    """Registra una consulta que llega desde el canal simulado (Telegram)."""
    area = route(nueva.mensaje, nueva.programa) or "Sin área"
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM procesos").fetchone()[0]
        codigo = f"INF-{total + 1:04d}"
        conn.execute(
            """INSERT INTO procesos (codigo, aspirante, canal, programa, mensaje, area, estado, creado, primera_respuesta)
               VALUES (?, ?, ?, ?, ?, ?, 'recibida', ?, NULL)""",
            (codigo, nueva.aspirante, nueva.canal, nueva.programa, nueva.mensaje, area, iso(now_utc())),
        )
        row = conn.execute("SELECT * FROM procesos WHERE codigo = ?", (codigo,)).fetchone()
    return to_dict(row)


@app.post("/api/procesos/{codigo}/area")
def asignar_area(codigo: str, area: str):
    """Asigna un área a una consulta que quedó sin área (lo hace una persona del equipo)."""
    if area not in AREAS:
        raise HTTPException(422, "Área no válida")
    with connect() as conn:
        row = conn.execute("SELECT * FROM procesos WHERE codigo = ?", (codigo,)).fetchone()
        if row is None:
            raise HTTPException(404, "Proceso no encontrado")
        estado = "asignada" if row["estado"] == "recibida" else row["estado"]
        conn.execute("UPDATE procesos SET area = ?, estado = ? WHERE codigo = ?", (area, estado, codigo))
        row = conn.execute("SELECT * FROM procesos WHERE codigo = ?", (codigo,)).fetchone()
    return to_dict(row)


@app.post("/api/procesos/{codigo}/avanzar")
def avanzar(codigo: str):
    """Avanza el estado de un proceso (lo usa el equipo de admisiones simulado)."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM procesos WHERE codigo = ?", (codigo,)).fetchone()
        if row is None:
            raise HTTPException(404, "Proceso no encontrado")
        nuevo = NEXT_STATUS.get(row["estado"])
        if nuevo is None:
            raise HTTPException(409, "El proceso ya está cerrado")
        primera = row["primera_respuesta"]
        if nuevo == "respondida" and not primera:
            primera = iso(now_utc())
        conn.execute(
            "UPDATE procesos SET estado = ?, primera_respuesta = ? WHERE codigo = ?",
            (nuevo, primera, codigo),
        )
        row = conn.execute("SELECT * FROM procesos WHERE codigo = ?", (codigo,)).fetchone()
    return to_dict(row)


class NuevaAsesoria(BaseModel):
    aspirante: str
    canal: str = "Telegram (simulado)"
    chat_id: str | None = None


@app.get("/api/asesorias")
def listar_asesorias():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM asesorias ORDER BY fecha").fetchall()
    return [asesoria_dict(r) for r in rows]


@app.post("/api/asesorias", status_code=201)
def agendar_asesoria(nueva: NuevaAsesoria):
    """Reserva el primer horario libre. El enlace de reunión es simulado (no es Google Meet)."""
    with connect() as conn:
        libres = slots_libres(conn)
        if not libres:
            raise HTTPException(409, "No hay horarios libres en los próximos días")
        fecha = libres[0]
        total = conn.execute("SELECT COUNT(*) FROM asesorias").fetchone()[0]
        codigo = f"ASE-{total + 1:03d}"
        conn.execute(
            "INSERT INTO asesorias (codigo, aspirante, canal, fecha, estado, enlace) VALUES (?, ?, ?, ?, 'agendada', ?)",
            (codigo, nueva.aspirante, nueva.canal, iso(fecha), f"https://meet.example.test/infortecr-{total + 1:03d}"),
        )
        row = conn.execute("SELECT * FROM asesorias WHERE codigo = ?", (codigo,)).fetchone()
    return asesoria_dict(row)


class AccionAsesoria(BaseModel):
    accion: str  # confirmar | cancelar | aplazar
    fecha: str | None = None  # AAAA-MM-DDTHH:MM, solo para aplazar


class AgendarEn(BaseModel):
    aspirante: str
    fecha: str  # AAAA-MM-DDTHH:MM
    canal: str = "Panel (simulado)"
    chat_id: str | None = None


class Pregunta(BaseModel):
    pregunta: str


def valida_horario(texto: str) -> datetime:
    try:
        fecha = datetime.fromisoformat(texto)
    except ValueError:
        raise HTTPException(422, "Fecha no válida")
    if fecha.tzinfo is None:  # las fechas se guardan en UTC, igual que los horarios libres
        fecha = fecha.replace(tzinfo=timezone.utc)
    if fecha.hour not in HORAS_ASESORIA or fecha.weekday() >= 5:
        raise HTTPException(422, "Horario fuera de atención (días hábiles, 9-11 y 14-16 h)")
    return fecha


@app.get("/api/asesorias/libres")
def horarios_libres(dias: int = 5):
    """Próximos horarios libres (texto AAAA-MM-DDTHH:MM) para ofrecerlos en la conversación."""
    with connect() as conn:
        return [iso(h) for h in slots_libres(conn)[: dias * len(HORAS_ASESORIA)]]


@app.get("/api/asesorias/activa")
def asesoria_activa(chat_id: str):
    """La asesoría vigente (agendada o confirmada) de un chat de Telegram, si existe."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM asesorias WHERE chat_id = ? AND estado IN ('agendada', 'confirmada') ORDER BY fecha DESC LIMIT 1",
            (chat_id,),
        ).fetchone()
    return asesoria_dict(row) if row else None


@app.get("/api/asesorias/horarios")
def horarios_del_dia(fecha: str):
    """Estado de cada horario de un día: libre, agendada, confirmada o cancelada."""
    dia = fecha[:10]
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM asesorias WHERE substr(fecha, 1, 10) = ? AND estado != 'cancelada'", (dia,)
        ).fetchall()
    ocupados = {datetime.fromisoformat(r["fecha"]).hour: r for r in rows}
    return [
        {"hora": h, "estado": ocupados[h]["estado"] if h in ocupados else "libre",
         "codigo": ocupados[h]["codigo"] if h in ocupados else None,
         "aspirante": ocupados[h]["aspirante"] if h in ocupados else None}
        for h in HORAS_ASESORIA
    ]


@app.post("/api/asesorias/agendar")
def agendar_en(datos: AgendarEn):
    fecha = valida_horario(datos.fecha)
    with connect() as conn:
        ocupado = conn.execute(
            "SELECT 1 FROM asesorias WHERE fecha = ? AND estado != 'cancelada'", (iso(fecha),)
        ).fetchone()
        if ocupado:
            raise HTTPException(409, "Ese horario ya está ocupado")
        total = conn.execute("SELECT COUNT(*) FROM asesorias").fetchone()[0]
        codigo = f"ASE-{total + 1:03d}"
        conn.execute(
            "INSERT INTO asesorias (codigo, aspirante, canal, fecha, estado, enlace, chat_id) VALUES (?, ?, ?, ?, 'agendada', ?, ?)",
            (codigo, datos.aspirante, datos.canal, iso(fecha), f"https://meet.example.test/infortecr-{total + 1:03d}", datos.chat_id),
        )
        row = conn.execute("SELECT * FROM asesorias WHERE codigo = ?", (codigo,)).fetchone()
    return asesoria_dict(row)


@app.post("/api/asesorias/{codigo}/accion")
def accion_asesoria(codigo: str, datos: AccionAsesoria):
    with connect() as conn:
        row = conn.execute("SELECT * FROM asesorias WHERE codigo = ?", (codigo,)).fetchone()
        if row is None:
            raise HTTPException(404, "Asesoría no encontrada")
        if row["estado"] == "cancelada":
            raise HTTPException(409, "La asesoría ya está cancelada")
        if datos.accion == "confirmar":
            conn.execute("UPDATE asesorias SET estado = 'confirmada' WHERE codigo = ?", (codigo,))
        elif datos.accion == "cancelar":
            conn.execute("UPDATE asesorias SET estado = 'cancelada' WHERE codigo = ?", (codigo,))
        elif datos.accion == "aplazar":
            fecha = valida_horario(datos.fecha or "")
            ocupado = conn.execute(
                "SELECT 1 FROM asesorias WHERE fecha = ? AND estado != 'cancelada' AND codigo != ?", (iso(fecha), codigo)
            ).fetchone()
            if ocupado:
                raise HTTPException(409, "Ese horario ya está ocupado")
            conn.execute("UPDATE asesorias SET fecha = ?, estado = 'agendada' WHERE codigo = ?", (iso(fecha), codigo))
        else:
            raise HTTPException(422, "Acción no válida")
        row = conn.execute("SELECT * FROM asesorias WHERE codigo = ?", (codigo,)).fetchone()
    return asesoria_dict(row)


@app.post("/api/preguntar")
def preguntar(datos: Pregunta):
    """Asistente RAG: responde con fragmentos del sitio de INFORTECR y su fuente."""
    import rag

    return rag.responder(datos.pregunta)


app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")
