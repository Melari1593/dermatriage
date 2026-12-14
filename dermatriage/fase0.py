"""Fase 0 del protocolo del árbol de triaje: armonización de PAD-UFES-20 + SCIN.

Pasos:
1. `extraer_mapa_scin`: borrador de la tabla etiqueta SCIN -> rama/hoja, con sugerencias.
   Dos médicos la revisan y marcan revisado=1.
2. `ejecutar_fase0`: aplica el mapa, construye etiquetas suaves, pesos de calidad,
   estratos de color y particiones por paciente/caso. Escribe manifiesto y reporte.

No necesita scikit-learn: la partición es estratificada por grupos y usa solo numpy.
Las decisiones clínicas están en arbol.py.
"""
from __future__ import annotations

import ast
import hashlib
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from . import arbol as A

COLUMNAS_MAPA = [
    "etiqueta_scin",
    "casos_que_la_mencionan",
    "peso_total",
    "rama",
    "hoja",
    "alarma",
    "revisado",
    "revisor_1",
    "revisor_2",
    "nota",
]
RAMAS_VALIDAS = {"Tumoral", "Inflamatoria", "Excluir", ""}
COLUMNAS_P = [f"p_{h}" for h in A.HOJAS]
COLUMNAS_MANIFIESTO = [
    "sample_id",
    "source",
    "image_path",
    "group_key",
    "etiqueta_original",
    "hoja",
    "rama",
    "nivel",
    "risk",
    *COLUMNAS_P,
    "p_urgente",
    "peso_calidad",
    "fitzpatrick",
    "estrato_fitzpatrick",
    "monk",
    "estrato_monk",
    "particion",
]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _texto(valor) -> str:
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return ""
    return str(valor).strip()


def _es_si(valor) -> bool:
    return _texto(valor).upper() in {"YES", "TRUE", "1"}


def _dict_ponderado(texto) -> dict[str, float]:
    if isinstance(texto, dict):
        return {str(k): float(v) for k, v in texto.items()}
    try:
        valor = ast.literal_eval(_texto(texto))
    except (ValueError, SyntaxError):
        return {}
    return {str(k): float(v) for k, v in valor.items()} if isinstance(valor, dict) else {}


def _entero(valor) -> int | None:
    digitos = re.findall(r"\d+", _texto(valor))
    return int(digitos[0]) if digitos else None


def estrato_fitzpatrick(f: int | None) -> str:
    if f is None or not 1 <= f <= 6:
        return "sin_dato"
    return "I-II" if f <= 2 else ("III-IV" if f <= 4 else "V-VI")


def estrato_monk(m: int | None) -> str:
    if m is None or not 1 <= m <= 10:
        return "sin_dato"
    return "1-3" if m <= 3 else ("4-6" if m <= 6 else "7-10")


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_scin(directorio: Path) -> pd.DataFrame:
    directorio = Path(directorio)
    casos = pd.read_csv(directorio / "scin_cases.csv", dtype={"case_id": str})
    etiquetas = pd.read_csv(directorio / "scin_labels.csv", dtype={"case_id": str})
    return casos.merge(etiquetas, on="case_id", how="inner", validate="one_to_one")


# ---------------------------------------------------------------------------
# Paso 1: mapa de etiquetas de SCIN
# ---------------------------------------------------------------------------
def sugerir_hoja(etiqueta: str) -> tuple[str, str, int]:
    """Sugerencia automática (rama, hoja, alarma). Rama vacía = revisión manual."""
    texto = etiqueta.strip().lower()
    for patron, rama, hoja, alarma in A.REGLAS_SCIN:
        if re.search(patron, texto):
            return rama, hoja, alarma
    return "", "", 0


def extraer_mapa_scin(directorio_scin: Path) -> pd.DataFrame:
    datos = leer_scin(directorio_scin)
    casos, pesos = Counter(), Counter()
    for texto in datos["weighted_skin_condition_label"]:
        for etiqueta, peso in _dict_ponderado(texto).items():
            casos[etiqueta] += 1
            pesos[etiqueta] += peso
    filas = []
    for etiqueta in casos:
        rama, hoja, alarma = sugerir_hoja(etiqueta)
        filas.append(
            {
                "etiqueta_scin": etiqueta,
                "casos_que_la_mencionan": casos[etiqueta],
                "peso_total": round(pesos[etiqueta], 2),
                "rama": rama,
                "hoja": hoja,
                "alarma": alarma,
                "revisado": 0,
                "revisor_1": "",
                "revisor_2": "",
                "nota": "sugerencia automática" if rama else "sin sugerencia: revisar",
            }
        )
    mapa = pd.DataFrame(filas, columns=COLUMNAS_MAPA)
    mapa = mapa.sort_values(["peso_total", "etiqueta_scin"], ascending=[False, True])
    return mapa.reset_index(drop=True)


def validar_mapa(mapa: pd.DataFrame, permitir_sin_revisar: bool = False) -> pd.DataFrame:
    faltan = set(COLUMNAS_MAPA) - set(mapa.columns)
    if faltan:
        raise ValueError(f"Al mapa le faltan columnas: {sorted(faltan)}")
    mapa = mapa.copy()
    for col in ("rama", "hoja", "nota", "revisor_1", "revisor_2"):
        mapa[col] = mapa[col].map(_texto)
    mapa["alarma"] = mapa["alarma"].map(lambda v: _entero(v) or 0)
    mapa["revisado"] = mapa["revisado"].map(lambda v: _entero(v) or 0)
    errores = []
    for fila in mapa.itertuples():
        if fila.rama not in RAMAS_VALIDAS:
            errores.append(f"{fila.etiqueta_scin}: rama '{fila.rama}' no válida")
        if fila.rama == "Tumoral" and fila.hoja not in A.HOJAS_TUMORALES:
            errores.append(f"{fila.etiqueta_scin}: hoja tumoral '{fila.hoja}' no existe")
        if fila.rama != "Tumoral" and fila.hoja:
            errores.append(f"{fila.etiqueta_scin}: solo la rama Tumoral lleva hoja")
    if mapa["etiqueta_scin"].duplicated().any():
        errores.append("Hay etiquetas repetidas en el mapa")
    if errores:
        raise ValueError("Mapa inválido:\n" + "\n".join(errores[:20]))
    sin_revisar = int((mapa["revisado"] != 1).sum())
    if sin_revisar and not permitir_sin_revisar:
        raise ValueError(
            f"{sin_revisar} etiquetas sin revisar. El protocolo exige la revisión de dos médicos. "
            "Usa --permitir-sin-revisar solo para un análisis exploratorio."
        )
    return mapa


# ---------------------------------------------------------------------------
# Paso 2: armonización
# ---------------------------------------------------------------------------
def nivel_inflamatorio(caso: pd.Series, alarma_por_condicion: bool) -> str | None:
    """Reglas de caso de la rama inflamatoria. None = revisión manual."""
    alarma_sintoma = any(_es_si(caso.get(c)) for c in A.SINTOMAS_ALARMA)
    if alarma_por_condicion or alarma_sintoma:
        return "Urgente"
    duracion = _texto(caso.get("condition_duration")).upper()
    if duracion in A.DURACIONES_CRONICAS:
        return "Prioritario"
    if duracion in A.DURACIONES_AGUDAS:
        return "Rutinario"
    # Duración UNKNOWN o vacía: Rutinario, salvo que el bloque de síntomas esté sin responder.
    prefijo = A.SINTOMAS_SIN_RESPUESTA_COLUMNAS_PREFIJO
    columnas = [c for c in caso.index if str(c).startswith(prefijo)]
    sintomas_respondidos = any(_es_si(caso.get(c)) for c in columnas)
    return "Rutinario" if sintomas_respondidos else None


def _fitzpatrick_scin(caso: pd.Series) -> int | None:
    votos = [_entero(caso.get(f"dermatologist_fitzpatrick_skin_type_label_{i}")) for i in (1, 2, 3)]
    votos = [v for v in votos if v and 1 <= v <= 6]
    if votos:
        conteo = Counter(votos).most_common()
        mejores = [v for v, n in conteo if n == conteo[0][1]]
        return int(round(float(np.median(mejores))))
    return _entero(caso.get("fitzpatrick_skin_type"))  # autorreporte como respaldo


def armonizar_scin(directorio_scin: Path, mapa: pd.DataFrame) -> tuple[pd.DataFrame, Counter]:
    datos = leer_scin(directorio_scin)
    por_etiqueta = mapa.set_index("etiqueta_scin")
    filas, excluidos = [], Counter()
    for _, caso in datos.iterrows():
        calidad = [
            _texto(caso.get(f"dermatologist_gradable_for_skin_condition_{i}")) for i in (1, 2, 3)
        ]
        if A.SCIN_EVALUABLE not in calidad:
            motivo = "scin_sin_patologia_visible" if A.SCIN_SIN_PATOLOGIA in calidad else "scin_no_evaluable"
            excluidos[motivo] += 1
            continue
        diferencial = _dict_ponderado(caso["weighted_skin_condition_label"])
        if not diferencial:
            excluidos["scin_sin_diferencial"] += 1
            continue
        masa = dict.fromkeys(A.HOJAS, 0.0)
        masa_inflamatoria, masa_alarma = 0.0, 0.0
        for etiqueta, peso in diferencial.items():
            if etiqueta not in por_etiqueta.index:
                continue
            entrada = por_etiqueta.loc[etiqueta]
            if entrada["rama"] == "Tumoral":
                masa[entrada["hoja"]] += peso
            elif entrada["rama"] == "Inflamatoria":
                masa_inflamatoria += peso
                if entrada["alarma"]:
                    masa_alarma += peso
        total = sum(masa.values()) + masa_inflamatoria
        if total < A.PESO_VALIDO_MINIMO:
            excluidos["scin_peso_valido_menor_0_5"] += 1
            continue
        if masa_inflamatoria > 0:
            alarma = masa_alarma > 0 and masa_alarma >= A.PESO_ALARMA_MINIMO
            nivel = nivel_inflamatorio(caso, alarma)
            if nivel is None:
                excluidos["scin_revision_manual_sin_duracion_ni_sintomas"] += 1
                continue
            masa[f"infl_{nivel.lower()}"] += masa_inflamatoria
        probs = {h: m / total for h, m in masa.items()}
        hoja = max(probs, key=probs.get)
        _, rama, nivel_hoja = A.HOJAS[hoja]
        fitz = _fitzpatrick_scin(caso)
        monk = _entero(caso.get("monk_skin_tone_label_us"))
        rutas = [_texto(caso.get(f"image_{i}_path")) for i in (1, 2, 3)]
        for ruta in [r for r in rutas if r]:
            filas.append(
                {
                    "sample_id": ruta,  # igual a la clave de los embeddings precalculados
                    "source": "scin",
                    "image_path": ruta,
                    "group_key": f"scin/{caso['case_id']}",
                    "etiqueta_original": "; ".join(f"{k}:{v:.2f}" for k, v in diferencial.items()),
                    "hoja": hoja,
                    "rama": rama,
                    "nivel": nivel_hoja,
                    "risk": A.NIVEL_A_RIESGO[nivel_hoja],
                    **{f"p_{h}": round(p, 4) for h, p in probs.items()},
                    "p_urgente": round(
                        sum(p for h, p in probs.items() if A.HOJAS[h][2] == "Urgente"), 4
                    ),
                    "peso_calidad": A.PESO_RETROSPECTIVA,
                    "fitzpatrick": fitz,
                    "estrato_fitzpatrick": estrato_fitzpatrick(fitz),
                    "monk": monk,
                    "estrato_monk": estrato_monk(monk),
                }
            )
    return pd.DataFrame(filas), excluidos


def armonizar_pad(directorio_pad: Path) -> tuple[pd.DataFrame, Counter]:
    """`directorio_pad` contiene metadata.csv y, si existen, las imágenes .png."""
    directorio_pad = Path(directorio_pad)
    meta = pd.read_csv(directorio_pad / "metadata.csv")
    imagenes = {p.name: str(p) for p in directorio_pad.rglob("*.png")}
    filas, excluidos = [], Counter()
    for r in meta.itertuples():
        codigo = _texto(r.diagnostic).upper()
        hoja = A.PAD_A_HOJA.get(codigo)
        if hoja is None:
            excluidos["pad_diagnostico_sin_hoja"] += 1
            continue
        _, rama, nivel = A.HOJAS[hoja]
        fitz = _entero(getattr(r, "fitspatrick", None))  # el dataset escribe "fitspatrick"
        biopsia = _es_si(getattr(r, "biopsed", ""))
        filas.append(
            {
                "sample_id": f"pad/{r.img_id}",
                "source": "pad_ufes_20",
                "image_path": imagenes.get(str(r.img_id), ""),
                "group_key": f"pad/{r.patient_id}",
                "etiqueta_original": codigo,
                "hoja": hoja,
                "rama": rama,
                "nivel": nivel,
                "risk": A.NIVEL_A_RIESGO[nivel],
                **{f"p_{h}": 1.0 if h == hoja else 0.0 for h in A.HOJAS},
                "p_urgente": 1.0 if nivel == "Urgente" else 0.0,
                "peso_calidad": A.PESO_BIOPSIA if biopsia else A.PESO_CONSENSO,
                "fitzpatrick": fitz,
                "estrato_fitzpatrick": estrato_fitzpatrick(fitz),
                "monk": None,
                "estrato_monk": "sin_dato",
            }
        )
    return pd.DataFrame(filas), excluidos


# ---------------------------------------------------------------------------
# Particiones por paciente/caso
# ---------------------------------------------------------------------------
def particionar(manifiesto: pd.DataFrame, semilla: int = A.SEMILLA) -> pd.Series:
    """Asigna cada grupo (paciente o caso) a una sola partición.

    Estrato del grupo = fuente + hoja más frecuente del grupo. Dentro de cada estrato,
    los grupos se barajan con la semilla y se cortan por imágenes acumuladas.
    """
    rng = np.random.default_rng(semilla)
    grupos = (
        manifiesto.groupby("group_key")
        .agg(
            n=("sample_id", "size"),
            hoja=("hoja", lambda s: s.mode().iloc[0]),
            fuente=("source", "first"),
        )
        .reset_index()
    )
    nombres = list(A.PROPORCION_PARTICIONES)
    cortes = np.cumsum(list(A.PROPORCION_PARTICIONES.values()))[:-1]
    asignacion: dict[str, str] = {}
    for _, estrato in sorted(grupos.groupby(["fuente", "hoja"]), key=lambda kv: kv[0]):
        orden = estrato.sort_values("group_key")
        orden = orden.iloc[rng.permutation(len(orden))]
        centro = (orden["n"].cumsum() - orden["n"] / 2) / orden["n"].sum()
        for clave, fraccion in zip(orden["group_key"], centro):
            asignacion[clave] = nombres[int(np.searchsorted(cortes, fraccion, side="right"))]
    return manifiesto["group_key"].map(asignacion)


def verificar_sin_fuga(manifiesto: pd.DataFrame) -> None:
    por_grupo = manifiesto.groupby("group_key")["particion"].nunique()
    fugas = por_grupo[por_grupo > 1]
    if len(fugas):
        raise AssertionError(f"{len(fugas)} pacientes/casos aparecen en más de una partición")


# ---------------------------------------------------------------------------
# Reporte
# ---------------------------------------------------------------------------
def _tabla(df: pd.DataFrame, columna: str) -> str:
    t = pd.crosstab(df["hoja"], df[columna], margins=True, margins_name="total")
    orden = [h for h in A.HOJAS if h in t.index] + ["total"]
    t = t.loc[orden]
    cabecera = "| hoja | " + " | ".join(map(str, t.columns)) + " |"
    separador = "|" + "---|" * (len(t.columns) + 1)
    filas = ["| " + str(i) + " | " + " | ".join(str(v) for v in fila) + " |" for i, fila in t.iterrows()]
    return "\n".join([cabecera, separador, *filas])


def alertas(manifiesto: pd.DataFrame, pad_incluido: bool) -> list[str]:
    salida = []
    for hoja in A.HOJAS:
        sub = manifiesto[manifiesto["hoja"] == hoja]
        n_prueba = int((sub["particion"] == "prueba").sum())
        if len(sub) < A.MINIMO_TOTAL:
            salida.append(f"Hoja {hoja}: {len(sub)} imágenes en total (mínimo {A.MINIMO_TOTAL}).")
        elif n_prueba < A.MINIMO_PRUEBA:
            salida.append(f"Hoja {hoja}: {n_prueba} imágenes de prueba (mínimo {A.MINIMO_PRUEBA}).")
        if hoja in A.HOJAS_TUMORALES and len(sub) and pad_incluido:
            fraccion = float((sub["source"] == "scin").mean())
            if fraccion < A.FRACCION_SCIN_MINIMA:
                salida.append(
                    f"Atajo de origen: la hoja {hoja} tiene {fraccion:.0%} de imágenes SCIN. "
                    "El modelo puede aprender el origen en vez de la lesión."
                )
    if not pad_incluido:
        salida.append("PAD-UFES-20 no está incluido: las hojas tumorales casi no tienen casos.")
    return salida


def escribir_reporte(manifiesto, excluidos, procedencia, pad_incluido, mapa_revisado) -> str:
    lineas = [
        "# Reporte de fase 0: armonización PAD-UFES-20 + SCIN",
        "",
        "Generado por `python -m dermatriage.cli fase0`. "
        "Protocolo: árbol de triaje interpretable (aprobado 2026-10-29).",
        "",
    ]
    if not mapa_revisado:
        lineas += [
            "> **Exploratorio.** El mapa de etiquetas no tiene la revisión de dos médicos.",
            "> No uses este manifiesto para entrenar.",
            "",
        ]
    lineas += [
        "## Totales",
        "",
        f"- Imágenes: {len(manifiesto)}",
        f"- Pacientes/casos: {manifiesto['group_key'].nunique()}",
    ]
    for fuente, sub in manifiesto.groupby("source"):
        lineas.append(f"- {fuente}: {len(sub)} imágenes, {sub['group_key'].nunique()} grupos")
    if pad_incluido:
        pad = manifiesto[manifiesto["source"] == "pad_ufes_20"]
        esperado = A.PAD_ESPERADO
        if len(pad) != esperado["imagenes"] or pad["group_key"].nunique() != esperado["pacientes"]:
            lineas.append(
                f"- Aviso: PAD-UFES-20 publicado tiene {esperado['imagenes']} imágenes y "
                f"{esperado['pacientes']} pacientes."
            )
    lineas += ["", "## Exclusiones", ""]
    lineas += [f"- {k}: {v}" for k, v in sorted(excluidos.items())] or ["- ninguna"]
    for titulo, col in [
        ("Hoja × fuente", "source"),
        ("Hoja × partición", "particion"),
        ("Hoja × Fitzpatrick", "estrato_fitzpatrick"),
        ("Hoja × Monk", "estrato_monk"),
    ]:
        lineas += ["", f"## {titulo}", "", _tabla(manifiesto, col)]
    lineas += ["", "## Alertas", ""]
    lineas += [f"- {a}" for a in alertas(manifiesto, pad_incluido)] or ["- ninguna"]
    lineas += ["", "## Procedencia (SHA-256)", ""]
    lineas += [f"- `{nombre}`: `{huella}`" for nombre, huella in procedencia.items()]
    return "\n".join(lineas) + "\n"


# ---------------------------------------------------------------------------
# Orquestación
# ---------------------------------------------------------------------------
def ejecutar_fase0(
    directorio_scin: Path | None,
    ruta_mapa: Path | None,
    directorio_pad: Path | None,
    salida: Path,
    permitir_sin_revisar: bool = False,
    semilla: int = A.SEMILLA,
) -> pd.DataFrame:
    if directorio_scin is None and directorio_pad is None:
        raise ValueError("Indica al menos SCIN o PAD-UFES-20")
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    partes, excluidos, procedencia = [], Counter(), {}
    mapa_revisado = True
    if directorio_scin is not None:
        if ruta_mapa is None:
            raise ValueError("SCIN necesita el mapa de etiquetas (--mapa)")
        mapa = validar_mapa(pd.read_csv(ruta_mapa, keep_default_na=False), permitir_sin_revisar)
        mapa_revisado = bool((mapa["revisado"] == 1).all())
        scin, exc = armonizar_scin(directorio_scin, mapa)
        partes.append(scin)
        excluidos += exc
        for nombre in ("scin_cases.csv", "scin_labels.csv"):
            procedencia[nombre] = sha256(Path(directorio_scin) / nombre)
        procedencia[Path(ruta_mapa).name] = sha256(Path(ruta_mapa))
    if directorio_pad is not None:
        pad, exc = armonizar_pad(directorio_pad)
        partes.append(pad)
        excluidos += exc
        procedencia["metadata.csv (PAD-UFES-20)"] = sha256(Path(directorio_pad) / "metadata.csv")
    manifiesto = pd.concat([p for p in partes if len(p)], ignore_index=True)
    manifiesto["particion"] = particionar(manifiesto, semilla)
    verificar_sin_fuga(manifiesto)
    manifiesto = manifiesto[COLUMNAS_MANIFIESTO]
    manifiesto.to_csv(salida / "manifiesto_fase0.csv", index=False)
    reporte = escribir_reporte(
        manifiesto, excluidos, procedencia, directorio_pad is not None, mapa_revisado
    )
    (salida / "reporte_fase0.md").write_text(reporte, encoding="utf-8")
    return manifiesto
