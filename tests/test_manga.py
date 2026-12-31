import base64
import io
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import manga  # noqa: E402
import publicar  # noqa: E402


def png():
    b = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(b, "PNG")
    return b.getvalue()


@pytest.fixture
def servidor():
    recibido = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def responder(self, cuerpo):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode())

        def do_POST(self):
            recibido.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.responder({"prompt_id": "x"} if self.path == "/prompt"
                           else {"images": [base64.b64encode(png()).decode()]})

        def do_GET(self):
            img = {"filename": "a.png", "subfolder": "", "type": "output"}
            self.responder(png() if self.path.startswith("/view?filename=a.png") else
                           {"x": {"status": {"status_str": "success"},
                                  "outputs": {"7": {"images": [img]}}}})

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}", recibido
    s.shutdown()


def test_tags_wd14():
    assert manga.limpiar_tags("long_hair, rem_(re:zero), ^_^, score_9, <lora:mi_lora:0.8>, (red_eyes:1.2)") == \
        r"long hair, rem \(re:zero\), ^_^, score_9, <lora:mi_lora:0.8>, (red eyes:1.2)"


def test_prompt_une_personaje_sin_repetir():
    g = {"estilo": "manga", "personajes": {"A": "1boy, black_hair"}}
    assert manga.construir_prompt(g, {"personajes": ["A"], "prompt": "1boy, rain"}) == \
        "manga, 1boy, black hair, rain"


def test_lectura_japonesa_empieza_por_la_derecha():
    a, b = manga.cajas([2])
    assert a[0] > b[0]
    a, b = manga.cajas([2], False)
    assert a[0] < b[0]


def test_ejemplo_completo_y_reanudacion(tmp_path):
    g = manga.cargar(RAIZ / "ejemplos/capitulo.json")
    ruta, = manga.generar_manga(g, manga.Prueba(), tmp_path, avisar=lambda *_: None)
    assert Image.open(ruta).size == (manga.ANCHO, manga.ALTO)
    indice = json.loads((tmp_path / "indice.json").read_text(encoding="utf-8"))
    assert [i["vineta"] for i in indice] == [1, 2, 3, 4]
    assert all((tmp_path / i["archivo"]).exists() for i in indice)
    avisos = []
    manga.generar_manga(g, manga.Prueba(), tmp_path, avisar=avisos.append)
    assert len(avisos) == 4 and all("ya estaba" in a for a in avisos)


def test_txt_cinco_por_pagina(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("\n\n".join(f"1girl, pose {i}" for i in range(7)), encoding="utf-8")
    assert [len(p["vinetas"]) for p in manga.cargar(f)["paginas"]] == [5, 2]


@pytest.mark.parametrize("vineta, mensaje", [
    ({"prompt": ""}, "falta el prompt"),
    ({"prompt": "a", "personajes": ["Nadie"]}, "no está definido"),
    ({"prompt": "a", "textos": [{"texto": "x", "posicion": "allí"}]}, "desconocida"),
])
def test_errores_claros(vineta, mensaje):
    with pytest.raises(manga.ErrorManga, match=mensaje):
        manga.validar({"paginas": [{"vinetas": [vineta]}]})


def test_a1111(servidor):
    url, recibido = servidor
    img = manga.A1111(url, 20, 5).generar("hola", "malo", 512, 768, 7)
    assert img.size == (64, 64)
    assert recibido[0]["prompt"] == "hola" and recibido[0]["seed"] == 7


def test_comfyui(servidor):
    url, recibido = servidor
    img = manga.ComfyUI(url, "m.safetensors", 20, 5).generar('di "hola"', "malo", 512, 768, 7)
    assert img.size == (64, 64)
    f = recibido[0]["prompt"]
    assert f["2"]["inputs"]["text"] == 'di "hola"'
    assert f["5"]["inputs"]["seed"] == 7 and f["4"]["inputs"]["width"] == 512


def test_servidor_apagado():
    with pytest.raises(manga.ErrorManga, match="No se puede conectar"):
        manga.A1111("http://127.0.0.1:9", 20, 5).generar("a", "", 64, 64, 1)


def test_la_fuente_tiene_los_caracteres_del_espanol():
    f = manga.fuente(40)
    vacio = bytes(f.getmask("\uffff"))
    assert all(bytes(f.getmask(c)) != vacio for c in "áéíóúüñÁÉÍÓÚÜÑ¡¿«»…—")


def test_preparar_publicacion(tmp_path):
    g = manga.cargar(RAIZ / "ejemplos/capitulo.json")
    with pytest.raises(manga.ErrorManga, match="Faltan páginas"):
        publicar.preparar(g, tmp_path, tmp_path / "pub")
    manga.generar_manga(g, manga.Prueba(), tmp_path, avisar=lambda *_: None)
    d = publicar.preparar(g, tmp_path, tmp_path / "pub")
    assert {p.name for p in d.iterdir()} == {"001.jpg", "capitulo.pdf", "capitulo.cbz", "ficha.md"}
    assert "generada por IA: SÍ" in (d / "ficha.md").read_text(encoding="utf-8")
    with pytest.raises(manga.ErrorManga, match="ya tiene archivos"):
        publicar.preparar(g, tmp_path, d)
