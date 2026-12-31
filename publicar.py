"""Prepara un capítulo ya dibujado para publicarlo. No sube nada a ningún sitio.

    python publicar.py ejemplos/capitulo.json --paginas salida
"""
import argparse
import sys
import zipfile
from pathlib import Path

from PIL import Image

from manga import ErrorManga, cargar

EDADES = ("todos", "R-18", "R-18G")


def preparar(guion, carpeta, destino):
    """Crea páginas numeradas, PDF, CBZ y la ficha para rellenar el formulario."""
    datos = guion.get("publicacion") or {}
    faltan = [c for c in ("titulo", "descripcion", "etiquetas", "edad") if not datos.get(c)]
    if faltan:
        raise ErrorManga(f"En 'publicacion' falta: {', '.join(faltan)}.")
    if datos["edad"] not in EDADES:
        raise ErrorManga(f"'edad' debe ser una de: {', '.join(EDADES)}.")
    n = len(guion["paginas"])
    origen = [Path(carpeta) / f"pagina_{i:03}.png" for i in range(1, n + 1)]
    ausentes = [p.name for p in origen if not p.exists()]
    if ausentes:
        raise ErrorManga(f"Faltan páginas por dibujar: {', '.join(ausentes)}.")
    destino = Path(destino)
    if destino.exists() and any(destino.iterdir()):
        raise ErrorManga(f"La carpeta {destino} ya tiene archivos: elige otra con --destino.")
    destino.mkdir(parents=True, exist_ok=True)

    paginas = []
    for i, p in enumerate(origen, 1):
        with Image.open(p) as img:
            paginas.append(img.convert("RGB"))
        paginas[-1].save(destino / f"{i:03}.jpg", quality=93)
    paginas[0].save(destino / "capitulo.pdf", save_all=True, append_images=paginas[1:], resolution=200)
    with zipfile.ZipFile(destino / "capitulo.cbz", "w") as z:
        for i in range(1, n + 1):
            z.write(destino / f"{i:03}.jpg", f"{i:03}.jpg")
    (destino / "ficha.md").write_text(f"""# {datos['titulo']}

- Tipo: manga, {n} página(s)
- Etiquetas: {', '.join(datos['etiquetas'])}
- Edad: {datos['edad']}
- **Obra generada por IA: SÍ** (obligatorio marcarlo en Pixiv)

{datos['descripcion']}

## Antes de publicar

- [ ] He mirado todas las páginas: manos, caras y textos correctos.
- [ ] La edad y las etiquetas corresponden a lo que se ve.
- [ ] No imita a un artista concreto ni usa personajes ajenos.
- [ ] He marcado la casilla de obra generada por IA.
""", encoding="utf-8")
    return destino


def main(argv=None):
    p = argparse.ArgumentParser(description="Prepara un capítulo para publicarlo.")
    p.add_argument("guion")
    p.add_argument("--paginas", default="salida")
    p.add_argument("--destino", default="salida/publicar")
    a = p.parse_args(argv)
    try:
        print(preparar(cargar(a.guion), a.paginas, a.destino))
    except ErrorManga as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
