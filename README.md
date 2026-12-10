<div align="center">

# INFORTECR · Asistente Inteligente y Panel de Seguimiento

**Atención automatizada con IA + fuentes verificadas, agenda conversacional en Telegram y consola operativa para el equipo de admisiones.**

Prototipo funcional desarrollado para el reto de **INFORTECR** (sede Bucaramanga · [infortecr.edu.co](https://infortecr.edu.co))

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram_Bot-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini_RAG-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white)

<br>

<img src="docs/capturas/01-resumen.png" alt="Vista general del Panel INFORTECR" width="90%">

</div>

---

## El problema y la solución

Al analizar el recorrido público de un aspirante en `infortecr.edu.co` (documentado en [`evidencias/`](evidencias/analisis_infortecr_bucaramanga.md)), se detectaron fricciones clave: varios números de WhatsApp sin un canal único, pago de inscripción antes de conocer los documentos exigidos y falta de seguimiento visible sobre el estado de cada solicitud.

Este prototipo resuelve ese flujo en **una sola experiencia integrada**:

- **Para el aspirante:** escribe en **Telegram** de forma natural (sin comandos rígidos) para resolver dudas con información real del sitio web o agendar, reprogramar y cancelar una asesoría con recordatorios automáticos.
- **Para el equipo administrativo:** centraliza todas las consultas en un **panel web** con clasificación automática por área, alertas cuando un caso supera las 24 horas sin respuesta, calendario de cupos y un probador del asistente.

---

## Recorrido visual por el sistema

### 1. Resumen operativo (`Vista principal`)
Muestra de un vistazo el pulso del día: **consultas activas**, **avance promedio**, **alertas por plazo vencido (SLA de 24 h)**, tiempo promedio de primera respuesta y asesorías vigentes, junto con la distribución de carga por área y acceso directo a los casos urgentes.

<img src="docs/capturas/01-resumen.png" alt="Panel de Resumen" width="100%">

---

### 2. Gestión de Consultas y Enrutamiento (`demo/app.py`)
Cada mensaje recibido se clasifica automáticamente en su área correspondiente (**Admisiones**, **Escuelas de formación**, **Asesoría jurídica** o **Presidencia**) según palabras clave. Permite filtrar por área, visualizar la barra de progreso (`20%` a `100%`), detectar retrasos en rojo (`> 24 h`) y avanzar el estado del caso con un clic.

<img src="docs/capturas/02-consultas.png" alt="Tabla de Consultas" width="100%">

---

### 3. Calendario Interactivo de Asesorías (`demo/static/`)
Gestiona la disponibilidad en franjas hábiles de lunes a viernes (`09:00–11:00` y `14:00–16:00`). Al seleccionar cualquier día, el panel lateral muestra qué horarios están libres para agendar directamente y cuáles ya tienen cita asignada, permitiendo **confirmar**, **aplazar** o **cancelar** al instante.

<img src="docs/capturas/03-calendario.png" alt="Calendario de Asesorías" width="100%">

---

### 4. Control de Asesorías Agendadas
Consolida todas las citas reservadas tanto desde el bot de Telegram como desde el calendario web, mostrando código de seguimiento (`ASE-001`), aspirante, canal de origen, fecha, hora, estado y enlace de reunión.

<img src="docs/capturas/04-asesorias.png" alt="Lista de Asesorías" width="100%">

---

### 5. Asistente RAG con Fuentes Verificadas (`demo/rag.py`)
Responde preguntas frecuentes usando **BM25** (sin dependencias pesadas de embeddings) sobre el corpus extraído de `infortecr.edu.co` y redacta la respuesta con **Gemini** citando exactamente las URLs consultadas.  
Si un dato no está publicado en el sitio web, el sistema lo indica explícitamente o lo marca como respuesta simulada para la demo, evitando alucinaciones.

<img src="docs/capturas/05-asistente.png" alt="Asistente RAG en acción" width="100%">

---

### 6. El Bot de Telegram en acción (`demo/bot.py`)
El bot atiende en lenguaje natural sin comandos obligatorios, conectándose en tiempo real con el motor RAG (`demo/rag.py`) y la API del panel (`demo/app.py`):

> **Aspirante:** *"¿Qué documentos piden para el bachiller por ciclos?"*  
> **Bot (`intención: pregunta` · `modo: gemini`):**  
> ¡Hola! Con gusto te comparto los documentos necesarios para legalizar la matrícula del bachillerato por ciclos:
> 1. 2 fotos de 3x4.
> 2. Copia del documento de identidad ampliado al 150%.
> 3. Copia del documento de identidad de los padres ampliado al 150%.
> 4. Copia del carné de salud (EPS, Sisbén o el documento que manejen).
> 5. Certificados originales con notas desde 5° hasta el último grado aprobado (no se aceptan boletines).
>
> *Fuentes: `infortecr.edu.co/bachiller-academico-por-ciclos/`, `infortecr.edu.co/ecuelas-de-formacion-laboral/`*

> **Aspirante:** *"Quiero agendar una asesoría mañana a las 3 pm"*  
> **Bot (`intención: agendar` · `2026-12-11 15:00`):**  
> Verifica disponibilidad en `/api/asesorias/libres`, registra la cita (`ASE-XXX`), la refleja de inmediato en el **Calendario** y **Asesorías** del panel, y programa recordatorios automáticos con `JobQueue`.

---

## Cómo se conecta todo

```mermaid
flowchart LR
    U["Aspirante (Telegram)"] -->|Lenguaje natural| BOT["demo/bot.py + conversacion.py"]
    BOT -->|Detecta pregunta| RAG["demo/rag.py (BM25 + Gemini)"]
    RAG -->|Consulta fragmentos| CORPUS["demo/corpus.json"]
    BOT -->|Agenda / Reprograma / Registra| API["demo/app.py (FastAPI)"]
    API <--> DB[("SQLite · data.db")]
    PANEL["Panel Web (demo/static/)"] <-->|REST API| API
```

---

## Bot de Telegram en lenguaje natural

El módulo [`demo/conversacion.py`](demo/conversacion.py) interpreta la intención del aspirante sin obligarlo a usar comandos tipo `/start` o `/agendar`:

| Intención | Ejemplos que entiende | Qué hace el bot |
|---|---|---|
| **Consulta** | *"¿Qué documentos piden para bachiller?"* | Busca en el corpus con BM25 + Gemini y responde citando la fuente. |
| **Agendar** | *"Quiero una asesoría mañana a las 3 pm"* | Verifica cupos en la API; si está ocupado, sugiere horarios libres cercanos. |
| **Reprogramar** | *"Necesito cambiar mi cita al viernes a las 10"* | Libera el horario anterior, reserva el nuevo y actualiza el panel. |
| **Cancelar** | *"Ya no puedo asistir, cancela por favor"* | Cancela la cita activa y deja el espacio libre en el calendario. |

Además, programa **recordatorios automáticos** mediante `JobQueue` antes de cada asesoría.

---

## Estructura del proyecto

| Ruta | Qué hace |
|---|---|
| [`demo/app.py`](demo/app.py) | Servidor FastAPI, API REST, enrutamiento por área, cálculo de SLA y base de datos SQLite |
| [`demo/static/`](demo/static/) | Interfaz web del panel (`index.html`, `styles.css`, `app.js`) |
| [`demo/bot.py`](demo/bot.py) | Bot de Telegram con flujo conversacional natural y recordatorios |
| [`demo/conversacion.py`](demo/conversacion.py) | Detector de intenciones y parser de fechas/horas en español |
| [`demo/rag.py`](demo/rag.py) | Motor de búsqueda BM25 con sinónimos y generación controlada con Gemini |
| [`demo/build_corpus.py`](demo/build_corpus.py) | Scraper de páginas públicas del sitemap de `infortecr.edu.co` |
| [`demo/pruebas_asistente.py`](demo/pruebas_asistente.py) | Batería de 34 pruebas de precisión y control de alucinaciones del RAG |
| [`evidencias/`](evidencias/) | Análisis del sitio web público y capturas de referencia del reto |

---

## Puesta en marcha

### 1. Instalar dependencias

```bash
cd demo
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn requests "python-telegram-bot[job-queue]==22.8"
```

### 2. Configurar variables de entorno

```bash
cp .env.example .env
```

Completa `demo/.env` con tus claves:
- `TELEGRAM_TOKEN`: token de `@BotFather` para ejecutar el bot.
- `GEMINI_API_KEY`: clave de Google Gemini (opcional; sin ella, el RAG devuelve el fragmento más relevante tal cual con su URL).
- `GEMINI_MODEL`: modelo a usar (por defecto `gemini-2.5-flash`).

### 3. Iniciar el panel y el bot

En una terminal (API y panel web):
```bash
cd demo
.venv/bin/uvicorn app:app --port 8765
```

En otra terminal (bot de Telegram):
```bash
cd demo
.venv/bin/python bot.py
```

Abre el panel en: **http://localhost:8765**

### 4. Ejecutar pruebas del asistente (opcional)

```bash
cd demo
.venv/bin/python pruebas_asistente.py
```

Los resultados detallados se guardan en [`demo/resultado_pruebas.txt`](demo/resultado_pruebas.txt) y [`demo/resultados_pruebas.json`](demo/resultados_pruebas.json).

---

## Alcance, datos y privacidad

- **Datos de demostración:** Los aspirantes, consultas y enlaces de reunión mostrados en el panel son **ficticios** para ilustrar el flujo operativo.
- **Fuentes públicas:** `build_corpus.py` solo indexa páginas públicas del sitemap oficial, excluyendo portales privados, formularios o pasarelas de pago.
- **Cero impacto productivo:** Este prototipo no envía mensajes a INFORTEC ni se conecta a sus sistemas internos.
- **Credenciales seguras:** El archivo `demo/.env` está ignorado en `.gitignore` y nunca se sube al repositorio.
