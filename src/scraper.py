"""Rastreo genérico: entra a las páginas semilla, sigue enlaces de convocatorias y extrae texto (HTML y PDF)."""
import io
import re
import time
from datetime import date
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SeguimientoVacantes/1.0; uso personal)"}
ENLACE_RE = re.compile(r"convocatoria|concurso|docente|profesor|vacante|planta|investigador|talento|"
                       r"trabaje|oferta|vinculacion|hoja de vida|perfil", re.I)
NOTICIA_RE = re.compile(r"/(noticias?|news|blog|eventos?|prensa|agenda|galeria)/", re.I)
ANIO_VIEJO_RE = re.compile(r"/(19\d\d|20[01]\d|202[0-4])/")  # URLs de años anteriores a 2025
MAX_PAGINAS = 30
PAUSA = 1.0  # segundos entre pedidos, para no cargar los sitios


def _get(url, sesion, timeout=25):
    r = sesion.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r


def texto_html(contenido):
    """Recibe bytes: BeautifulSoup detecta la codificación (meta charset / UTF-8) y evita acentos dañados."""
    soup = BeautifulSoup(contenido, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        t.decompose()
    return soup.get_text(" ", strip=True), soup


def texto_pdf(contenido: bytes, max_paginas=25):
    if PdfReader is None:
        return ""
    try:
        lector = PdfReader(io.BytesIO(contenido))
        return "\n".join((p.extract_text() or "") for p in lector.pages[:max_paginas])
    except Exception:
        return ""


WP_BUSQUEDAS = ["convocatoria docente", "convocatoria profesor", "convocatoria investigador", "concurso profesoral",
                "convocatoria planta", "vinculacion docente"]
WP_ENLACE_RE = re.compile(r"convocatoria|concurso|vacante|oferta|empleo|trabaj|vincul", re.I)


def fecha_publicacion(soup):
    """Fecha de publicación de una página HTML (meta o <time>), si existe."""
    m = soup.find("meta", property="article:published_time")
    v = (m.get("content") if m else None) or (soup.find("time", datetime=True) or {}).get("datetime")
    try:
        return date.fromisoformat(v[:10]) if v else None
    except Exception:
        return None


def rastrear_wordpress(base: str, sesion):
    """Muchos sitios universitarios son WordPress: su API pública lista cada convocatoria con enlace propio y fecha."""
    docs, vistos = [], set()
    for q in WP_BUSQUEDAS:
        try:
            r = sesion.get(base.rstrip("/") + "/wp-json/wp/v2/posts", headers=HEADERS, timeout=25,
                           params={"search": q, "per_page": 30, "_fields": "date,link,title,content"})
            r.raise_for_status()
            posts = r.json()
        except Exception:
            continue
        time.sleep(PAUSA)
        for p in posts:
            link = p.get("link", "")
            titulo = BeautifulSoup(p.get("title", {}).get("rendered", ""), "html.parser").get_text(" ", strip=True)
            if link in vistos or NOTICIA_RE.search(link) or not WP_ENLACE_RE.search(link + " " + titulo):
                continue
            vistos.add(link)
            texto = BeautifulSoup(p.get("content", {}).get("rendered", ""), "html.parser").get_text(" ", strip=True)
            try:
                fecha = date.fromisoformat(p["date"][:10])
            except Exception:
                fecha = None
            docs.append({"url": link, "titulo": titulo, "texto": texto or titulo, "fecha": fecha})
    return docs


def rastrear_universidad(uni: dict, log=print):
    """Devuelve (documentos, salud). documentos = [{url,titulo,texto}]"""
    s = requests.Session()
    docs, vistos, errores = [], set(), []
    cola = [(u, 0) for u in uni["urls"]]
    paginas = 0
    for base in uni.get("wp_api", []):
        wp = rastrear_wordpress(base, s)
        docs.extend(wp)
        paginas += 1 if wp else 0
        vistos.update(d["url"] for d in wp)
    while cola and paginas < MAX_PAGINAS:
        url, prof = cola.pop(0)
        if url in vistos:
            continue
        vistos.add(url)
        try:
            r = _get(url, s)
        except Exception as e:
            errores.append(f"{url}: {type(e).__name__}")
            continue
        paginas += 1
        time.sleep(PAUSA)
        es_pdf = url.lower().split("?")[0].endswith(".pdf") or "pdf" in r.headers.get("content-type", "").lower()
        if es_pdf:
            docs.append({"url": url, "titulo": url.rsplit("/", 1)[-1], "texto": texto_pdf(r.content)})
            continue
        texto, soup = texto_html(r.content)
        titulo = (soup.title.string.strip() if soup.title and soup.title.string else url)
        docs.append({"url": url, "titulo": titulo, "texto": texto, "fecha": fecha_publicacion(soup)})
        if prof >= 2:
            continue
        host = urlparse(url).netloc
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"]).split("#")[0]
            if (not href.startswith("http") or href in vistos or ANIO_VIEJO_RE.search(href)
                    or NOTICIA_RE.search(href)):
                continue
            misma = urlparse(href).netloc.split(".", 1)[-1] == host.split(".", 1)[-1]  # mismo dominio base
            if misma and ENLACE_RE.search(a.get_text(" ") + " " + href):
                cola.append((href, prof + 1))
    salud = {"paginas_leidas": paginas, "documentos": len(docs), "errores": errores[:5],
             "estado": "ok" if paginas else "sin_acceso"}
    log(f"  {uni['nombre']}: {paginas} páginas, {len(errores)} errores")
    return docs, salud


def partir_perfiles(texto: str):
    """Si un PDF trae muchos perfiles/plazas, los separa para evaluar cada uno por separado."""
    partes = re.split(r"(?im)^\s*(?=perfil\s+(?:docente\s+)?[A-Za-z0-9_-]*\d)", texto)
    partes = [p for p in partes if len(p.strip()) > 200]
    return partes if len(partes) > 1 else [texto]
