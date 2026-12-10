"""Asistente de INFORTECR en Telegram (demo con datos ficticios).

Conversación natural, sin comandos: responde preguntas con el RAG, agenda asesorías en los
horarios libres, propone alternativas, permite cancelar o reprogramar y envía recordatorios.
Todo se registra en el panel (app.py). No se conecta a WhatsApp ni a sistemas de INFORTEC.
"""

import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

import conversacion as conv

BASE = Path(__file__).parent
PANEL = os.environ.get("PANEL_URL", "http://localhost:8765")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # evita escribir el token en el log
log = logging.getLogger("bot")
ESTADO: dict[int, dict] = {}  # conversación en curso por chat
DIAS_NOMBRE = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
AGENDA_NOMBRE = "Aspirante de Telegram"


def cargar_env() -> None:
    archivo = BASE / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.startswith("#"):
                clave, valor = linea.split("=", 1)
                if valor.strip():
                    os.environ.setdefault(clave.strip(), valor.strip())


def etiqueta(fecha: datetime) -> str:
    return f"{DIAS_NOMBRE[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]} a las {fecha:%H:%M}"


def horarios_libres(maximo: int = 6) -> list[datetime]:
    r = requests.get(f"{PANEL}/api/asesorias/libres", params={"dias": 5}, timeout=5)
    r.raise_for_status()
    return [datetime.fromisoformat(x).replace(tzinfo=None) for x in r.json()][:maximo]


def esta_libre(fecha: datetime) -> bool:
    return any(f == fecha for f in horarios_libres(maximo=200))


def asesoria_activa(chat_id: int) -> dict | None:
    r = requests.get(f"{PANEL}/api/asesorias/activa", params={"chat_id": str(chat_id)}, timeout=5)
    r.raise_for_status()
    return r.json()


def agendar(chat_id: int, fecha: datetime) -> dict:
    r = requests.post(
        f"{PANEL}/api/asesorias/agendar",
        json={"aspirante": AGENDA_NOMBRE, "fecha": fecha.strftime("%Y-%m-%dT%H:%M"), "canal": "Telegram (simulado)", "chat_id": str(chat_id)},
        timeout=5,
    )
    r.raise_for_status()
    return r.json()


def accion(codigo: str, cuerpo: dict) -> None:
    requests.post(f"{PANEL}/api/asesorias/{codigo}/accion", json=cuerpo, timeout=5).raise_for_status()


def ofrecer(fechas: list[datetime]) -> str:
    return "\n".join(f"• {etiqueta(f)}" for f in fechas)


async def recordatorio(context: ContextTypes.DEFAULT_TYPE) -> None:
    datos = context.job.data
    await context.bot.send_message(
        chat_id=context.job.chat_id,
        text=(
            f"Hola, te recuerdo que {datos['cuando']} tienes tu asesoría con INFORTECR.\n"
            "Si ya no puedes asistir, dime y la libero para que otra persona pueda agendar."
        ),
    )


def programar_recordatorios(context: ContextTypes.DEFAULT_TYPE, chat_id: int, codigo: str, fecha: datetime) -> None:
    ahora = datetime.utcnow()  # las fechas de asesorías se guardan en UTC
    for antes, texto in [(timedelta(days=1), "mañana"), (timedelta(hours=2), "en dos horas")]:
        segundos = ((fecha - antes) - ahora).total_seconds()
        if segundos > 0:
            context.job_queue.run_once(
                recordatorio, when=segundos, chat_id=chat_id,
                data={"codigo": codigo, "cuando": f"{texto} a las {fecha:%H:%M}"},
            )


ETIQUETA_ORIGEN = {
    "real": "(información publicada en infortecr.edu.co)",
    "demo": "(respuesta inventada para la demo, no es información oficial de INFORTECR)",
}


def registrar_en_panel(texto: str, cerrada: bool) -> None:
    """Guarda la consulta en el panel para seguimiento; no se muestra al aspirante."""
    try:
        proceso = requests.post(
            f"{PANEL}/api/procesos",
            json={"aspirante": "Aspirante de Telegram", "canal": "Telegram (simulado)", "programa": "", "mensaje": texto},
            timeout=5,
        ).json()
        if cerrada:
            for _ in range(3):
                requests.post(f"{PANEL}/api/procesos/{proceso['codigo']}/avanzar", timeout=5)
    except requests.RequestException as error:
        log.error("No se pudo registrar la consulta: %s", error)


async def responder_pregunta(update: Update, texto: str) -> None:
    try:
        r = requests.post(f"{PANEL}/api/preguntar", json={"pregunta": texto}, timeout=30).json()
    except requests.RequestException as error:
        log.error("El asistente no respondió: %s", error)
        await update.message.reply_text("Se me cruzó un problema para consultarlo. ¿Me repites la pregunta en un momento?")
        return
    if r["modo"] == "aclaracion":
        await update.message.reply_text(r["respuesta"])
        return
    registrar_en_panel(texto, cerrada=r["modo"] in ("gemini", "extractivo", "demo_generada"))
    if r["modo"] in ("gemini", "extractivo", "demo_generada"):
        marca = ETIQUETA_ORIGEN.get(r.get("origen"), "")
        await update.message.reply_text(f"{r['respuesta']}\n\n{marca}".strip())
        return
    # Sin dato confirmado: se responde con honestidad y queda para seguimiento en el panel
    registrar_en_panel(texto, cerrada=False)
    await update.message.reply_text(r["respuesta"])


async def proponer_horarios(update: Update, prefijo: str = "") -> None:
    libres = horarios_libres()
    if not libres:
        await update.message.reply_text("Por ahora no hay horarios libres en los próximos días. Intenta más tarde.")
        return
    await update.message.reply_text(f"{prefijo}Estos horarios están libres:\n{ofrecer(libres)}\n\n¿Cuál te sirve?")


async def manejar_agenda(update: Update, chat_id: int, fecha: datetime | None) -> None:
    if fecha is None:
        ESTADO[chat_id] = {"paso": "elegir"}
        await proponer_horarios(update, "¡Claro! Te puedo agendar una asesoría con admisiones. ")
        return
    if not conv.dentro_de_atencion(fecha):
        ESTADO[chat_id] = {"paso": "elegir"}
        await proponer_horarios(update, "Esa hora no está dentro de la atención (lunes a viernes, 9-11 y 14-16 h). ")
        return
    if not esta_libre(fecha):
        mismos_dia = [f for f in horarios_libres(maximo=200) if f.date() == fecha.date()][:3]
        libres = mismos_dia or horarios_libres(maximo=3)
        ESTADO[chat_id] = {"paso": "elegir"}
        await update.message.reply_text(
            f"Ese horario ({etiqueta(fecha)}) ya está ocupado. Te puedo ofrecer:\n{ofrecer(libres)}\n\n¿Cuál prefieres?"
        )
        return
    ESTADO[chat_id] = {"paso": "confirmar", "fecha": fecha.isoformat()}
    await update.message.reply_text(f"Tengo libre {etiqueta(fecha)}. ¿Te la agendo? Responde sí o no.")


async def recibir(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    texto = update.message.text.strip()
    ahora = datetime.now()
    estado = ESTADO.get(chat_id, {})
    paso = estado.get("paso")
    intento = conv.intencion(texto)
    fecha = conv.fecha_y_hora(texto, ahora)

    try:
        if paso == "confirmar":
            if conv.es_si(texto):
                f = datetime.fromisoformat(estado["fecha"])
                if not esta_libre(f):
                    ESTADO[chat_id] = {"paso": "elegir"}
                    await update.message.reply_text("Ese horario se acaba de ocupar.")
                    await proponer_horarios(update)
                    return
                cita = agendar(chat_id, f)
                ESTADO.pop(chat_id, None)
                programar_recordatorios(context, chat_id, cita["codigo"], f)
                await update.message.reply_text(
                    f"¡Listo! Quedamos para {etiqueta(f)}.\n"
                    f"Enlace de la reunión (demo): {cita['enlace']}\n"
                    "Te escribiré un día antes y dos horas antes para recordártela."
                )
                return
            if conv.es_no(texto):
                ESTADO[chat_id] = {"paso": "elegir"}
                await proponer_horarios(update, "Sin problema. ")
                return
            if fecha is not None:
                await manejar_agenda(update, chat_id, fecha)
                return

        if paso == "cancelar_confirmar":
            ESTADO.pop(chat_id, None)
            if conv.es_si(texto):
                accion(estado["codigo"], {"accion": "cancelar"})
                await update.message.reply_text("Listo, cancelé tu asesoría. Si más adelante quieres otra, con gusto te ayudo.")
            else:
                await update.message.reply_text("De acuerdo, tu asesoría sigue vigente.")
            return

        if paso == "elegir":
            if estado.get("reprogramar"):
                if fecha is None or not conv.dentro_de_atencion(fecha) or not esta_libre(fecha):
                    if conv.es_no(texto):
                        ESTADO.pop(chat_id, None)
                        await update.message.reply_text("De acuerdo, tu asesoría sigue como estaba.")
                        return
                    await proponer_horarios(update, "Ese horario no está disponible. ")
                    return
                accion(estado["codigo"], {"accion": "aplazar", "fecha": fecha.strftime("%Y-%m-%dT%H:%M")})
                ESTADO.pop(chat_id, None)
                await update.message.reply_text(f"Perfecto, te cambié la asesoría para {etiqueta(fecha)}.")
                return
            if conv.es_no(texto):
                ESTADO.pop(chat_id, None)
                await update.message.reply_text("Está bien. Si cambias de idea, aquí estoy.")
                return
            if fecha is not None or intento == "agendar":
                await manejar_agenda(update, chat_id, fecha)
                return

        if intento == "cancelar":
            activa = asesoria_activa(chat_id)
            if not activa:
                await update.message.reply_text("No encuentro una asesoría vigente a tu nombre en este chat.")
                return
            ESTADO[chat_id] = {"paso": "cancelar_confirmar", "codigo": activa["codigo"]}
            await update.message.reply_text(
                f"Veo que tienes una asesoría para el {activa['fecha']} a las {activa['hora']}. ¿Confirmas que la cancelo?"
            )
            return

        if intento == "reprogramar":
            activa = asesoria_activa(chat_id)
            if not activa:
                await update.message.reply_text("No tienes una asesoría vigente para cambiar. ¿Quieres agendar una?")
                return
            ESTADO[chat_id] = {"paso": "elegir", "codigo": activa["codigo"], "reprogramar": True}
            await proponer_horarios(update, "Claro, cambiemos tu asesoría. ")
            return

        if intento == "agendar" or (fecha is not None and "?" not in texto):
            await manejar_agenda(update, chat_id, fecha)
            return
    except requests.RequestException as error:
        log.error("Error con el panel: %s", error)
        await update.message.reply_text("No pude completar eso en este momento. Intenta de nuevo en unos minutos.")
        return

    await responder_pregunta(update, texto)


async def inicio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hola, soy el asistente de INFORTECR (demo). Puedes preguntarme sobre documentos, pagos, programas o horarios, "
        "y también puedo agendarte una asesoría. Escríbeme con tus palabras."
    )


def main() -> None:
    cargar_env()
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token or "pega_aqui" in token:
        raise SystemExit("Falta TELEGRAM_TOKEN en demo/.env")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", inicio))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, recibir))
    log.info("Bot iniciado. Esperando mensajes…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
