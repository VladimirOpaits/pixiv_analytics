import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from compilar import compilar, referencias
from manga import construir_prompt


def test_compilar():
    plan = json.loads(Path("ejemplos/beat_sheet.json").read_text(encoding="utf-8"))
    guion = compilar(plan)
    v = guion["paginas"][0]["vinetas"]
    assert "train_station" in v[2]["prompt"] and "train_station" not in v[3]["prompt"]
    assert "train_interior" in v[3]["prompt"]
    prompt = construir_prompt(guion, v[2])
    assert "long coat" in prompt and "Todavía" not in prompt
    plan["beat_sheet"][0]["vinetas"][-1]["scene_cut"] = False
    with pytest.raises(ValueError, match="scene_cut"):
        compilar(plan)


def test_posiciones():
    pytest.importorskip("numpy")
    from rag import page_unit, windows

    m = dict(manga_id=1, author_id=1, page_count=40, source_mode="female_r18")
    rows = [page_unit(m, f"p{i:03}.png") for i in [0, 1, 2, 4, 11, 39]]
    assert rows[0]["is_cover"] and rows[0]["norm_pos"] is None
    assert rows[1]["norm_pos"] == 0 and rows[-1]["norm_pos"] == 1
    assert rows[4]["norm_pos"] == pytest.approx(10 / 38)
    assert rows[1]["audience"] == "female"
    assert list(windows(rows, 2)) == [(1, 2)]
    assert not list(windows(rows, 3))


def test_prohibir_autor_y_duplicados():
    np = pytest.importorskip("numpy")
    from rag import references
    rows = [dict(manga_id=i, author_id=a, page_idx=1, is_cover=False)
            for i, a in enumerate([1, 1, 2, 3])]
    emb = np.array([[1, 0], [.8, .6], [1, 0], [.6, .8]])
    assert next(references(rows, emb, 1))[1][0][0] == (3,)
    assert next(references(rows[:3], emb[:3], 1))[1] == []


def test_analisis_hasta_guion(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    import analyze_wd14

    data = []
    for mid in [1, 2]:
        paths = []
        for i in range(4):
            path = tmp_path / str(mid) / f"p{i:03}.png"
            path.parent.mkdir(exist_ok=True)
            path.touch()
            paths.append(str(path))
        data.append(dict(manga_id=mid, author_id=mid, page_count=8, title="Test",
                         rank=mid, local_pages=paths, views=100, bookmarks=5))
    (tmp_path / "mangas.json").write_text(json.dumps(data))

    def predict(path, **kwargs):
        vector = [1, 0] if path.parent.name == "1" else [.6, .8]
        return SimpleNamespace(general={"smile": .8, "green_hair": .9}, rating=dict(general=1, sensitive=0, questionable=0, explicit=0),
                               embedding=np.array(vector), all_probs=np.array([.8, .9]))

    fake = SimpleNamespace(device="cpu", predict=predict)
    monkeypatch.setitem(sys.modules, "wd14_tagger", SimpleNamespace(WD14Tagger=lambda: fake))
    monkeypatch.setattr(sys, "argv", ["analyze_wd14.py", "--data-dir", str(tmp_path)])
    analyze_wd14.main()
    df = pd.read_parquet(tmp_path / "page_features.parquet")
    assert df.is_cover.sum() == 2 and df.norm_pos.max() < .5
    assert len(json.loads((tmp_path / "references_w3.json").read_text())) == 2
    refs = referencias(tmp_path, 1)
    ref = dict(query_page=1, manga_id=2, page_idx=1)
    panel = dict(visual_beat=ref, scene_state="park")
    plan = dict(story_bible={}, beat_sheet=[dict(vinetas=[panel])])
    assert compilar(plan, refs)["paginas"][0]["vinetas"][0]["prompt"] == "smile, park"
    plan["beat_sheet"][0]["vinetas"] = [dict(panel) for _ in range(3)]
    with pytest.raises(ValueError, match="Máximo"):
        compilar(plan, refs)
