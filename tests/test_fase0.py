"""Pruebas de la fase 0 del árbol de triaje. Datos sintéticos con el formato real de SCIN y PAD."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dermatriage import arbol as A
from dermatriage import fase0 as F

EVALUABLE = A.SCIN_EVALUABLE
NO_EVALUABLE = "NO_IMAGE_QUALITY_INSUFFICIENT"


def caso_scin(case_id, diferencial, duracion="LESS_THAN_ONE_WEEK", fiebre=None,
              sin_sintomas="YES", calidad=EVALUABLE, imagenes=2, fst="FST3", monk=5.0):
    fila = {
        "case_id": str(case_id),
        "condition_duration": duracion,
        "fitzpatrick_skin_type": "FST2",
        "other_symptoms_fever": fiebre,
        "other_symptoms_chills": None,
        "other_symptoms_mouth_sores": None,
        "other_symptoms_shortness_of_breath": None,
        "other_symptoms_no_relevant_symptoms": sin_sintomas,
    }
    for i in (1, 2, 3):
        fila[f"image_{i}_path"] = f"dataset/images/{case_id}{i}.png" if i <= imagenes else None
    etiqueta = {
        "case_id": str(case_id),
        "dermatologist_gradable_for_skin_condition_1": calidad,
        "dermatologist_gradable_for_skin_condition_2": None,
        "dermatologist_gradable_for_skin_condition_3": None,
        "weighted_skin_condition_label": repr(diferencial),
        "dermatologist_fitzpatrick_skin_type_label_1": fst,
        "dermatologist_fitzpatrick_skin_type_label_2": None,
        "dermatologist_fitzpatrick_skin_type_label_3": None,
        "monk_skin_tone_label_us": monk,
    }
    return fila, etiqueta


@pytest.fixture
def directorio_scin(tmp_path):
    casos, etiquetas = [], []
    rng = np.random.default_rng(1)
    duraciones = ["ONE_DAY", "LESS_THAN_ONE_WEEK", "ONE_TO_THREE_MONTHS", "MORE_THAN_ONE_YEAR"]
    for i in range(120):
        c, e = caso_scin(1000 + i, {"Eczema": 0.6, "Urticaria": 0.4},
                         duracion=duraciones[i % 4], imagenes=int(rng.integers(1, 4)))
        casos.append(c)
        etiquetas.append(e)
    especiales = [
        caso_scin(1, {"Herpes Zoster": 0.7, "Eczema": 0.3}),                     # alarma por condición
        caso_scin(2, {"Eczema": 1.0}, fiebre="YES"),                              # alarma por síntoma
        caso_scin(3, {"SCC/SCCIS": 0.8, "Actinic Keratosis": 0.2}),               # tumoral
        caso_scin(4, {"Eczema": 1.0}, calidad=NO_EVALUABLE),                      # no evaluable
        caso_scin(5, {"Alopecia Areata": 0.7, "Eczema": 0.3}),                    # peso válido < 0,5
        caso_scin(6, {"Eczema": 1.0}, duracion=None, sin_sintomas=None),          # revisión manual
        caso_scin(7, {"Eczema": 1.0}, duracion="UNKNOWN", sin_sintomas="YES"),    # rutinario
    ]
    for c, e in especiales:
        casos.append(c)
        etiquetas.append(e)
    pd.DataFrame(casos).to_csv(tmp_path / "scin_cases.csv", index=False)
    pd.DataFrame(etiquetas).to_csv(tmp_path / "scin_labels.csv", index=False)
    return tmp_path


@pytest.fixture
def directorio_pad(tmp_path):
    carpeta = tmp_path / "pad"
    carpeta.mkdir()
    filas, img = [], 0
    codigos = list(A.PAD_A_HOJA) + ["XYZ"]
    for paciente in range(140):
        codigo = codigos[paciente % len(codigos)]
        for _ in range(1 + paciente % 3):
            filas.append({"patient_id": f"PAT_{paciente}", "img_id": f"PAT_{paciente}_{img}.png",
                          "diagnostic": codigo, "biopsed": paciente % 2 == 0,
                          "fitspatrick": 1 + paciente % 6})
            img += 1
    pd.DataFrame(filas).to_csv(carpeta / "metadata.csv", index=False)
    return carpeta


def mapa_revisado(directorio_scin):
    mapa = F.extraer_mapa_scin(directorio_scin)
    mapa["revisado"] = 1
    return mapa


def test_sugerencias_del_mapa():
    assert F.sugerir_hoja("SK/ISK") == ("Tumoral", "q_seborreica", 0)
    assert F.sugerir_hoja("SCC/SCCIS") == ("Tumoral", "cec", 0)
    assert F.sugerir_hoja("Melanocytic Nevus")[1] == "nevo"
    assert F.sugerir_hoja("Epidermal nevus")[0] == "Excluir"  # no es melanocítico
    assert F.sugerir_hoja("Herpes Zoster") == ("Inflamatoria", "", 1)
    assert F.sugerir_hoja("Eczema") == ("Inflamatoria", "", 0)
    assert F.sugerir_hoja("Condición inventada")[0] == ""


def test_reglas_de_caso_inflamatorio():
    base = pd.Series({"condition_duration": "ONE_DAY", "other_symptoms_fever": None,
                      "other_symptoms_no_relevant_symptoms": "YES"})
    assert F.nivel_inflamatorio(base, alarma_por_condicion=True) == "Urgente"
    con_fiebre = base.copy()
    con_fiebre["other_symptoms_fever"] = "YES"
    assert F.nivel_inflamatorio(con_fiebre, False) == "Urgente"
    cronico = base.copy()
    cronico["condition_duration"] = "THREE_TO_TWELVE_MONTHS"
    assert F.nivel_inflamatorio(cronico, False) == "Prioritario"
    assert F.nivel_inflamatorio(base, False) == "Rutinario"
    desconocido = base.copy()
    desconocido["condition_duration"] = "UNKNOWN"
    assert F.nivel_inflamatorio(desconocido, False) == "Rutinario"
    vacio = pd.Series({"condition_duration": None, "other_symptoms_fever": None,
                       "other_symptoms_no_relevant_symptoms": None})
    assert F.nivel_inflamatorio(vacio, False) is None


def test_mapa_sin_revisar_se_rechaza(directorio_scin):
    mapa = F.extraer_mapa_scin(directorio_scin)
    with pytest.raises(ValueError, match="sin revisar"):
        F.validar_mapa(mapa)
    F.validar_mapa(mapa, permitir_sin_revisar=True)
    mapa.loc[0, ["rama", "hoja"]] = ["Tumoral", "hoja_que_no_existe"]
    with pytest.raises(ValueError, match="no existe"):
        F.validar_mapa(mapa, permitir_sin_revisar=True)


def test_armonizar_scin(directorio_scin):
    tabla, excluidos = F.armonizar_scin(directorio_scin, mapa_revisado(directorio_scin))
    por_caso = tabla.drop_duplicates("group_key").set_index("group_key")
    assert por_caso.loc["scin/1", "hoja"] == "infl_urgente"
    assert por_caso.loc["scin/2", "hoja"] == "infl_urgente"
    assert por_caso.loc["scin/3", "hoja"] == "cec"
    assert por_caso.loc["scin/3", "p_q_actinica"] == pytest.approx(0.2)
    assert por_caso.loc["scin/7", "hoja"] == "infl_rutinario"
    for ausente in ("scin/4", "scin/5", "scin/6"):
        assert ausente not in por_caso.index
    assert excluidos["scin_no_evaluable"] == 1
    assert excluidos["scin_peso_valido_menor_0_5"] == 1
    assert excluidos["scin_revision_manual_sin_duracion_ni_sintomas"] == 1
    assert np.allclose(tabla[F.COLUMNAS_P].sum(axis=1), 1.0, atol=1e-3)
    assert (tabla["sample_id"] == tabla["image_path"]).all()  # clave de embeddings precalculados
    assert (tabla["peso_calidad"] == A.PESO_RETROSPECTIVA).all()


def test_alarma_con_peso_bajo_no_es_urgente(tmp_path):
    casos, etiquetas = zip(
        caso_scin(1, {"Eczema": 0.7, "Drug Rash": 0.3}),                  # alarma < 0,5
        caso_scin(2, {"Drug Rash": 0.5, "Eczema": 0.5}),                  # alarma = 0,5
        caso_scin(3, {"Eczema": 0.7, "Drug Rash": 0.3}, fiebre="YES"),    # síntoma de alarma
    )
    pd.DataFrame(casos).to_csv(tmp_path / "scin_cases.csv", index=False)
    pd.DataFrame(etiquetas).to_csv(tmp_path / "scin_labels.csv", index=False)
    tabla, _ = F.armonizar_scin(tmp_path, mapa_revisado(tmp_path))
    hojas = tabla.drop_duplicates("group_key").set_index("group_key")["hoja"]
    assert A.PESO_ALARMA_MINIMO == 0.5
    assert hojas["scin/1"] == "infl_rutinario"
    assert hojas["scin/2"] == "infl_urgente"
    assert hojas["scin/3"] == "infl_urgente"


def test_umbral_de_alarma_por_peso(directorio_scin, monkeypatch):
    monkeypatch.setattr(A, "PESO_ALARMA_MINIMO", 0.8)
    tabla, _ = F.armonizar_scin(directorio_scin, mapa_revisado(directorio_scin))
    hoja = tabla.drop_duplicates("group_key").set_index("group_key").loc["scin/1", "hoja"]
    assert hoja == "infl_rutinario"  # herpes zóster con 0,7 ya no alcanza el umbral


def test_armonizar_pad(directorio_pad):
    tabla, excluidos = F.armonizar_pad(directorio_pad)
    assert excluidos["pad_diagnostico_sin_hoja"] > 0
    assert set(tabla["hoja"]) == set(A.PAD_A_HOJA.values())
    assert set(tabla["peso_calidad"]) == {A.PESO_BIOPSIA, A.PESO_CONSENSO}
    assert tabla.loc[tabla["hoja"] == "cec", "nivel"].eq("Urgente").all()
    assert set(tabla["estrato_fitzpatrick"]) == {"I-II", "III-IV", "V-VI"}


def test_fase0_completa_sin_fuga(directorio_scin, directorio_pad, tmp_path):
    ruta_mapa = tmp_path / "mapa.csv"
    mapa_revisado(directorio_scin).to_csv(ruta_mapa, index=False)
    salida = tmp_path / "salida"
    m = F.ejecutar_fase0(directorio_scin, ruta_mapa, directorio_pad, salida)
    assert m.groupby("group_key")["particion"].nunique().max() == 1
    assert set(m["particion"]) == {"entrenamiento", "validacion", "prueba"}
    fraccion = m.drop_duplicates("group_key")["particion"].value_counts(normalize=True)
    assert fraccion["entrenamiento"] == pytest.approx(5 / 7, abs=0.08)
    reporte = (salida / "reporte_fase0.md").read_text(encoding="utf-8")
    assert "Exploratorio" not in reporte
    assert "Atajo de origen" in reporte  # las hojas tumorales vienen casi solo de PAD
    assert "SHA-256" in reporte
    repetido = F.ejecutar_fase0(directorio_scin, ruta_mapa, directorio_pad, tmp_path / "otra")
    assert (repetido["particion"].values == m["particion"].values).all()  # reproducible


def test_particion_falla_si_hay_fuga():
    m = pd.DataFrame({"group_key": ["a", "a"], "particion": ["entrenamiento", "prueba"]})
    with pytest.raises(AssertionError):
        F.verificar_sin_fuga(m)


def test_arbol_y_clasificador_plano_coinciden():
    from dermatriage.config import PAD_TO_RISK

    for codigo, hoja in A.PAD_A_HOJA.items():
        assert A.NIVEL_A_RIESGO[A.HOJAS[hoja][2]] == PAD_TO_RISK[codigo], codigo
