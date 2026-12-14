# Guía para revisar el mapa de etiquetas SCIN

Archivo: `mapa_etiquetas_scin_sugerido.csv` (370 etiquetas, ordenadas por peso total en SCIN).
Protocolo: árbol de triaje interpretable, aprobado el 2026-10-29.

## Pasos

1. Haz una copia por revisor. No edites el archivo sugerido.
2. Para cada fila, revisa `rama`:
   - `Tumoral`: escribe la hoja en `hoja` (melanoma, cec, cbc, q_actinica, nevo, q_seborreica).
     Usa solo coincidencias exactas. Si la lesión no coincide con una hoja, usa `Excluir`.
   - `Inflamatoria`: deja `hoja` vacía. El nivel sale de las reglas de caso.
   - `Excluir`: fuera del alcance de la versión 1.
3. Pon `alarma=1` solo en condiciones de la lista de alarma del protocolo
   (celulitis, erisipela, herpes zóster, eccema herpético, erupción por medicamentos,
   vasculitis, urticaria con angioedema).
4. Escribe tu nombre en `revisor_1` o `revisor_2`. Escribe el motivo de cada cambio en `nota`.
5. Comparen las dos copias. Resuelvan los desacuerdos por consenso y anótenlos en `nota`.
6. En la versión final, pon `revisado=1` en cada fila y guárdala como `mapa_etiquetas_scin_revisado.csv`.

El comando `fase0` se niega a correr si una fila tiene `revisado` distinto de 1.

## Etiquetas sin sugerencia

141 etiquetas no tienen sugerencia (rama vacía). Suman el 3,7 % del peso.
Estas 15 pesan más:

| Etiqueta | Casos | Peso total |
|---|---|---|
| Confluent and reticulate papillomatosis | 8 | 5.66 |
| Livedo reticularis | 10 | 4.91 |
| Porokeratosis | 13 | 3.73 |
| O/E - petechiae on skin | 7 | 3.66 |
| Milia | 11 | 3.57 |
| Geographic tongue | 8 | 3.37 |
| Acanthosis nigricans | 5 | 2.54 |
| Ichthyosis | 6 | 2.38 |
| Traumatic petechiae | 7 | 2.37 |
| Amyloidosis of skin | 9 | 2.26 |
| O/E - petechiae present | 3 | 2.17 |
| Idiopathic guttate hypomelanosis | 2 | 2.0 |
| Venous Stasis Ulcer | 2 | 2.0 |
| Keratoderma | 6 | 1.89 |
| Perforating dermatosis | 7 | 1.84 |

## Puntos para mirar con cuidado

- `Atypical Nevus` está sugerido como `nevo`. Decide si un nevo atípico va en esa hoja.
- `Epidermal nevus`, `Vascular nevus of skin` y `Nevus anemicus` están en `Excluir`: no son melanocíticos.
- `Skin cancer`, `Kaposi's sarcoma of skin` y `Cutaneous T Cell Lymphoma` están en `Excluir`: no tienen hoja.
- `O/E - petechiae` y `Purpura`: decide si alguna va a la lista de alarma.
