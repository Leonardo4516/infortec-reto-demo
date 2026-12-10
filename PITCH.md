# Pitch · 5 a 7 minutos

## 1. Problema (1 min)
- Un aspirante de INFORTECR tiene que escribir a varios números según el área, sin un punto único ni respuesta inmediata.
- El formulario "Contáctanos" promete "respuesta inmediata vía WhatsApp", pero sus áreas no coinciden con las de la página y no permite elegir el programa.
- En la inscripción en línea, el primer paso es pagar y los documentos vienen después; la lista de documentos no aparece en esa ruta.
- Evidencia: páginas públicas de infortecr.edu.co, capturadas y registradas en `evidencias/`.

## 2. Solución (1 min)
- Un solo canal de consultas en Telegram, con conversación natural (sin comandos).
- Respuestas con fuente: lo publicado en el sitio se marca como tal; lo que no está publicado se marca como demo.
- Agenda de asesorías dentro de la conversación: horarios libres, alternativas, cancelación y reprogramación, con recordatorios.
- Panel para el equipo: consultas por área, alertas por plazo, calendario y asistente.

## 3. Demo en vivo (2 min)
1. Pregunta con respuesta publicada: documentos del bachillerato. Se ve la fuente.
2. Pregunta sin dato publicado: parqueadero. Se ve la etiqueta de demo.
3. Agendar: "quiero una asesoría", luego "el viernes a las 3". Confirmar.
4. Horario ocupado: "mañana a las 10" → alternativas.
5. Cancelar en conversación. Verificar en el panel.
6. Panel: consultas por área, calendario y asistente.

## 4. Sustentación técnica (1 min)
- Bot de Telegram (python-telegram-bot) → API FastAPI → SQLite. Panel en HTML, CSS y JavaScript sin frameworks.
- RAG: corpus de páginas públicas, búsqueda BM25 con sinónimos, y Gemini redacta la respuesta solo con esos fragmentos.
- Interpretación de intención y fecha en lenguaje natural (`conversacion.py`).
- Recordatorios con JobQueue: un día antes y dos horas antes.

## 5. Impacto e indicadores (1 min)
Metas, no datos observados:
- Consultas con área asignada: 100 % (hoy el panel asigna área a toda consulta concreta).
- Tiempo hasta la primera respuesta: menos de 2 horas en horario de atención.
- Asesorías con recordatorio enviado: 100 %.
- Reducción de canales: de 8 números a 1 punto de entrada.

Requisitos de implementación: conectar el panel a la base de datos real, validar la lista de documentos con admisiones, y confirmar precios y fechas antes de publicarlos.

## 6. Honestidad y siguientes pasos (30 s)
- Lo que es demo: datos de atención ficticios, canal simulado y respuestas marcadas.
- Lo que sigue: publicar fechas, precios y documentos verificados; pasar a WhatsApp Business con aprobación; medir tiempos reales.
