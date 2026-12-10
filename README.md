# INFORTECR · Asistente de Atención, RAG y Panel de Seguimiento

Prototipo funcional para el reto de **INFORTECR** (sede Bucaramanga, [infortecr.edu.co](https://infortecr.edu.co)). Centraliza la atención al aspirante en un canal único, responde consultas sobre oferta académica y procesos con fuentes públicas verificadas, y permite gestionar el seguimiento interno y la agenda de asesorías desde un panel web.

> **Alcance y datos:** Los registros de consultas, aspirantes y asesorías de la demo son ficticios. La información institucional proviene exclusivamente de páginas públicas de `infortecr.edu.co` y se cita en cada respuesta. Este prototipo no envía mensajes a INFORTECR ni accede a sus sistemas internos.

---

## Qué resuelve

1. **Canal único de atención en lenguaje natural (`Telegram`)**  
   El aspirante escribe sin comandos rígidos. El bot interpreta la intención (consulta informativa, agendar, cancelar, reprogramar o confirmar) y extrae fechas y horas en español (`hoy`, `mañana`, `martes a las 3 pm`, etc.).
2. **Asistente RAG con citas y control de fuentes**  
   Recupera fragmentos del corpus público mediante **BM25** con normalización y expansión de sinónimos. Si hay `GEMINI_API_KEY` configurada, redacta la respuesta usando únicamente los fragmentos recuperados y cita la URL de origen; si el dato no está publicado o no hay cobertura suficiente, lo indica explícitamente o lo marca como respuesta simulada para la demo.
3. **Agenda de asesorías y recordatorios**  
   Consulta cupos disponibles (franjas de `9:00–11:00` y `14:00–16:00`), agenda asesorías, propone horarios alternativos cuando el espacio está ocupado, permite cancelar o reprogramar en la conversación y programa recordatorios automáticos.
4. **Panel web de seguimiento (`FastAPI` + `SQLite`)**  
   Consola operativa con cinco vistas: **Resumen** (KPIs, distribución por área y alertas), **Consultas** (enrutamiento automático por área, barra de avance y alertas por SLA de 24 horas), **Calendario**, **Asesorías** y **Asistente**.

---

## Estructura del proyecto

| Ruta | Descripción |
|---|---|
| `demo/app.py` | API REST y servidor del panel web (`FastAPI` + `SQLite`) con enrutamiento por área y control de SLA |
| `demo/static/` | Interfaz web del panel (`index.html`, `styles.css`, `app.js`) |
| `demo/bot.py` | Bot de Telegram con flujo conversacional natural, agenda y recordatorios (`python-telegram-bot`) |
| `demo/conversacion.py` | Detección de intenciones y extracción de fechas/horas en lenguaje natural |
| `demo/rag.py` | Buscador BM25 sobre el corpus público y generación de respuestas con Gemini |
| `demo/build_corpus.py` | Descarga páginas públicas del sitemap de `infortecr.edu.co` y construye `corpus.json` |
| `demo/demo_datos.json` | Datos ficticios de respaldo para escenarios de demostración |
| `demo/pruebas_asistente.py` | Batería de 34 casos de prueba del asistente RAG (`resultado_pruebas.txt`) |
| `evidencias/` | Análisis público del sitio web y capturas de referencia del recorrido del aspirante |

---

## Puesta en marcha

### 1. Preparar el entorno e instalar dependencias

```bash
cd demo
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn requests "python-telegram-bot[job-queue]==22.8"
```

### 2. Configurar variables de entorno

```bash
cp .env.example .env
```

Edita `demo/.env` con tus credenciales:
- `TELEGRAM_TOKEN`: token del bot obtenido con `@BotFather` (requerido para ejecutar `bot.py`).
- `GEMINI_API_KEY`: clave de Google Gemini para redactar respuestas en lenguaje natural (opcional; sin ella, el RAG devuelve el fragmento más relevante con su fuente).
- `GEMINI_MODEL`: modelo de Gemini a utilizar (por defecto `gemini-2.5-flash`).

### 3. Construir el corpus público (opcional, ya incluido)

```bash
.venv/bin/python build_corpus.py
```

### 4. Iniciar el panel web y el bot

En una terminal (API y panel):

```bash
cd demo
.venv/bin/uvicorn app:app --port 8765
```

En otra terminal (bot de Telegram):

```bash
cd demo
.venv/bin/python bot.py
```

Panel disponible en: `http://localhost:8765`

---

## Pruebas del asistente

Para ejecutar la batería de evaluación sobre el RAG (`34` preguntas frecuentes y casos fuera de dominio):

```bash
cd demo
.venv/bin/python pruebas_asistente.py
```

Los resultados se guardan en `demo/resultado_pruebas.txt` y `demo/resultados_pruebas.json`.

---

## Seguridad y privacidad

- Las credenciales se almacenan en `demo/.env`, excluido del control de versiones mediante `.gitignore`.
- `build_corpus.py` solo consulta páginas públicas del sitemap y omite rutas privadas, formularios o pasarelas de pago.
- Ni el panel ni el bot interactúan con sistemas productivos de INFORTECR.
