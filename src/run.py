"""Corrida semanal: rastrea, evalúa, guarda docs/data.json. Uso: python src/run.py"""
import hashlib
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
from scoring import evaluar  # noqa: E402
from scraper import partir_perfiles, rastrear_universidad  # noqa: E402

ORDEN = {"alta": 0, "media": 1, "baja": 2}


def main(solo=None):
    perfil = yaml.safe_load((RAIZ / "config/perfil.yaml").read_text(encoding="utf-8"))
    unis = yaml.safe_load((RAIZ / "config/universidades.yaml").read_text(encoding="utf-8"))["universidades"]
    if solo:
        unis = [u for u in unis if u["id"] in solo]
    vistos_f = RAIZ / "data/vistas.json"
    vistas = json.loads(vistos_f.read_text()) if vistos_f.exists() else {}
    hoy = date.today()
    vacantes, salud = [], {}

    for u in unis:
        docs, salud[u["id"]] = rastrear_universidad(u)
        salud[u["id"]]["nombre"] = u["nombre"]
        n = 0
        for d in docs:
            for i, trozo in enumerate(partir_perfiles(d["texto"])):
                ev = evaluar(trozo, perfil, u["ciudad"], u.get("modalidad_por_defecto", "presencial"), hoy,
                             titulo=d["titulo"], url=d["url"], publicada=d.get("fecha"))
                if not ev:
                    continue
                vid = hashlib.sha1(f"{d['url']}#{i}#{trozo[:120]}".encode()).hexdigest()[:12]
                vistas.setdefault(vid, hoy.isoformat())
                vacantes.append({
                    "id": vid, "universidad": u["nombre"], "titulo": d["titulo"][:140], "url": d["url"],
                    "extracto": " ".join(trozo.split())[:420], "primera_vez": vistas[vid],
                    "nueva": (hoy - date.fromisoformat(vistas[vid])) <= timedelta(days=7), **ev,
                })
                n += 1
        salud[u["id"]]["vacantes_compatibles"] = n

    vacantes.sort(key=lambda v: (ORDEN[v["ajuste"]], v["cierre"] or "9999", -v["puntos"]))
    vistos_f.parent.mkdir(exist_ok=True)
    vistos_f.write_text(json.dumps(vistas, indent=1))
    salida = {"actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"), "total": len(vacantes),
              "vacantes": vacantes, "salud": salud}
    (RAIZ / "docs/data.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Listo: {len(vacantes)} vacantes compatibles")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
