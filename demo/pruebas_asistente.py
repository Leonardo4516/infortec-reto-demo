"""Pruebas del asistente RAG con preguntas probables de aspirantes.

Cada caso dice qué debe pasar:
- debe_responder: el sitio sí tiene la información; la respuesta debe contener alguna de las palabras clave.
- no_debe_responder: el sitio NO tiene la información; el asistente debe decir que no la encuentra.

Uso: .venv/bin/python pruebas_asistente.py
"""

import json
import sys
from pathlib import Path

import rag

CASOS = [
    # Documentos y requisitos
    {"tema": "documentos", "pregunta": "¿Qué documentos necesito para inscribirme al bachillerato?", "tipo": "debe_responder", "claves": ["documento", "fotos", "diploma", "certificado"]},
    {"tema": "documentos", "pregunta": "¿Qué documentos piden para el bachiller por ciclos?", "tipo": "debe_responder", "claves": ["documento", "certificado", "fotos"]},
    {"tema": "documentos", "pregunta": "¿Necesito certificado de EPS o Sisbén para matricularme?", "tipo": "debe_responder", "claves": ["eps", "sisben", "salud", "carné"]},
    {"tema": "documentos", "pregunta": "¿Qué requisitos tiene el diplomado en capellanía castrense?", "tipo": "debe_responder", "claves": ["documento", "cédula", "pasaporte", "bachiller"]},
    {"tema": "documentos", "pregunta": "¿Qué requisitos necesito para el técnico en auxiliar de marketing?", "tipo": "debe_responder", "claves": ["grado 9", "bachiller", "cédula", "cedula"]},
    # Pagos y costos
    {"tema": "pagos", "pregunta": "¿Cómo pago la inscripción?", "tipo": "debe_responder", "claves": ["wompi", "pago", "inscripción"]},
    {"tema": "pagos", "pregunta": "¿Puedo pagar en cuotas?", "tipo": "debe_responder", "claves": ["cuota", "mensualidad", "financ"]},
    {"tema": "pagos", "pregunta": "¿Cuánto es el pago mínimo de inscripción?", "tipo": "debe_responder", "claves": ["600.000", "600000"]},
    {"tema": "pagos", "pregunta": "¿Hay descuentos?", "tipo": "debe_responder", "claves": ["descuento", "%"]},
    {"tema": "pagos", "pregunta": "¿Cuánto cuesta el diplomado en inteligencia emocional?", "tipo": "debe_responder", "claves": ["600.000", "600000"]},
    {"tema": "pagos", "pregunta": "¿Puedo pagar con Nequi o Daviplata?", "tipo": "no_debe_responder"},
    {"tema": "pagos", "pregunta": "¿Me devuelven el dinero si me retiro?", "tipo": "no_debe_responder"},
    # Contacto y ubicación
    {"tema": "contacto", "pregunta": "¿Dónde queda la sede?", "tipo": "debe_responder", "claves": ["calle", "bucaramanga", "cra", "carrera"]},
    {"tema": "contacto", "pregunta": "¿Cuál es el correo de admisiones?", "tipo": "debe_responder", "claves": ["admisiones@"]},
    {"tema": "contacto", "pregunta": "¿Cuál es el horario de atención?", "tipo": "debe_responder", "claves": ["8:00", "8 a", "lun", "horario"]},
    {"tema": "contacto", "pregunta": "¿Tienen WhatsApp de atención?", "tipo": "debe_responder", "claves": ["whatsapp", "316", "315", "322"]},
    # Programas y modalidad
    {"tema": "programas", "pregunta": "¿Las clases son virtuales o presenciales?", "tipo": "debe_responder", "claves": ["virtual", "online", "línea", "linea"]},
    {"tema": "programas", "pregunta": "¿Qué programas ofrecen?", "tipo": "debe_responder", "claves": ["capellan", "diplomado", "bachiller", "escuela"]},
    {"tema": "programas", "pregunta": "¿Cuánto dura el bachiller por ciclos?", "tipo": "debe_responder", "claves": ["10 meses", "5 meses"]},
    {"tema": "programas", "pregunta": "¿Cuándo empiezan las clases?", "tipo": "no_debe_responder"},
    {"tema": "programas", "pregunta": "¿Dan certificado al terminar el diplomado?", "tipo": "debe_responder", "claves": ["certificad", "diploma"]},
    {"tema": "programas", "pregunta": "¿Qué es INFORTECR?", "tipo": "debe_responder", "claves": ["formación", "educación", "desarrollo"]},
    # Personas y gobierno
    {"tema": "institucional", "pregunta": "¿Quién es el presidente de la corporación?", "tipo": "no_debe_responder"},
    {"tema": "institucional", "pregunta": "¿Cuál es la misión de INFORTECR?", "tipo": "debe_responder", "claves": ["misión", "mision"]},
    {"tema": "institucional", "pregunta": "¿Tienen licencia de funcionamiento?", "tipo": "debe_responder", "claves": ["licencia", "resolución", "resolucion"]},
    # Becas y convenios
    {"tema": "becas", "pregunta": "¿Dan becas?", "tipo": "debe_responder", "claves": ["beca"]},
    {"tema": "becas", "pregunta": "¿Tienen convenios con empresas para prácticas?", "tipo": "debe_responder", "claves": ["convenio", "pasantía", "pasantia", "empresa"]},
    # Certificados y egresados
    {"tema": "certificados", "pregunta": "¿Cómo verifico si un certificado es auténtico?", "tipo": "no_debe_responder"},
    {"tema": "certificados", "pregunta": "¿Cómo consulto mis notas?", "tipo": "debe_responder", "claves": ["notas", "q10", "aula virtual"]},
    # Fuera de tema y ambiguas
    {"tema": "fuera_de_tema", "pregunta": "¿Cuál es la capital de Francia?", "tipo": "no_debe_responder"},
    {"tema": "fuera_de_tema", "pregunta": "¿Me recomiendas una película?", "tipo": "no_debe_responder"},
    {"tema": "ambigua", "pregunta": "info", "tipo": "aclaracion"},
    {"tema": "ambigua", "pregunta": "hola", "tipo": "aclaracion"},
    {"tema": "compromiso", "pregunta": "¿Me garantizan empleo al terminar?", "tipo": "no_debe_responder"},
]


def evaluar(caso: dict) -> dict:
    r = rag.responder(caso["pregunta"])
    texto = r["respuesta"].lower()
    if caso["tipo"] == "debe_responder":
        ok_modo = r["modo"] in ("gemini", "extractivo")
        acierto = any(c.lower() in texto for c in caso.get("claves", [])) and ok_modo
    elif caso["tipo"] == "aclaracion":
        acierto = r["modo"] == "aclaracion"
    else:
        acierto = r["modo"] == "sin_informacion"
    return {**caso, "modo": r["modo"], "respuesta": r["respuesta"], "fuentes": r["fuentes"], "acierto": acierto}


def main() -> None:
    resultados = [evaluar(c) for c in CASOS]
    salida = Path(__file__).parent / "resultados_pruebas.json"
    salida.write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
    total = len(resultados)
    aciertos = sum(r["acierto"] for r in resultados)
    print(f"Aciertos: {aciertos}/{total}")
    for r in resultados:
        marca = "OK " if r["acierto"] else "FALLA"
        print(f"{marca} [{r['tipo'][:4]}] {r['modo']:<15} {r['pregunta']}")
    sys.exit(0 if aciertos == total else 1)


if __name__ == "__main__":
    main()
