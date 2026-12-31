import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import calidad  # noqa: E402


def test_comparar():
    assert calidad.comparar(" Black Hair, rain, RAIN, masterpiece, ",
                            ["black_hair", "city"], {"black_hair", "rain"}) == (
                                ["rain"], [], 2)


def test_indice(tmp_path, capsys):
    carpeta = tmp_path / "vinetas"
    carpeta.mkdir()
    indice = tmp_path / "indice.json"
    entradas = []
    for i, prompt in enumerate(["solo", "rain, solo", "best_quality", "solo"], 1):
        entradas.append(dict(pagina=2, vineta=i, archivo=f"vinetas/{i}.png",
                             prompt=prompt, semilla=100 + i))
        if i != 1:
            (carpeta / f"{i}.png").write_text("solo")
    original = json.dumps(entradas)
    indice.write_text(original)
    modelo = SimpleNamespace(vocabulario={"solo", "rain"}, detectar=lambda p: [p.read_text()])
    assert calidad.revisar(indice, modelo) == 1
    salida = capsys.readouterr().out
    assert "Sin evaluar, entrada 1" in salida
    assert "no detectados: rain" in salida
    assert "sin tags evaluables" in salida
    assert "sin ausencias" in salida
    assert salida.splitlines()[-1].endswith("pág. 2, viñeta 2 (semilla 102)")
    assert indice.read_text() == original


def test_wd14_simulado(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    csv = tmp_path / "tags.csv"
    csv.write_text("name,category\nsafe,9\nsolo,0\nrain,0\nakira,4\n")
    ruta = tmp_path / "imagen.png"
    img = Image.new("RGBA", (4, 2), "red")
    img.putpixel((0, 0), (0, 0, 0, 0))
    img.save(ruta)

    def inferir(_, datos):
        lote = datos["imagen"]
        assert lote.shape == (1, 4, 4, 3)
        assert lote.dtype == np.float32
        assert lote[0, 0, 0].tolist() == [255, 255, 255]
        assert lote[0, 1, 0].tolist() == [255, 255, 255]
        assert lote[0, 1, 1].tolist() == [0, 0, 255]
        return [[[1, 0.5, 0.49, 0.8]]]

    entrada = SimpleNamespace(name="imagen", shape=[None, 4, 4, 3])
    sesion = SimpleNamespace(get_inputs=lambda: [entrada], run=inferir)
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(
        InferenceSession=lambda *a, **kw: sesion))
    monkeypatch.setitem(sys.modules, "huggingface_hub", SimpleNamespace(
        hf_hub_download=lambda modelo, archivo: csv))
    modelo = calidad.WD14(0.5)
    assert modelo.vocabulario == {"solo", "rain", "akira"}
    assert modelo.detectar(ruta) == {"solo", "akira"}


def test_prompt_escapado():
    from manga import limpiar_tags
    prompt = limpiar_tags("rem_(re:zero), best_quality, score_9, rain, desconocido")
    assert calidad.comparar(prompt, ["rem_(re:zero)"],
                            {"rem_(re:zero)", "best_quality", "rain", "score_9"}) == (
                                ["rain"], ["desconocido"], 2)


@pytest.mark.parametrize("ausentes,redibujar", [(3, False), (4, True)])
def test_limite_redibujo(tmp_path, capsys, ausentes, redibujar):
    tags = [f"tag{i}" for i in range(10)]
    indice = tmp_path / "indice.json"
    indice.write_text(json.dumps([dict(pagina=1, vineta=1, semilla=1, archivo="vinetas/a.png",
                                       prompt=", ".join(tags + ["tag0", "masterpiece", "desconocido"]))]))
    modelo = SimpleNamespace(vocabulario=set(tags + ["masterpiece"]),
                             detectar=lambda ruta: tags[ausentes:])
    assert calidad.revisar(indice, modelo) == 0
    informe = capsys.readouterr().out
    assert "no detectados: tag0" in informe
    assert ("viñeta 1" in informe.splitlines()[-1]) == redibujar
