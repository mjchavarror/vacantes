import sys
from datetime import date
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
from scoring import detectar_cierre, evaluar, norm  # noqa: E402
from scraper import partir_perfiles  # noqa: E402

PERFIL = yaml.safe_load((RAIZ / "config/perfil.yaml").read_text(encoding="utf-8"))
HOY = date(2026, 12, 10)


def ev(texto, ciudad="Ibagué", mod="presencial"):
    return evaluar(texto, PERFIL, ciudad, mod, HOY)


# --- Casos basados en perfiles reales de la Universidad del Tolima (semestre B 2026) ---
def test_sociologia_planta_ibague_sirve():
    t = ("Convocatoria docente planta tiempo completo. Humanas y Artes CHA-02-2026: profesional en Sociología, "
         "maestría en Ciencia Política, Políticas Públicas, Estudios Culturales, Medio Ambiente o Derechos Humanos. "
         "Dos años de experiencia docente. Cierre de inscripciones: 20 de diciembre de 2026.")
    r = ev(t)
    assert r and r["tipo"] == "planta" and r["ajuste"] in ("media", "baja")


def test_agronomia_planta_sirve_por_tema_agrario():
    t = ("Convocatoria docente planta tiempo completo Ingeniería Agronómica IA-01-2026: maestría o doctorado en "
         "Ciencias Agrarias, sistemas de producción agropecuaria. Desarrollo rural. Hasta el 15 de enero de 2027.")
    assert ev(t) is not None


# --- Reglas de modalidad y ciudad ---
def test_catedra_presencial_fuera_de_bogota_cali_no_sirve():
    t = ("Convocatoria docentes hora cátedra presencial Montería, antropología, género, enfoque diferencial. "
         "Cierre: 20 de diciembre de 2026.")
    assert ev(t, "Montería") is None


def test_catedra_presencial_en_bogota_sirve():
    t = ("Convocatoria docentes hora cátedra Bogotá, antropología, género, enfoque diferencial, maestría. "
         "Cierre: 20 de diciembre de 2026.")
    r = ev(t, "Bogotá")
    assert r and r["ajuste"] == "alta"


def test_remoto_en_cualquier_ciudad_sirve():
    t = ("Convocatoria docentes ocasionales modalidad a distancia, ciencias sociales, género, antropología, "
         "enfoque diferencial. Maestría. Cierre 30 de diciembre de 2026.")
    r = ev(t, "Pasto")
    assert r and r["modalidad"] == "remoto"


# --- Bloqueos ---
def test_exige_doctorado_baja():
    t = ("Concurso profesoral planta tiempo completo. Título de doctor en Antropología, género, enfoque diferencial, "
         "desarrollo rural. Cierre: 20 de diciembre de 2026.")
    r = ev(t, "Bogotá")
    assert r and r["ajuste"] == "baja" and any("doctorado" in a for a in r["alertas"])


def test_maestria_o_doctorado_no_penaliza():
    t = ("Concurso profesoral planta tiempo completo. Maestría o doctorado en Antropología, género, enfoque "
         "diferencial, desarrollo rural. Cierre: 20 de diciembre de 2026.")
    r = ev(t, "Bogotá")
    assert r and not any("doctorado" in a for a in r["alertas"])


def test_cerrada_se_descarta():
    t = ("Convocatoria docente planta antropología género enfoque diferencial. Cierre de la convocatoria: "
         "10 de abril de 2026.")
    assert ev(t, "Bogotá") is None


def test_monitoria_se_descarta():
    t = ("Convocatoria monitoria estudiantes pregrado docente apoyo antropología género. Cierre 20 de diciembre de 2026 "
         "para estudiantes de la universidad en el segundo periodo.")
    assert ev(t, "Bogotá") is None


def test_sin_relacion_con_el_perfil_se_descarta():
    t = ("Convocatoria docente planta tiempo completo Ingeniería de Sistemas, programación, bases de datos. "
         "Cierre 20 de diciembre de 2026. Departamento de sistemas.")
    assert ev(t, "Bogotá") is None


def test_banco_permanente_unad_se_incluye():
    t = ("Convocatoria nacional permanente para la postulación de hojas de vida de docentes ocasionales y de hora "
         "cátedra. Banco de hojas de vida abierto de manera continua durante todo el año académico. A distancia.")
    r = ev(t, "Bogotá", "remoto")
    assert r and r["tipo"] == "banco" and r["ajuste"] == "media"


def test_fecha_cierre_detectada():
    cierre, estado = detectar_cierre(norm("Cierre de la convocatoria: 16 de agosto de 2027"), HOY)
    assert estado == "abierta" and cierre.year == 2027


def test_partir_perfiles():
    base = "x " * 120
    texto = f"Intro\nPerfil CHA-01 {base}\nPerfil CHA-02 {base}\nPerfil CE-03 {base}"
    assert len(partir_perfiles(texto)) >= 3


# --- Correcciones tras la primera corrida real ---
def test_noticia_no_es_convocatoria():
    t = ("Investigadores Unicaucanos compartieron sus avances científicos en escenarios internacionales de ciencia y "
         "tecnología de alimentos. Sistemas alimentarios, sostenibilidad, educación, doctorado en ciencias.")
    assert ev(t, "Popayán") is None


def test_ruta_de_noticia_se_descarta():
    t = "Convocatoria docente planta antropología género enfoque diferencial. Cierre: 20 de enero de 2027."
    assert evaluar(t, PERFIL, "Bogotá", "presencial", HOY, url="https://x.edu.co/noticias/abc/") is None


def test_vieja_sin_fecha_de_cierre_se_descarta():
    t = ("Convocatoria docente planta tiempo completo antropología género enfoque diferencial, maestría en ciencias "
         "sociales. Quien quiera aspirar debe enviar hoja de vida.")
    assert evaluar(t, PERFIL, "Bogotá", "presencial", HOY, publicada=date(2026, 4, 15)) is None
    assert evaluar(t, PERFIL, "Bogotá", "presencial", HOY, publicada=date(2026, 11, 20)) is not None


def test_ciudad_por_defecto_de_la_universidad():
    t = ("Convocatoria docente ocasional antropología género. Cierre 20 de enero de 2027. "
         + "relleno " * 200 + "Cali Cali Cali")
    r = ev(t, "Popayán", "remoto")
    assert r and r["ciudad"] == "Popayán"
