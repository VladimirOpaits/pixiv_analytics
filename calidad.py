"""Revisa las viñetas del índice con WD14 sin alterar las imágenes ni el guion."""

import argparse
import csv
import json
from pathlib import Path

from PIL import Image, ImageOps

MODELO = "SmilingWolf/wd-swinv2-tagger-v3"


CALIDAD = {"masterpiece", "best_quality", "high_quality", "great_quality", "normal_quality",
           "low_quality", "worst_quality", "amazing_quality", "absurdres", "highres", "lowres"}


def normalizar(tag):
    tag = tag.replace(r"\(", "(").replace(r"\)", ")")
    return "_".join(tag.casefold().replace("_", " ").split())


def comparar(prompt, detectados, vocabulario):
    """Devuelve ausencias, tags no evaluables y el número de tags evaluables."""
    pedidos = dict.fromkeys(normalizar(t) for t in prompt.split(",") if t.strip())
    pedidos = [t for t in pedidos if t not in CALIDAD and not t.startswith(("score_", "<lora:"))]
    vistos = {normalizar(t) for t in detectados}
    faltan = [t for t in pedidos if t in vocabulario and t not in vistos]
    desconocidos = [t for t in pedidos if t not in vocabulario]
    return faltan, desconocidos, len(pedidos) - len(desconocidos)


def preparar(imagen, lado):
    import numpy as np

    # WD14 espera un cuadrado blanco con canales BGR, valores 0..255 y lote NHWC.
    rgba = imagen.convert("RGBA")
    fondo = Image.new("RGB", rgba.size, "white")
    fondo.paste(rgba, mask=rgba.getchannel("A"))
    cuadro = ImageOps.pad(fondo, (lado, lado), method=Image.Resampling.BICUBIC, color="white")
    return np.ascontiguousarray(np.asarray(cuadro, dtype=np.float32)[None, :, :, ::-1])


class WD14:
    def __init__(self, umbral, modelo=MODELO):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download

        self.umbral = umbral
        csv_tags = hf_hub_download(modelo, "selected_tags.csv")
        with open(csv_tags, encoding="utf-8-sig", newline="") as f:
            # Conservar los índices originales, incluidas las posiciones de clasificación.
            self.tags = {i: normalizar(fila["name"]) for i, fila in enumerate(csv.DictReader(f))
                         if fila["category"] in ("0", "4")}
        self.vocabulario = set(self.tags.values())
        self.sesion = ort.InferenceSession(hf_hub_download(modelo, "model.onnx"),
                                           providers=["CPUExecutionProvider"])
        self.entrada = self.sesion.get_inputs()[0]

    def detectar(self, ruta):
        with Image.open(ruta) as imagen:
            lote = preparar(imagen, self.entrada.shape[1])
        valores = self.sesion.run(None, {self.entrada.name: lote})[0][0]
        return {tag for i, tag in self.tags.items() if valores[i] >= self.umbral}


def revisar(indice, modelo):
    entradas = json.loads(indice.read_text(encoding="utf-8"))
    if not isinstance(entradas, list) or not entradas:
        raise ValueError("El índice debe contener una lista de viñetas no vacía.")
    carpeta = (indice.parent / "vinetas").resolve()
    errores = 0
    propuestas = []
    for numero, v in enumerate(entradas, 1):
        try:
            ruta = (indice.parent / v["archivo"]).resolve()
            if ruta.parent != carpeta or not isinstance(v["prompt"], str):
                raise ValueError("Ruta o prompt inválido")
            nombre = f"pág. {v['pagina']}, viñeta {v['vineta']} (semilla {v['semilla']})"
            detectados = modelo.detectar(ruta)
            faltan, desconocidos, evaluables = comparar(v["prompt"], detectados, modelo.vocabulario)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            errores += 1
            print(f"Sin evaluar, entrada {numero}: {exc}")
            continue
        if faltan:
            print(f"{nombre} — no detectados: {', '.join(faltan)}")
            if len(faltan) * 10 > evaluables * 3:
                propuestas.append(nombre)
        elif not evaluables:
            print(f"{nombre} — sin tags evaluables")
        else:
            print(f"{nombre} — sin ausencias entre los tags evaluables")
        if desconocidos:
            print("  Fuera del vocabulario:", ", ".join(desconocidos))
    print("Candidatas a redibujo (revisar antes):", " / ".join(propuestas) or "ninguna")
    return errores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indice", type=Path, default=Path("salida/indice.json"))
    parser.add_argument("--umbral", type=float, default=0.35)
    parser.add_argument("--modelo", default=MODELO, help="Repositorio WD14 ONNX en Hugging Face")
    args = parser.parse_args()
    if not 0 < args.umbral <= 1:
        parser.error("El umbral debe ser mayor que 0 y como máximo 1.")
    if not args.indice.is_file():
        parser.error(f"No existe {args.indice}. Genera las viñetas con manga.py.")
    try:
        modelo = WD14(args.umbral, args.modelo)
    except ImportError:
        parser.error("Instala las dependencias con pip install -r requirements-calidad.txt")
    except Exception as exc:
        parser.error(f"No se pudo cargar WD14: {exc}")
    try:
        return 1 if revisar(args.indice, modelo) else 0
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
