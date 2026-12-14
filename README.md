# DermaTriage — modelo de clasificación de riesgo

Este paquete clasifica una foto de lesión de piel en riesgo **bajo**, **medio** o **alto**.
Usa embeddings de Derm Foundation (Google) y un clasificador ligero encima.
Los datos de entrenamiento son PAD-UFES-20 y SCIN.

> Es una herramienta de apoyo a la decisión. No reemplaza el juicio clínico.
> Una evaluación offline con datos públicos no equivale a validación clínica.

## Mapeo de riesgo (decisión de la Dra. Karla, 2026-09-11; SCC cambiado el 2026-12-14)

| Riesgo | Condiciones |
|--------|-------------|
| Alto   | MEL, SCC |
| Medio  | BCC, ACK |
| Bajo   | NEV, SEK |

El 2026-12-14 SCC pasó de "medio" a "alto", para coincidir con el árbol de triaje (CEC = Urgente).
Los documentos de `docs/specs` y `docs/plans` del 2026-09-11 conservan el mapeo original como registro.

El mapeo vive en `dermatriage/config.py`. Cambia ese archivo para cambiar el mapeo.

## Estructura

```
dermatriage/
  config.py       Mapeo de riesgo, objetivos y textos de recomendación
  harmonize.py    Fase 0: une PAD-UFES-20 y SCIN en manifest.csv
  embeddings.py   Imagen -> vector de 6144 valores (Derm Foundation)
  splits.py       train/val/test sin fuga entre pacientes
  train.py        Entrenamiento y umbral clínico para "alto"
  evaluate.py     Sensibilidad, errores críticos, subgrupos
  predict.py      Foto -> riesgo + recomendación
  serve.py        API HTTP (FastAPI) y servidor de la página web
  cli.py          Comandos: harmonize, embed, train
  static/         Página web: index.html, styles.css, app.js
integration/
  classifyLesion.js   Reemplaza la función simulada en DermaTriage.jsx
tests/
  test_pipeline.py    19 pruebas con datos sintéticos
```

## Requisitos

1. Python 3.10 o superior. Ejecuta `pip install -r requirements.txt`.
2. Acceso a Derm Foundation. El modelo es restringido.
   Acepta los términos en https://huggingface.co/google/derm-foundation.
   Define `HF_TOKEN` con tu token de Hugging Face.
3. PAD-UFES-20: descárgalo de https://data.mendeley.com/datasets/zr7vgbcyr2.
   La carpeta debe tener `metadata.csv` y las imágenes.
4. SCIN: descarga solo los CSV.
   ```
   gsutil cp gs://dx-scin-public-data/dataset/scin_cases.csv  data/scin/
   gsutil cp gs://dx-scin-public-data/dataset/scin_labels.csv data/scin/
   ```
   No necesitas las imágenes de SCIN. Google publica sus embeddings ya calculados.

## Uso

```bash
# 1. Une los datos y revisa el reporte.
python -m dermatriage.cli harmonize --pad data/pad_ufes_20 --scin data/scin --out artifacts

# 2. Calcula los embeddings. Usa los de SCIN precalculados y calcula los de PAD-UFES-20.
python -m dermatriage.cli embed --manifest artifacts/manifest.csv --out artifacts/embeddings.npz

# 3. Entrena y evalúa.
python -m dermatriage.cli train --manifest artifacts/manifest.csv \
    --embeddings artifacts/embeddings.npz --out artifacts

# 4. Levanta la API y la página web.
DERMA_MODEL_PATH=artifacts/model.joblib uvicorn dermatriage.serve:app --port 8000
# Abre http://localhost:8000

# 5. Ejecuta las pruebas.
pytest
```

Salidas de `train` en `artifacts/`: `model.joblib`, `report.json`,
`confusion_matrix.png`, `splits.csv`, `model_card.json`.

## Cómo decide el modelo

1. El clasificador calcula la probabilidad de cada nivel de riesgo.
2. Si la probabilidad de "alto" supera el umbral, el resultado es "alto".
3. Si no, gana "medio" o "bajo", según la probabilidad mayor.
4. El umbral se elige en validación. Es el más alto que logra sensibilidad ≥ 90 % en "alto".
5. Si el resultado no es "alto" y la confianza es menor de 50 %, la respuesta marca `requiere_revision`.

El umbral prioriza no perder melanomas. El costo es más falsos positivos.

## Página web

El mismo servidor FastAPI sirve la página en `/`. No necesitas otro servidor ni un paso de compilación.

1. La persona toma o elige una foto. En el celular se abre la cámara.
2. La página reduce la foto a 1600 px por lado y la envía a `POST /classify`.
3. La página muestra el nivel de riesgo, la recomendación y la probabilidad por nivel.
4. Si la confianza es baja, muestra un aviso para pedir segunda revisión.

La página funciona en celular y en computador, en modo claro y oscuro.
Tiene mensajes de error para formato no admitido, foto muy grande, foto ilegible,
modelo no disponible y falta de conexión.

Seguridad:
- El servidor no guarda la foto. Las respuestas de `/classify` llevan `Cache-Control: no-store`.
- Las cabeceras impiden cargar scripts de otros dominios y mostrar la página dentro de otra.
- Usa HTTPS al publicarla. Sin HTTPS, los navegadores móviles pueden bloquear la cámara.
- Un servidor con el modelo y TensorFlow necesita unos 2 GB de memoria. Es una estimación, no la medí.
- La página no tiene inicio de sesión. Si la publicas abierta, cualquiera puede usarla.
  Pon un control de acceso delante (por ejemplo, el de tu proveedor de alojamiento).

Si publicas la página en un dominio distinto al de la API, define `DERMA_CORS_ORIGINS`
y cambia la ruta `/classify` en `static/app.js` por la URL completa.

## Integración con DermaTriage.jsx

1. Copia `integration/classifyLesion.js` al proyecto.
2. Reemplaza la llamada a la función simulada por `await classifyLesion(photoFile)`.
3. Define `VITE_DERMA_API_URL` con la URL de la API.
4. Si la función lanza un error, pon el caso en la cola de reintento sin conexión.

El resultado trae `risk` (`low`, `medium`, `high`), `probabilities`, `confidence`,
`needsReview` y `referral`. Ajusta los nombres si el prototipo usa otros.

## Decisiones pendientes (de la Dra. Karla)

1. **Condiciones de SCIN.** SCIN tiene sobre todo enfermedades inflamatorias
   (eczema, psoriasis, urticaria...). Pocas coinciden con los 6 tipos de PAD-UFES-20.
   Por defecto, el pipeline descarta lo que no tiene equivalencia clara.
   Revisa `harmonize_report.json` (campo `sin_mapeo_top`).
   Si quieres usar esas condiciones como riesgo bajo, usa `--scin-benign-as-bajo "Eczema,Psoriasis"`.
   Esa es una decisión clínica. El pipeline no la toma por ti.
2. **Casos SCIN con varias etiquetas.** Gana el riesgo más alto del caso.
3. **Textos de recomendación** (`REFERRAL_TEXT` en `config.py`). Son valores iniciales.
4. **Objetivo de sensibilidad** (90 % en "alto") y **umbral de confianza** (50 %).
5. **Árbol de triaje interpretable.** La fase 0 ya está implementada (ver la sección siguiente).
   Las fases 1 a 4 (detectores de hallazgos, árbol, equidad, validación en Colombia) no.

## Fase 0 del árbol de triaje (protocolo aprobado el 2026-10-29)

Código: `dermatriage/arbol.py` (decisiones clínicas) y `dermatriage/fase0.py` (armonización).
No necesita TensorFlow ni scikit-learn.

```bash
# 1. Borrador del mapa etiqueta SCIN -> rama/hoja, con sugerencias automáticas
python -m dermatriage.cli fase0-mapa --scin data/scin --out docs/fase0/mapa_etiquetas_scin_sugerido.csv
# 2. Dos médicos revisan el mapa y ponen revisado=1 en cada fila
# 3. Manifiesto con hojas, etiquetas suaves, pesos de calidad, estratos de color y particiones
python -m dermatriage.cli fase0 --scin data/scin --mapa docs/fase0/mapa_etiquetas_scin_revisado.csv \
    --pad data/pad_ufes_20 --out artifacts/fase0
```

Qué hace:

- Asigna cada imagen a una de 9 hojas: 6 tumorales (de PAD-UFES-20 y de las pocas neoplasias de SCIN)
  y 3 inflamatorias (Urgente, Prioritario, Rutinario) por reglas de caso de SCIN.
- SCIN: etiqueta suave con el diferencial ponderado. Excluye el caso si menos de 0,5 del peso cae en hojas válidas.
- Reglas de caso inflamatorio: síntoma de alarma, o condición de alarma con 0,5 o más del diferencial -> Urgente;
  duración de 1 mes o más -> Prioritario; menor o UNKNOWN -> Rutinario;
  duración desconocida y bloque de síntomas sin responder -> revisión manual (no entra).
- Peso de calidad: biopsia 1,0 (PAD); consenso clínico 0,8 (PAD sin biopsia); retrospectivo 0,6 (SCIN).
- Estratos de color: Fitzpatrick (I-II, III-IV, V-VI) y Monk (1-3, 4-6, 7-10). ITA y matiz quedan para después.
- Particiones 5/7, 1/7, 1/7 por paciente (PAD) o caso (SCIN), estratificadas por fuente y hoja. Semilla fija.
- Reporte: conteos por hoja, fuente, partición y color; alertas de hojas pequeñas y de atajo de origen; SHA-256 de las entradas.
- Sin revisión médica del mapa, el comando se niega a correr (salvo `--permitir-sin-revisar`, que marca el reporte como exploratorio).

Resultado exploratorio con SCIN real (mapa sin revisar): `docs/fase0/reporte_exploratorio_scin.md`.
Guía para los dos revisores del mapa: `docs/fase0/REVISION_MAPA.md`.

Decisiones pendientes de la fase 0:

- ~~**Nivel del CEC.**~~ Resuelto el 2026-12-14: Urgente en el árbol y "alto" en el clasificador plano.
- ~~**Condición de alarma con poco peso.**~~ Resuelto el 2026-12-14: la condición de alarma necesita
  0,5 o más del diferencial (`PESO_ALARMA_MINIMO = 0.5`). Los síntomas de alarma siguen marcando Urgente solos.
- **Revisión manual.** 445 casos SCIN no tienen duración ni síntomas respondidos.
- **Mapa de etiquetas.** 141 de 370 etiquetas no tienen sugerencia (3,7 % del peso). Faltan dos revisores.
- **PAD-UFES-20.** No se probó con datos reales. Las hojas tumorales dependen casi solo de PAD.

## Qué NO está verificado

- **Interfaz de inferencia de Derm Foundation.** El modelo es restringido.
  No pude leer su ficha. La clase `DermFoundationEmbedder` sigue la documentación pública
  (tf.Example con `image/encoded` en PNG de 448 x 448; salida `embedding`).
  Si la primera ejecución falla en ese punto, el cambio es local a esa clase.
- **Nombres de etiquetas de SCIN.** Los confirmé con código público para las 10 condiciones más comunes.
  Los nombres de cáncer (melanoma, BCC, SCC...) deben coincidir con `SCIN_TO_RISK` en `config.py`.
  Revisa la lista de etiquetas sin mapear.
- **Estructura de carpetas de PAD-UFES-20.** El cargador busca los PNG de forma recursiva.
- **Ninguna ejecución del modelo con datos reales.** Las 19 pruebas del pipeline usan datos sintéticos.
  La fase 0 del árbol sí corrió con SCIN real (sin PAD-UFES-20); sus 10 pruebas usan datos sintéticos.
- **Página web con el modelo real.** Probé la página en un navegador móvil con un modelo sintético
  y un embedder falso. No la probé con Derm Foundation ni con fotos clínicas.

## Privacidad

- La API no guarda imágenes y no registra su contenido.
- No subas fotos de pacientes ni datos clínicos reales a este repositorio.
- Activa CORS solo para tu dominio: `DERMA_CORS_ORIGINS=https://tu-dominio`.
