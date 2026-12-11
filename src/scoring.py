"""Clasifica una vacante según el perfil: tipo, modalidad, ciudad, vigencia y compatibilidad."""
import re
import unicodedata
from datetime import date

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}

CIUDADES = ["bogota", "cali", "medellin", "barranquilla", "cartagena", "bucaramanga", "manizales", "pereira",
            "armenia", "ibague", "popayan", "pasto", "monteria", "tunja", "villavicencio", "neiva", "cucuta",
            "santa marta", "valledupar", "sincelejo", "florencia", "quibdo", "palmira", "tumaco", "leticia",
            "buenaventura", "riohacha", "yopal", "arauca", "san andres", "mocoa", "tulua", "sogamoso"]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s.lower()).strip()


def detectar_tipo(t: str) -> str:
    """planta | ocasional | catedra | investigacion | banco | desconocido"""
    if re.search(r"banco de hojas de vida|convocatoria (nacional )?permanente", t):
        return "banco"
    if re.search(r"investigador|posdoctoral|postdoctoral|proyecto de investigacion|asistente de investigacion|"
                 r"joven investigador|cientifico", t) and not re.search(r"concurso profesoral|profesor de planta", t):
        return "investigacion"
    if re.search(r"hora catedra|catedratic|\bcatedra\b", t) and not re.search(r"tiempo completo|medio tiempo", t):
        return "catedra"
    if re.search(r"ocasional|temporal|reemplazo", t) and not re.search(r"planta de carrera|de carrera", t):
        return "ocasional"
    if re.search(r"planta|tiempo completo|medio tiempo|concurso profesoral|carrera docente|"
                 r"concurso (publico )?de meritos|docente de carrera", t):
        return "planta"
    if re.search(r"investigac", t):
        return "investigacion"
    return "desconocido"


def detectar_modalidad(t: str, defecto: str = "presencial") -> str:
    if re.search(r"100 ?% ?(virtual|remot)|modalidad (virtual|remota|a distancia)|trabajo remoto|teletrabajo|"
                 r"a distancia|\bvirtual\b|remot[oa]\b", t):
        return "remoto"
    return defecto


def detectar_ciudad(t: str, defecto: str) -> str:
    cuenta = {c: t.count(c) for c in CIUDADES if c in t}
    if cuenta:
        return max(cuenta, key=cuenta.get).title()
    return defecto


def _fechas(t: str):
    out = []
    for m_ in re.finditer(r"(\d{1,2}) de (" + "|".join(MESES) + r")(?:,? (?:de|del) (\d{4}))?", t):
        dia, mes, anio = int(m_.group(1)), MESES[m_.group(2)], m_.group(3)
        out.append((m_.start(), dia, mes, int(anio) if anio else None))
    return out


def detectar_cierre(t: str, hoy: date):
    """Devuelve (fecha_cierre|None, estado) con estado: abierta | cerrada | sin_fecha"""
    candidatas = []
    for k in re.finditer(r"cierre|hasta el|fecha limite|plazo|recepcion de (?:hojas de vida|documentos)|inscripciones?", t):
        ventana = t[k.start():k.start() + 120]
        for _, dia, mes, anio in _fechas(ventana):
            anio = anio or hoy.year
            try:
                candidatas.append(date(anio, mes, dia))
            except ValueError:
                pass
    if not candidatas:
        return None, "sin_fecha"
    cierre = max(candidatas)
    return cierre, ("abierta" if cierre >= hoy else "cerrada")


def requiere_doctorado(t: str) -> bool:
    doc = re.search(r"titulo de doctor|doctorado en|doctor en|phd", t)
    mae = re.search(r"maestria|magister|master", t)
    return bool(doc and not mae)


def pide_productividad(t: str) -> bool:
    return bool(re.search(r"(minim\w+|acreditar|requiere|exig\w+)[^.]{0,60}(produccion|productividad) (academica|intelectual)|"
                          r"produccion intelectual|articulos? (en )?revista|revista indexada", t))


def es_excluido(t: str, excluir) -> bool:
    duros = {"monitoria", "monitor", "auxiliar academico", "estudiante auxiliar", "practicante", "pasante",
             "tutor par", "beca trabajo", "conductor", "servicios generales", "elecciones", "rector"}
    docente = re.search(r"docente|profesor|investigador|catedra|concurso profesoral", t)
    for x in (norm(e) for e in excluir):
        if x in t and (x in duros or not docente):
            return True  # los "duros" descartan siempre; los demás solo si no hay señal docente
    return False


def puntuar_tema(t: str, palabras: dict):
    puntos, hallados, nucleo = 0, [], False
    for peso, lista in palabras.items():
        for w in lista:
            w = norm(w)
            if w in t:
                puntos += int(peso)
                hallados.append(w)
                if int(peso) == 3:
                    nucleo = True
    return puntos, hallados, nucleo


DIAS_MAX_SIN_FECHA = 120  # una convocatoria sin fecha de cierre publicada hace más de esto se da por cerrada
RUTA_NOTICIA_RE = re.compile(r"/(noticias?|news|blog|eventos?|prensa|agenda|galeria)/")
SENAL_VACANTE_RE = re.compile(r"convocatoria|concurso|vacante|postul|cierre|vinculacion|banco de hojas")
SENAL_CARGO_RE = re.compile(r"docente|profesor|investigador|catedra|planta|posdoctoral|concurso profesoral")


def evaluar(texto: str, perfil: dict, ciudad_defecto: str, modalidad_defecto: str = "presencial", hoy: date = None,
            titulo: str = "", url: str = "", publicada: date = None):
    """Devuelve dict con la evaluación o None si no aplica (excluida/cerrada/sin relación)."""
    hoy = hoy or date.today()
    t = norm(texto)
    if len(t) < 80:
        return None
    if RUTA_NOTICIA_RE.search((url or "").lower()):
        return None
    if es_excluido(t, perfil.get("excluir", [])):
        return None
    # Debe parecer una oferta de cargo: señal de convocatoria Y de cargo docente/investigador al inicio del texto
    cabecera = norm(titulo) + " " + t[:600]
    if not (SENAL_VACANTE_RE.search(cabecera) and SENAL_CARGO_RE.search(cabecera)):
        return None

    cierre, estado = detectar_cierre(t, hoy)
    if estado == "cerrada":
        return None
    if estado == "sin_fecha" and publicada and (hoy - publicada).days > DIAS_MAX_SIN_FECHA:
        return None  # vieja y sin fecha de cierre: casi seguro cerrada

    tipo = detectar_tipo(t)
    modalidad = detectar_modalidad(t, modalidad_defecto)
    ciudad = detectar_ciudad(t[:500], ciudad_defecto)

    # Regla de la persona: remoto sirve en cualquier ciudad; presencial solo planta,
    # salvo Bogotá y Cali donde sirve toda modalidad.
    todas = [norm(c) for c in perfil.get("ciudades_todas_modalidades", ["bogota", "cali"])]
    if modalidad == "remoto":
        elegible, motivo_geo = True, "Remota: sirve desde cualquier ciudad"
    elif norm(ciudad) in todas:
        elegible, motivo_geo = True, f"Presencial en {ciudad}: toda modalidad sirve"
    elif tipo == "planta":
        elegible, motivo_geo = True, f"Planta en {ciudad}: sirve"
    elif tipo in ("banco", "desconocido"):
        elegible, motivo_geo = True, f"Revisar modalidad/ciudad ({ciudad})"
    else:
        elegible, motivo_geo = False, f"{tipo.capitalize()} presencial en {ciudad}: no sirve"
    if not elegible:
        return None

    puntos, hallados, nucleo = puntuar_tema(t, perfil["palabras"])
    if puntos < 2 and tipo != "banco":
        return None

    alertas = []
    if requiere_doctorado(t):
        alertas.append("Parece exigir doctorado (tu máximo título es maestría)")
    if pide_productividad(t):
        alertas.append("Pide producción académica/publicaciones; tu CV no las lista")
    if estado == "sin_fecha":
        alertas.append("No se detectó fecha de cierre: confirmar en la fuente")

    if tipo == "banco":
        alertas.append("Banco permanente: se postula una vez con tu hoja de vida; no hay perfil puntual")
        ajuste = "media"
    elif puntos >= 9 and nucleo:
        ajuste = "alta"
    elif puntos >= 5:
        ajuste = "media"
    else:
        ajuste = "baja"
    # Bajar nivel por bloqueos duros
    orden = ["baja", "media", "alta"]
    if tipo == "banco":
        pass
    elif any("doctorado" in a for a in alertas):
        ajuste = "baja"
    elif any("producción" in a for a in alertas) and ajuste != "baja":
        ajuste = orden[orden.index(ajuste) - 1]

    return {
        "ajuste": ajuste, "puntos": puntos, "coincidencias": sorted(set(hallados)),
        "tipo": tipo, "modalidad": modalidad, "ciudad": ciudad, "motivo_geo": motivo_geo,
        "cierre": cierre.isoformat() if cierre else None, "estado": estado, "alertas": alertas,
        "publicada": publicada.isoformat() if publicada else None,
    }
