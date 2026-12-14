"""Árbol de triaje interpretable: decisiones clínicas de la fase 0.

Fuente: «Protocolo DermaTriage: árbol de triaje interpretable», aprobado por la
Dra. Karla el 2026-10-29. Las decisiones clínicas viven aquí, en un solo lugar.
Cambia este archivo para cambiar el árbol. No cambies el código de fase0.py.

Los nombres y valores de columnas de SCIN están verificados contra los CSV
oficiales (gs://dx-scin-public-data/dataset/, descargados el 2026-12-14).
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Hojas del árbol. Clave corta -> (nombre clínico, rama, nivel de triaje).
# El orden es fijo: define el orden de las columnas p_<hoja>.
# ---------------------------------------------------------------------------
HOJAS: dict[str, tuple[str, str, str]] = {
    "melanoma": ("Melanoma", "Tumoral", "Urgente"),
    "cec": ("Carcinoma escamocelular (CEC)", "Tumoral", "Urgente"),
    "cbc": ("Carcinoma basocelular (CBC)", "Tumoral", "Prioritario"),
    "q_actinica": ("Queratosis actínica", "Tumoral", "Prioritario"),
    "nevo": ("Nevo", "Tumoral", "Rutinario"),
    "q_seborreica": ("Queratosis seborreica", "Tumoral", "Rutinario"),
    "infl_urgente": ("Inflamatoria · Urgente", "Inflamatoria", "Urgente"),
    "infl_prioritario": ("Inflamatoria · Prioritario", "Inflamatoria", "Prioritario"),
    "infl_rutinario": ("Inflamatoria · Rutinario", "Inflamatoria", "Rutinario"),
}
HOJAS_TUMORALES = [k for k, (_, rama, _) in HOJAS.items() if rama == "Tumoral"]
NIVELES = ["Urgente", "Prioritario", "Rutinario"]

# Puente con el clasificador plano actual (bajo/medio/alto).
# PENDIENTE DE DECISIÓN: con este puente, CEC pasa a "alto" (Urgente).
# En config.PAD_TO_RISK (decisión del 2026-09-11), SCC es "medio".
NIVEL_A_RIESGO = {"Urgente": "alto", "Prioritario": "medio", "Rutinario": "bajo"}

# PAD-UFES-20: código de la columna `diagnostic` -> hoja.
PAD_A_HOJA = {
    "MEL": "melanoma",
    "SCC": "cec",  # PAD-UFES-20 incluye la enfermedad de Bowen en SCC.
    "BCC": "cbc",
    "ACK": "q_actinica",
    "NEV": "nevo",
    "SEK": "q_seborreica",
}

# Peso de calidad de la etiqueta: biopsia > consenso > retrospectiva.
PESO_BIOPSIA = 1.0
PESO_CONSENSO = 0.8
PESO_RETROSPECTIVA = 0.6

# Etiqueta suave de SCIN: fracción mínima del diferencial que cae en hojas válidas.
PESO_VALIDO_MINIMO = 0.5

# Calidad de imagen en SCIN. Valores reales de dermatologist_gradable_for_skin_condition_N.
# N es el dermatólogo (1 a 3), no la imagen.
SCIN_EVALUABLE = "DEFAULT_YES_IMAGE_QUALITY_SUFFICIENT"
SCIN_SIN_PATOLOGIA = "YES_IMAGE_QUALITY_SUFFICIENT_NO_DISCERNIBLE_PATHOLOGY"

# Reglas de caso de la rama inflamatoria (propuesta del protocolo; la valida la Dra. Karla).
# En SCIN estas columnas valen "YES" o están vacías.
SINTOMAS_ALARMA = [
    "other_symptoms_fever",
    "other_symptoms_chills",
    "other_symptoms_mouth_sores",
    "other_symptoms_shortness_of_breath",
]
# Duración de 1 mes o más = evolución crónica -> Prioritario.
DURACIONES_CRONICAS = {
    "ONE_TO_THREE_MONTHS",
    "THREE_TO_TWELVE_MONTHS",
    "MORE_THAN_ONE_YEAR",
    "MORE_THAN_FIVE_YEARS",
    "SINCE_CHILDHOOD",
}
DURACIONES_AGUDAS = {"ONE_DAY", "LESS_THAN_ONE_WEEK", "ONE_TO_FOUR_WEEKS"}
# Duración menor de 1 mes, UNKNOWN o vacía -> Rutinario.
# Excepción del protocolo: duración UNKNOWN o vacía Y bloque de síntomas sin responder
# (ninguna columna other_symptoms_* marcada) -> revisión manual; el caso no entra.
SINTOMAS_SIN_RESPUESTA_COLUMNAS_PREFIJO = "other_symptoms_"

# Peso mínimo de una condición de alarma en el diferencial para marcar el caso como Urgente.
# 0.0 = cualquier mención (conservador). Con SCIN real, 256 de 549 casos urgentes entran
# solo por una condición de alarma con peso menor de 0,5.
# PENDIENTE DE DECISIÓN clínica: 0.5 exigiría que la alarma sea el diagnóstico principal.
PESO_ALARMA_MINIMO = 0.0

# Sugerencias automáticas para el mapa de etiquetas de SCIN.
# (patrón, rama, hoja, alarma). La primera regla que coincide gana.
# Sin coincidencia = rama vacía: revisión manual obligatoria.
# Las sugerencias NO reemplazan la revisión de dos médicos.
REGLAS_SCIN: list[tuple[str, str, str, int]] = [
    # Antes de la rama tumoral: lesiones que se parecen por nombre pero no tienen hoja.
    # El protocolo prohíbe reasignarlas a la hoja más parecida.
    (r"epidermal nev|vascular nev|nevus anemicus|sebaceous nev|kaposi|lymphoma|"
     r"^skin cancer$|remove from labeling", "Excluir", "", 0),
    # Rama tumoral: solo coincidencias exactas con una hoja.
    (r"\bmelanoma\b", "Tumoral", "melanoma", 0),
    (r"\bscc\b|sccis|squamous cell|bowen|keratoacanthoma", "Tumoral", "cec", 0),
    (r"\bbcc\b|basal cell", "Tumoral", "cbc", 0),
    (r"actinic keratosis|solar keratosis", "Tumoral", "q_actinica", 0),
    (r"seborrh?eic keratosis|^sk/isk$|\bisk\b", "Tumoral", "q_seborreica", 0),
    (r"melanocytic nev|atypical nev|dysplastic nev|congenital nev|\bmole\b", "Tumoral", "nevo", 0),
    # Rama inflamatoria con alarma por la condición misma (lista del protocolo).
    (r"cellulitis|erysipelas", "Inflamatoria", "", 1),
    (r"herpes zoster|shingles|eczema herpeticum", "Inflamatoria", "", 1),
    (r"drug (rash|eruption|reaction)|stevens|toxic epidermal|\bsjs\b|\bdress\b",
     "Inflamatoria", "", 1),
    (r"vasculitis|angioedema", "Inflamatoria", "", 1),
    # Exclusiones: fuera del alcance de la versión 1 o sin hoja que las represente.
    (r"alopecia|hair|nail|onycho|vitiligo|melasma|hyperpigment|hypopigment|pigmentation|"
     r"angioma|lipoma|dermatofibroma|cyst|keloid|scar|pyogenic granuloma|skin tag|"
     r"acrochordon|lentigo|inflicted|abrasion|scrape|ecchymos|bruise|laceration|wound|"
     r"burn|foreign body|tattoo|striae|normal skin|no (skin )?condition|^other\b",
     "Excluir", "", 0),
    # Rama inflamatoria general.
    (r"eczema|dermatitis|psoria|urticaria|hives|bite|folliculitis|tinea|impetigo|acne|"
     r"rosacea|scabies|pityriasis|lichen|prurigo|miliaria|molluscum|wart|verruca|"
     r"herpes simplex|candid|intertrigo|erythema|rash|eruption|purpura|abscess|furuncle|"
     r"infect|xerosis|pernio|sunburn|hypersensitivity|exanthem|keratosis pilaris|"
     r"granuloma annulare|lupus|syphilis|hidradenitis|pemphig|morphea|sarcoid|ecthyma|"
     r"paronychia|larva migrans|hand foot and mouth|chilblain|grover|sweet syndrome|pustule",
     "Inflamatoria", "", 0),
]

# Particiones: aprox. 72 / 14 / 14 por paciente (PAD) o por caso (SCIN).
SEMILLA = 2026
PROPORCION_PARTICIONES = {"entrenamiento": 5 / 7, "validacion": 1 / 7, "prueba": 1 / 7}

# Umbrales para marcar hojas con pocos casos en el reporte.
MINIMO_TOTAL = 100
MINIMO_PRUEBA = 30
# Una hoja tumoral con menos de esta fracción de SCIN tiene riesgo de atajo de origen.
FRACCION_SCIN_MINIMA = 0.10

# Tamaño publicado de PAD-UFES-20 (Pacheco et al., Data in Brief 2020).
PAD_ESPERADO = {"imagenes": 2298, "pacientes": 1373}
