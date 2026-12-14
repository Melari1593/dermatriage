# Reporte de fase 0: armonización PAD-UFES-20 + SCIN

Generado por `python -m dermatriage.cli fase0`. Protocolo: árbol de triaje interpretable (aprobado 2026-10-29).

> **Exploratorio.** El mapa de etiquetas no tiene la revisión de dos médicos.
> No uses este manifiesto para entrenar.

## Totales

- Imágenes: 5273
- Pacientes/casos: 2424
- scin: 5273 imágenes, 2424 grupos

## Exclusiones

- scin_no_evaluable: 1862
- scin_peso_valido_menor_0_5: 226
- scin_revision_manual_sin_duracion_ni_sintomas: 411
- scin_sin_diferencial: 48
- scin_sin_patologia_visible: 62

## Hoja × fuente

| hoja | scin | total |
|---|---|---|
| melanoma | 1 | 1 |
| cec | 34 | 34 |
| cbc | 13 | 13 |
| q_actinica | 14 | 14 |
| nevo | 10 | 10 |
| q_seborreica | 17 | 17 |
| infl_urgente | 1234 | 1234 |
| infl_prioritario | 824 | 824 |
| infl_rutinario | 3126 | 3126 |
| total | 5273 | 5273 |

## Hoja × partición

| hoja | entrenamiento | prueba | validacion | total |
|---|---|---|---|---|
| melanoma | 1 | 0 | 0 | 1 |
| cec | 23 | 5 | 6 | 34 |
| cbc | 9 | 1 | 3 | 13 |
| q_actinica | 10 | 2 | 2 | 14 |
| nevo | 7 | 0 | 3 | 10 |
| q_seborreica | 12 | 2 | 3 | 17 |
| infl_urgente | 880 | 176 | 178 | 1234 |
| infl_prioritario | 590 | 117 | 117 | 824 |
| infl_rutinario | 2232 | 447 | 447 | 3126 |
| total | 3764 | 750 | 759 | 5273 |

## Hoja × Fitzpatrick

| hoja | I-II | III-IV | V-VI | sin_dato | total |
|---|---|---|---|---|---|
| melanoma | 1 | 0 | 0 | 0 | 1 |
| cec | 23 | 11 | 0 | 0 | 34 |
| cbc | 10 | 3 | 0 | 0 | 13 |
| q_actinica | 9 | 4 | 0 | 1 | 14 |
| nevo | 7 | 3 | 0 | 0 | 10 |
| q_seborreica | 8 | 5 | 4 | 0 | 17 |
| infl_urgente | 560 | 598 | 57 | 19 | 1234 |
| infl_prioritario | 315 | 384 | 86 | 39 | 824 |
| infl_rutinario | 1481 | 1358 | 249 | 38 | 3126 |
| total | 2414 | 2366 | 396 | 97 | 5273 |

## Hoja × Monk

| hoja | 1-3 | 4-6 | 7-10 | sin_dato | total |
|---|---|---|---|---|---|
| melanoma | 1 | 0 | 0 | 0 | 1 |
| cec | 25 | 9 | 0 | 0 | 34 |
| cbc | 3 | 10 | 0 | 0 | 13 |
| q_actinica | 10 | 4 | 0 | 0 | 14 |
| nevo | 10 | 0 | 0 | 0 | 10 |
| q_seborreica | 8 | 9 | 0 | 0 | 17 |
| infl_urgente | 875 | 332 | 19 | 8 | 1234 |
| infl_prioritario | 558 | 233 | 29 | 4 | 824 |
| infl_rutinario | 2209 | 794 | 118 | 5 | 3126 |
| total | 3699 | 1391 | 166 | 17 | 5273 |

## Alertas

- Hoja melanoma: 1 imágenes en total (mínimo 100).
- Hoja cec: 34 imágenes en total (mínimo 100).
- Hoja cbc: 13 imágenes en total (mínimo 100).
- Hoja q_actinica: 14 imágenes en total (mínimo 100).
- Hoja nevo: 10 imágenes en total (mínimo 100).
- Hoja q_seborreica: 17 imágenes en total (mínimo 100).
- PAD-UFES-20 no está incluido: las hojas tumorales casi no tienen casos.

## Procedencia (SHA-256)

- `scin_cases.csv`: `7923ee9ba9775af413ca115c4587dc1bd32259d7936aa97fa80d88dd616ca3c3`
- `scin_labels.csv`: `616ad03c24c304f5f7ef01b4116e4d3274f1c71c9b19a0e3d5620698b081a9fe`
- `mapa_etiquetas_scin_sugerido.csv`: `62931fa3bd7d0eb9fc5a860677e06fad30cccc751c8e727ac180befb33588e39`
