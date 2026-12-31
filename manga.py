"""Convierte prompts completos en páginas de manga.

    python manga.py ejemplos/capitulo.json --motor prueba
"""
import argparse
import base64
import hashlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ANCHO, ALTO, MARGEN, HUECO = 1600, 2400, 70, 24
FILAS_AUTO = {1: [1], 2: [1, 1], 3: [1, 2], 4: [1, 2, 1], 5: [2, 1, 2], 6: [2, 2, 2]}
POSICIONES = {
    "arriba-izquierda": (0, 0), "arriba": (.5, 0), "arriba-derecha": (1, 0),
    "izquierda": (0, .5), "centro": (.5, .5), "derecha": (1, .5),
    "abajo-izquierda": (0, 1), "abajo": (.5, 1), "abajo-derecha": (1, 1),
}
TIPOS = ("dialogo", "pensamiento", "narracion")


class ErrorManga(Exception):
    """Error que el usuario puede corregir."""


# ---------- Entrada ----------

def cargar(ruta):
    """Lee un .json con el guion, o un .txt con un prompt por párrafo."""
    try:
        texto = Path(ruta).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise ErrorManga(f"No se puede leer {ruta}: {e.strerror}") from e
    if Path(ruta).suffix.lower() == ".txt":
        prompts = [" ".join(p.split()) for p in re.split(r"\n\s*\n", texto) if p.strip()]
        guion = {"paginas": [{"vinetas": [{"prompt": p} for p in prompts[i:i + 5]]}
                             for i in range(0, len(prompts), 5)]}
    else:
        try:
            guion = json.loads(texto)
        except json.JSONDecodeError as e:
            raise ErrorManga(f"{ruta} no es JSON válido: {e}") from e
    validar(guion)
    return guion


def validar(guion):
    if not isinstance(guion, dict) or not guion.get("paginas"):
        raise ErrorManga("El guion no tiene ninguna página en 'paginas'.")
    personajes = guion.get("personajes", {})
    for np, pagina in enumerate(guion["paginas"], 1):
        vinetas = pagina.get("vinetas") or []
        if not vinetas:
            raise ErrorManga(f"La página {np} no tiene viñetas.")
        filas = pagina.get("filas")
        if filas is None:
            if len(vinetas) not in FILAS_AUTO:
                raise ErrorManga(f"La página {np} tiene {len(vinetas)} viñetas: indica 'filas'.")
        elif any(not isinstance(f, int) or f < 1 for f in filas) or sum(filas) != len(vinetas):
            raise ErrorManga(f"Página {np}: 'filas' debe sumar {len(vinetas)} viñetas.")
        for nv, v in enumerate(vinetas, 1):
            donde = f"Página {np}, viñeta {nv}"
            if not str(v.get("prompt", "")).strip():
                raise ErrorManga(f"{donde}: falta el prompt.")
            for p in v.get("personajes", []):
                if p not in personajes:
                    raise ErrorManga(f"{donde}: el personaje '{p}' no está definido.")
            for t in v.get("textos", []):
                if not str(t.get("texto", "")).strip():
                    raise ErrorManga(f"{donde}: hay un bocadillo sin texto.")
                if t.get("posicion", "arriba-derecha") not in POSICIONES:
                    raise ErrorManga(f"{donde}: posición '{t['posicion']}' desconocida.")
                if t.get("tipo", "dialogo") not in TIPOS:
                    raise ErrorManga(f"{donde}: tipo '{t['tipo']}' desconocido.")


def limpiar_tags(texto):
    """Pasa tags al estilo WD14 (long_hair, rem_(re:zero)) al formato de los generadores."""
    def limpiar(tag):
        tag = tag.strip()
        if tag.startswith("<") or tag.startswith("score_") or len(tag) <= 3:
            return tag  # LoRA, score_9 o emoticonos como ^_^
        tag = re.sub(r"_\(([^()]*)\)", r" \\(\1\\)", tag)
        return tag.replace("_", " ")
    return ", ".join(t for t in map(limpiar, texto.split(",")) if t)


def construir_prompt(guion, vineta):
    """Estilo + tags fijos de cada personaje + prompt de la viñeta, sin repetidos."""
    partes = [guion.get("estilo", "")]
    partes += [guion["personajes"][p] for p in vineta.get("personajes", [])]
    partes.append(vineta["prompt"])
    tags = limpiar_tags(", ".join(p for p in partes if p)).split(", ")
    return ", ".join(dict.fromkeys(tags))


# ---------- Generadores ----------

def _http(url, datos=None, espera=600):
    cuerpo = None if datos is None else json.dumps(datos).encode()
    pet = urllib.request.Request(url, data=cuerpo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pet, timeout=espera) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detalle = e.read().decode(errors="replace")[:500]
        raise ErrorManga(f"El generador respondió {e.code}: {detalle}") from e
    except OSError as e:
        raise ErrorManga(f"No se puede conectar con el generador en {url}: {e}") from e


class Prueba:
    """Dibuja el prompt sobre un fondo gris para revisar la maquetación sin GPU."""

    def firma(self):
        return "prueba"

    def generar(self, prompt, negativo, ancho, alto, semilla):
        img = Image.new("RGB", (ancho, alto), (205 - semilla % 5 * 12,) * 3)
        d = ImageDraw.Draw(img)
        f = fuente(max(18, ancho // 34))
        lineas = partir(d, prompt, f, ancho * .8)
        d.multiline_text((ancho / 2, alto / 2), "\n".join(lineas), font=f, fill=(70, 70, 70),
                         anchor="mm", align="center")
        return img


class A1111:
    """Stable Diffusion WebUI (o compatible) arrancado con --api."""

    def __init__(self, url, pasos, cfg):
        self.url, self.pasos, self.cfg = url.rstrip("/"), pasos, cfg

    def firma(self):
        return f"a1111|{self.url}|{self.pasos}|{self.cfg}"

    def generar(self, prompt, negativo, ancho, alto, semilla):
        r = json.loads(_http(self.url + "/sdapi/v1/txt2img", {
            "prompt": prompt, "negative_prompt": negativo, "width": ancho, "height": alto,
            "seed": semilla, "steps": self.pasos, "cfg_scale": self.cfg}))
        if not r.get("images"):
            raise ErrorManga("El generador no devolvió ninguna imagen.")
        return Image.open(io.BytesIO(base64.b64decode(r["images"][0].split(",", 1)[-1])))


class ComfyUI:
    def __init__(self, url, modelo, pasos, cfg, flujo=None, limite=900):
        self.url, self.limite = url.rstrip("/"), limite
        if flujo:
            self.flujo = json.loads(Path(flujo).read_text(encoding="utf-8"))
        elif modelo:
            self.flujo = self._flujo_basico(modelo, pasos, cfg)
        else:
            raise ErrorManga("ComfyUI necesita --modelo (nombre del checkpoint) o --flujo.")

    @staticmethod
    def _flujo_basico(modelo, pasos, cfg):
        def nodo(tipo, **entradas):
            return {"class_type": tipo, "inputs": entradas}
        return {
            "1": nodo("CheckpointLoaderSimple", ckpt_name=modelo),
            "2": nodo("CLIPTextEncode", clip=["1", 1], text="%prompt%"),
            "3": nodo("CLIPTextEncode", clip=["1", 1], text="%negativo%"),
            "4": nodo("EmptyLatentImage", width="%ancho%", height="%alto%", batch_size=1),
            "5": nodo("KSampler", model=["1", 0], positive=["2", 0], negative=["3", 0],
                      latent_image=["4", 0], seed="%semilla%", steps=pasos, cfg=cfg,
                      sampler_name="euler_ancestral", scheduler="normal", denoise=1),
            "6": nodo("VAEDecode", samples=["5", 0], vae=["1", 2]),
            "7": nodo("SaveImage", images=["6", 0], filename_prefix="manga"),
        }

    def firma(self):
        return f"comfyui|{self.url}|" + json.dumps(self.flujo, sort_keys=True)

    def _rellenar(self, x, valores):
        if isinstance(x, dict):
            return {k: self._rellenar(v, valores) for k, v in x.items()}
        if isinstance(x, list):
            return [self._rellenar(v, valores) for v in x]
        if isinstance(x, str):
            if x in valores:
                return valores[x]  # conserva los números como números
            return re.sub("|".join(valores), lambda m: str(valores[m[0]]), x)
        return x

    def generar(self, prompt, negativo, ancho, alto, semilla):
        flujo = self._rellenar(self.flujo, {"%prompt%": prompt, "%negativo%": negativo,
                                            "%ancho%": ancho, "%alto%": alto, "%semilla%": semilla})
        ident = json.loads(_http(self.url + "/prompt", {"prompt": flujo}))["prompt_id"]
        fin = time.monotonic() + self.limite
        while time.monotonic() < fin:
            tarea = json.loads(_http(f"{self.url}/history/{ident}")).get(ident)
            if tarea:
                if tarea.get("status", {}).get("status_str") == "error":
                    raise ErrorManga(f"ComfyUI falló: {str(tarea['status'].get('messages'))[-500:]}")
                imagenes = [i for s in tarea["outputs"].values() for i in s.get("images", [])]
                if not imagenes:
                    raise ErrorManga("El flujo de ComfyUI no guardó ninguna imagen.")
                imagenes.sort(key=lambda i: i["type"] != "output")
                q = urllib.parse.urlencode({k: imagenes[0][k] for k in ("filename", "subfolder", "type")})
                return Image.open(io.BytesIO(_http(f"{self.url}/view?{q}")))
            time.sleep(1)
        raise ErrorManga(f"ComfyUI no terminó en {self.limite} segundos.")


def tamano_generacion(ancho, alto):
    """Tamaño cercano a 1 megapíxel, múltiplo de 64 y con la proporción de la viñeta."""
    r = min(2.0, max(.5, ancho / alto))
    return round((1024 ** 2 * r) ** .5 / 64) * 64, round((1024 ** 2 / r) ** .5 / 64) * 64


# ---------- Maquetación ----------

_RUTA_FUENTE = Path(__file__).parent / "fuentes" / "ComicNeue-Bold.ttf"  # licencia OFL


def fuente(tam):
    try:
        return ImageFont.truetype(_RUTA_FUENTE, tam)
    except OSError as e:
        raise ErrorManga(f"No se puede abrir la fuente {_RUTA_FUENTE}") from e


def partir(d, texto, f, ancho):
    lineas = []
    for palabra in texto.split():
        if lineas and d.textlength(f"{lineas[-1]} {palabra}", font=f) <= ancho:
            lineas[-1] += " " + palabra
        else:
            lineas.append(palabra)
    return lineas


def cajas(filas, derecha_a_izquierda=True):
    """Rectángulos de las viñetas en orden de lectura."""
    alto = (ALTO - 2 * MARGEN - HUECO * (len(filas) - 1)) / len(filas)
    salida = []
    for i, n in enumerate(filas):
        ancho = (ANCHO - 2 * MARGEN - HUECO * (n - 1)) / n
        y = MARGEN + i * (alto + HUECO)
        columnas = reversed(range(n)) if derecha_a_izquierda else range(n)
        for c in columnas:
            x = MARGEN + c * (ancho + HUECO)
            salida.append(tuple(round(v) for v in (x, y, x + ancho, y + alto)))
    return salida


def dibujar_texto(d, caja, texto):
    x0, y0, x1, y1 = caja
    tipo = texto.get("tipo", "dialogo")
    factor = 1.15 if tipo == "narracion" else 1.5
    for tam in range(42, 19, -2):
        f = fuente(tam)
        lineas = partir(d, texto["texto"], f, ANCHO * .5 if tipo == "narracion" else min(ANCHO * .17, (x1 - x0) * .4))
        contenido = "\n".join(lineas)
        b = d.multiline_textbbox((0, 0), contenido, font=f, align="center")
        w, h = (b[2] - b[0]) * factor + 24, (b[3] - b[1]) * factor + 24
        if w <= (x1 - x0) * .7 and h <= (y1 - y0) * .5:
            break
    else:
        raise ErrorManga(f"Este texto no cabe en su viñeta: «{texto['texto'][:60]}»")
    px, py = POSICIONES[texto.get("posicion", "arriba-derecha")]
    m = 18
    x, y = x0 + m + px * (x1 - x0 - w - 2 * m), y0 + m + py * (y1 - y0 - h - 2 * m)
    zona = (x, y, x + w, y + h)
    if tipo == "narracion":
        d.rectangle(zona, fill="white", outline="black", width=4)
    else:
        d.ellipse(zona, fill="white", outline="black", width=4)
        lado = 1 if px < .5 else -1
        cx, base = x + w / 2, y + h
        if tipo == "pensamiento":
            for k, r in enumerate((11, 7)):
                bx, by = cx + lado * (w * .3 + k * 22), base + k * 20
                d.ellipse((bx - r, by - r, bx + r, by + r), fill="white", outline="black", width=3)
        elif py < 1:
            a, b2, punta = (cx - 16, base - 8), (cx + 16, base - 8), (cx + lado * 34, base + 40)
            d.polygon((a, b2, punta), fill="white")
            d.line((a, punta, b2), fill="black", width=4)
    d.multiline_text((x + w / 2, y + h / 2), contenido, font=f, fill="black",
                     anchor="mm", align="center")


def generar_manga(guion, motor, salida, color=False, avisar=print):
    """Genera las páginas y devuelve sus rutas. Reutiliza las viñetas ya dibujadas."""
    salida = Path(salida)
    (salida / "vinetas").mkdir(parents=True, exist_ok=True)
    total, hechas, rutas, indice = sum(len(p["vinetas"]) for p in guion["paginas"]), 0, [], []
    negativo = limpiar_tags(guion.get("negativo", ""))
    for np, pagina in enumerate(guion["paginas"], 1):
        lienzo = Image.new("RGB", (ANCHO, ALTO), "white")
        d = ImageDraw.Draw(lienzo)
        vinetas = pagina["vinetas"]
        filas = pagina.get("filas") or FILAS_AUTO[len(vinetas)]
        for nv, (v, caja) in enumerate(zip(vinetas, cajas(filas, guion.get("lectura") != "izquierda-a-derecha")), 1):
            hechas += 1
            w, h = caja[2] - caja[0], caja[3] - caja[1]
            gw, gh = tamano_generacion(w, h)
            semilla = v.get("semilla", guion.get("semilla", 1000) + hechas)
            datos = (construir_prompt(guion, v), negativo, gw, gh, semilla)
            clave = hashlib.sha256(json.dumps([motor.firma(), *datos]).encode()).hexdigest()[:20]
            archivo = salida / "vinetas" / f"{clave}.png"
            if archivo.exists():
                avisar(f"[{hechas}/{total}] ya estaba dibujada")
            else:
                avisar(f"[{hechas}/{total}] dibujando ({gw}x{gh}, semilla {semilla})")
                parcial = archivo.with_suffix(".tmp")
                motor.generar(*datos).convert("RGB").save(parcial, "PNG")
                parcial.replace(archivo)
            indice.append({"pagina": np, "vineta": nv, "archivo": f"vinetas/{archivo.name}",
                           "prompt": datos[0], "semilla": semilla})
            with Image.open(archivo) as img:
                img = ImageOps.fit(img.convert("RGB"), (w, h), Image.Resampling.LANCZOS)
            if not color:
                img = ImageOps.grayscale(img).convert("RGB")
            lienzo.paste(img, caja[:2])
            for t in v.get("textos", []):
                dibujar_texto(d, caja, t)
            d.rectangle(caja, outline="black", width=6)
        ruta = salida / f"pagina_{np:03}.png"
        lienzo.save(ruta)
        rutas.append(ruta)
    (salida / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=2), encoding="utf-8")
    return rutas


def main(argv=None):
    global _RUTA_FUENTE
    p = argparse.ArgumentParser(description="Convierte prompts completos en páginas de manga.")
    p.add_argument("guion", help="archivo .json, o .txt con un prompt por párrafo")
    p.add_argument("--motor", choices=("prueba", "comfyui", "a1111"), default="prueba")
    p.add_argument("--url", help="dirección del generador")
    p.add_argument("--modelo", help="checkpoint de ComfyUI, p. ej. modelo.safetensors")
    p.add_argument("--flujo", help="flujo propio de ComfyUI exportado en formato API")
    p.add_argument("--pasos", type=int, default=28)
    p.add_argument("--cfg", type=float, default=5.5)
    p.add_argument("--salida", default="salida")
    p.add_argument("--color", action="store_true", help="no pasar a blanco y negro")
    p.add_argument("--fuente", help="fuente .ttf u .otf para los bocadillos")
    a = p.parse_args(argv)
    if a.fuente:
        _RUTA_FUENTE = a.fuente
    try:
        guion = cargar(a.guion)
        if a.motor == "comfyui":
            motor = ComfyUI(a.url or "http://127.0.0.1:8188", a.modelo, a.pasos, a.cfg, a.flujo)
        elif a.motor == "a1111":
            motor = A1111(a.url or "http://127.0.0.1:7860", a.pasos, a.cfg)
        else:
            motor = Prueba()
        for ruta in generar_manga(guion, motor, a.salida, a.color):
            print(ruta)
    except ErrorManga as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
