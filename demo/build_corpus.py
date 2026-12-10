"""Descarga las páginas públicas de infortecr.edu.co y guarda fragmentos con su fuente.

Solo lee páginas públicas (sitemap). No envía formularios ni datos personales.
Uso: .venv/bin/python build_corpus.py
"""

import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

BASE = Path(__file__).parent
SITE = "https://infortecr.edu.co"
SITEMAP = f"{SITE}/page-sitemap1.xml"
SALIDA = BASE / "corpus.json"
EXCLUIR = (
    "/editar-", "/panel-", "/iniciar-sesion", "/cuenta", "/carrito", "/finalizar-compra",
    "/checkout", "/verificacion-de-datos", "/actualizacion-de-datos", "/transacciones",
    "/pagina-privada", "/perfil-egresado", "/portal-de-egresados", "/gracias", "/gracias-2",
    "/pagina-de-gracias", "/elementor", "/formulario-de-registro", "/registro-en", "/landing",
    "/landlng", "/homepage", "/about", "/testimonials", "/benefits", "/inscripcion-masterclass",
    "/congreso", "/marcha-", "/movimiento-de-oracion", "/checkout-", "/adjunto-documentos", "/tienda", "/finalizar", "/producto",
)
TAMANO, SOLAPE = 700, 120
# Datos publicados en la página de contacto y en el pie del sitio (solo los que se probaron)
DATOS_INSTITUCIONALES = [
    {
        "url": f"{SITE}/contacto/",
        "titulo": "Contacto INFORTECR",
        "texto": (
            "Sede Colombia: Calle 10 No 26-37, Bucaramanga, Colombia. Dirección de la sede en Bucaramanga. "
            "Teléfono general: +57 315 904 3112. Correo de información: info@infortecr.edu.co. "
            "Dependencia de Admisiones: admisiones@infortecr.edu.co, WhatsApp +57 316 389 56 62. "
            "Chat de WhatsApp de la institución: +57 315 904 3112."
        ),
    },
    {
        "url": f"{SITE}/politica-de-privacidad/",
        "titulo": "Horario de atención INFORTECR",
        "texto": "Horario de atención: lunes a viernes de 8:00 a 6:00 p.m. El horario de atención de la institución es de lunes a viernes.",
    },
]


def descargar(url: str) -> str:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (demo INFORTECR)"})
    with urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", errors="ignore")


def texto_de(html_doc: str) -> tuple[str, str]:
    titulo = re.search(r"<title>(.*?)</title>", html_doc, re.S)
    titulo = html.unescape(titulo.group(1)).split("|")[0].strip() if titulo else ""
    quitar = re.sub(r"<(script|style|noscript)[\s\S]*?</\1>", " ", html_doc, flags=re.I)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", quitar))
    return titulo, re.sub(r"\s+", " ", texto).strip()


def fragmentar(texto: str) -> list[str]:
    partes, inicio = [], 0
    while inicio < len(texto):
        partes.append(texto[inicio:inicio + TAMANO])
        inicio += TAMANO - SOLAPE
    return [p for p in partes if len(p) > 80]


def quitar_repetidos(paginas: dict[str, tuple[str, list[str]]]) -> None:
    """Quita el menú y el pie: secuencias de 8 palabras que aparecen en más del 30 % de las páginas."""
    from collections import Counter

    conteo = Counter()
    for _, palabras in paginas.values():
        conteo.update({tuple(palabras[i:i + 8]) for i in range(len(palabras) - 7)})
    umbral = 0.3 * len(paginas)
    repetidas = {g for g, c in conteo.items() if c > umbral}
    for url, (titulo, palabras) in list(paginas.items()):
        marcadas = [False] * len(palabras)
        for i in range(len(palabras) - 7):
            if tuple(palabras[i:i + 8]) in repetidas:
                for j in range(i, i + 8):
                    marcadas[j] = True
        paginas[url] = (titulo, [w for w, m in zip(palabras, marcadas) if not m])


def main() -> None:
    urls = re.findall(r"<loc>([^<]+)</loc>", descargar(SITEMAP))
    urls = [u for u in urls if not any(x in u for x in EXCLUIR)]
    paginas: dict[str, tuple[str, list[str]]] = {}
    for url in urls:
        try:
            titulo, texto = texto_de(descargar(url))
        except Exception as error:  # una página caída no detiene la descarga
            print(f"omitida {url}: {error}")
            continue
        paginas[url] = (titulo, texto.split())
    quitar_repetidos(paginas)
    fragmentos = []
    for url, (titulo, palabras) in paginas.items():
        texto = " ".join(palabras)
        for n, parte in enumerate(fragmentar(texto)):
            fragmentos.append({"url": url, "titulo": titulo, "n": n, "texto": parte, "tipo": "real"})
    # Datos que el limpiador quita por repetirse en el encabezado y pie de todas las páginas
    for dato in DATOS_INSTITUCIONALES:
        fragmentos.append({"url": dato["url"], "titulo": dato["titulo"], "n": 0, "texto": dato["texto"], "tipo": "real"})
    # Datos ficticios para la demo: se marcan para que la respuesta lo diga
    for n, dato in enumerate(json.loads((BASE / "demo_datos.json").read_text(encoding="utf-8"))):
        fragmentos.append({"url": f"{SITE}/", "titulo": dato["titulo"], "n": n, "texto": dato["texto"], "tipo": "demo"})
    paginas_n = len(paginas)
    SALIDA.write_text(
        json.dumps({"fecha": date.today().isoformat(), "fragmentos": fragmentos}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"Listo: {paginas_n} páginas, {len(fragmentos)} fragmentos en {SALIDA.name}")


if __name__ == "__main__":
    main()
