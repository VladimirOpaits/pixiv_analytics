"""Compila la salida del Panel Director al contrato JSON de manga.py."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from manga import validar

# Lista conservadora. Los tags ajenos a ella nunca pasan del donante al prompt.
DINAMICOS = set("""
standing sitting walking running kneeling lying jumping leaning_forward
looking_at_viewer looking_away looking_back looking_up looking_down
from_above from_below from_side from_behind profile close-up wide_shot
upper_body lower_body full_body cowboy_shot dutch_angle
smile grin frown crying tears blush surprised angry serious closed_eyes open_mouth
""".split())


def referencias(directorio, origen):
    """Resuelve referencias W=1 por identificador estable, sin copiar texto ni identidad."""
    import pandas as pd

    filas = pd.read_parquet(directorio / "page_features.parquet").to_dict("records")
    pares = json.loads((directorio / "references_w1.json").read_text(encoding="utf-8"))
    permitidas = {}
    for par in pares:
        consulta = filas[par["query_rows"][0]]
        fuente = filas[par["donor_rows"][0]]
        if consulta["manga_id"] != origen or consulta["is_cover"] or fuente["is_cover"]:
            continue
        if fuente["manga_id"] == origen or fuente["author_id"] == consulta["author_id"]:
            continue
        if not 0 <= par["similarity"] < 0.95:
            continue
        clave = (consulta["page_idx"], fuente["manga_id"], fuente["page_idx"])
        permitidas[clave] = [t for t in fuente["top_wd14_tags"] if t in DINAMICOS]
    return permitidas


def compilar(plan, disponibles=None):
    guion = deepcopy(plan["story_bible"])
    guion["paginas"] = deepcopy(plan["beat_sheet"])
    escena = None
    usos = Counter()
    for pagina in guion["paginas"]:
        for v in pagina["vinetas"]:
            corte = v.pop("scene_cut", False)
            nueva = v.pop("scene_state", None)
            if not isinstance(corte, bool):
                raise ValueError("scene_cut debe ser booleano")
            if escena is None or corte:
                if not isinstance(nueva, str) or not nueva.strip():
                    raise ValueError("Falta scene_state inicial o tras un corte")
                escena = nueva
            elif nueva is not None and nueva != escena:
                raise ValueError("Cambiar scene_state requiere scene_cut")
            partes = [v.pop("dynamic_tags", "")]
            ref = v.pop("visual_beat", None)
            if ref is not None:
                clave = (ref["query_page"], ref["manga_id"], ref["page_idx"])
                tags = (disponibles or {}).get(clave)
                if not tags:
                    raise ValueError(f"Referencia no elegible o sin tags dinámicos: {clave}")
                usos[ref["manga_id"]] += 1
                if usos[ref["manga_id"]] > 2:
                    raise ValueError("Máximo de dos referencias por manga y capítulo")
                partes.extend(tags)
            partes.append(escena)
            v["prompt"] = ", ".join(t for t in partes if t)
    validar(guion)
    return guion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--salida", type=Path, default=Path("salida/capitulo.json"))
    args = parser.parse_args()
    if args.plan.resolve() == args.salida.resolve():
        parser.error("Elige una salida distinta del plan")
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    disponibles = referencias(args.data_dir, plan["scenario_donor_id"]) if args.data_dir else None
    guion = compilar(plan, disponibles)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(guion, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
