# INFORTECR · Asistente de atención y seguimiento (demo del reto)

Prototipo para el reto de INFORTEC (sede Bucaramanga, infortecr.edu.co). Todos los datos de atención son ficticios; la información institucional viene de páginas públicas del sitio y está marcada como tal en cada respuesta.

## Qué resuelve
- **Canal único de consultas:** el aspirante escribe en Telegram con lenguaje natural y el asistente responde.
- **Asistente con fuentes (RAG):** responde con información del sitio y cita la fuente. Si el dato no está publicado, lo marca como respuesta inventada para la demo.
- **Agenda de asesorías:** agenda, propone horarios alternativos, cancela y reprograma en la conversación, con recordatorios.
- **Panel de seguimiento:** consultas por área con avance, alertas por plazo, calendario de asesorías y asistente.

## Estructura
| Archivo | Qué hace |
|---|---|
| `demo/app.py` | API y panel (FastAPI + SQLite) |
| `demo/static/` | Panel web: resumen, consultas, calendario, asesorías, asistente |
| `demo/bot.py` | Bot de Telegram en conversación natural |
| `demo/conversacion.py` | Interpreta intención y fecha en lenguaje natural |
| `demo/rag.py` | Búsqueda sobre el corpus y respuesta con Gemini |
| `demo/build_corpus.py` | Descarga las páginas públicas y arma el corpus |
| `demo/demo_datos.json` | Datos ficticios para la demo (marcados como demo) |
| `demo/pruebas_asistente.py` | Pruebas del asistente con preguntas probables |
| `evidencias/` | Evidencias del análisis del sitio |

## Cómo correrlo
```bash
cd demo
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn requests "python-telegram-bot[job-queue]==22.8"
cp .env.example .env        # y completa TELEGRAM_TOKEN y GEMINI_API_KEY
.venv/bin/python build_corpus.py
.venv/bin/uvicorn app:app --port 8765
.venv/bin/python bot.py     # en otra terminal
```
Panel: http://localhost:8765

## Seguridad
- Las claves viven en `demo/.env`, que está en `.gitignore`. No se suben al repositorio.
- El bot y el panel no envían mensajes a INFORTEC ni acceden a sus sistemas.
