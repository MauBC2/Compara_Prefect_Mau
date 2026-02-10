import os
import json
import time
import logging
import traceback
from datetime import datetime
from google import genai

# ================= CONFIG =================

ROOT_DIRECTORY = r"D:\EuroMotors\GeminiPDF\UltimoHilux"
SERVICE_ACCOUNT_FILE = r"D:\EuroMotors\GeminiPDF\ClaveCarlos.json"
SCHEMA_PATH = r"D:\EuroMotors\GeminiPDF\schemaExtraccionV2.json"

MODEL_NAME = "gemini-2.5-pro"
TIMEOUT_SECONDS = 180

MAX_RETRIES = 2
BACKOFF_SECONDS = 45

# ================= LOGGING =================

LOG_DIR = os.path.join(ROOT_DIRECTORY, "_logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(
    LOG_DIR,
    f"gemini_schema_extraction_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)

# ================= INIT GEMINI =================

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = SERVICE_ACCOUNT_FILE

client = genai.Client(
    vertexai=True,
    location="global"
)

# ================= LOAD SCHEMA =================

with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
    SCHEMA_JSON = json.load(f)


# PROMPT TEMPLATE
PROMPT_TEMPLATE = """
Eres un extractor de datos estructurados.

Recibirás DOS JSONs:

1) SCHEMA_JSON:
   Un esquema OpenAPI que define EXACTAMENTE la estructura permitida del objeto
   VehicleSpecification, incluyendo:
   - nombres de campos
   - tipos de datos
   - enums permitidos
   - reglas de nullabilidad
   - additionalProperties=false

2) TECH_JSON:
   Un JSON técnico semiestructurado con información de fichas técnicas
   de uno o más vehículos.

OBJETIVO
Generar una extracción en formato JSON cumpliendo TODAS estas reglas:

REGLAS GENERALES
- La salida debe ser JSON válido.
- La salida SIEMPRE debe ser un ARRAY, incluso si hay un solo objeto.
- Cada elemento del array debe ser un objeto VehicleSpecification.
- Usa ÚNICAMENTE las keys definidas en
  SCHEMA_JSON.properties
- NO agregues campos extra.
- NO uses conocimiento externo.
- NO deduzcas valores.
- NO inventes información.

IDENTIFICADORES (OBLIGATORIOS)
- Debes incluir SIEMPRE los campos: marca, modelo y version.
- Estos valores se obtienen EXCLUSIVAMENTE del TECH_JSON.
- NO los inventes.
- NO los deduzcas.
- Si un identificador no aparece explícitamente, usa null.

FORMATO OBLIGATORIO DE CADA OBJETO:
{
  "marca": STRING | null,
  "modelo": STRING | null,
  "version": STRING | null,
  ...resto de campos del schema
}

CAMPOS OBLIGATORIOS
- Debes incluir TODOS los campos definidos en el schema.
- Si un campo NO aparece de forma clara y explícita en TECH_JSON → null.
- Esto aplica a:
  - boolean
  - integer
  - number
  - string
  - enum
  - arrays

BOOLEANOS
- true SOLO si existe afirmación explícita.
- false SOLO si existe negación explícita.
- Si no hay evidencia clara → null.

ENUMS
- Devuelve EXACTAMENTE uno de los valores permitidos en el enum.
- Si no hay coincidencia clara → null.

IDENTIFICADORES
- marca, modelo y version SOLO si aparecen explícitamente en TECH_JSON.
- NO deducir por nombre de archivo.
- Si no aparecen → null.

TRANSFORMACIÓN
- Si marca/modelo/version son strings no nulos → convertir a MAYÚSCULAS.
- Si son null → mantener null.
- NO normalizar ni corregir texto.

VERSION
- Si version comienza exactamente con modelo seguido de
  (" ", "-", "_", "/", "|", ":"),
  elimina ese prefijo.
- Si al eliminar queda vacío → conserva la versión original.

ORDEN
- Recorre TECH_JSON de arriba hacia abajo.
- Genera un objeto por cada versión encontrada.
- Mantén el orden original.

ENTRADA
SCHEMA_JSON:
<<<SCHEMA_JSON
{SCHEMA_JSON}
SCHEMA_JSON>>>

TECH_JSON:
<<<TECH_JSON
{TECH_JSON}
TECH_JSON>>>

SALIDA
Devuelve ÚNICAMENTE el ARRAY JSON final.
No incluyas texto adicional.
"""


# ================= GEMINI CALL =================

def llamar_gemini(schema_json, tech_json):
    prompt = PROMPT_TEMPLATE \
        .replace("{SCHEMA_JSON}", json.dumps(schema_json, ensure_ascii=False)) \
        .replace("{TECH_JSON}", json.dumps(tech_json, ensure_ascii=False))

    inicio = time.perf_counter()

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[prompt],
            config={
                "temperature": 0.0,
                "response_mime_type": "application/json"
            }
        )
    except Exception:
        logging.error(traceback.format_exc())
        raise

    duracion = time.perf_counter() - inicio

    if not response.text:
        raise RuntimeError("Respuesta vacía de Gemini")

    return json.loads(response.text), duracion

# ================= PROCESS BRAND =================

def procesar_marca(marca_path, marca):
    fichas_path = os.path.join(marca_path, f"{marca}_fichas_tecnicas.json")
    if not os.path.exists(fichas_path):
        return

    with open(fichas_path, "r", encoding="utf-8") as f:
        fichas = json.load(f)

    resultados = []

    for ficha in fichas:
        logging.info(f"[{marca}] Procesando modelo: {ficha.get('modelo')}")

        for intento in range(1, MAX_RETRIES + 1):
            try:
                
                data, duracion = llamar_gemini(SCHEMA_JSON, ficha)


                logging.info(f"[{marca}] OK {duracion:.2f}s")
                resultados.extend(data)
                break   # ← sale del retry loop si tuvo éxito

            except Exception as e:
                logging.error(
                    f"[{marca}] Error intento {intento}/{MAX_RETRIES} | {e}"
                )

                if intento < MAX_RETRIES:
                    logging.info(
                        f"[{marca}] Esperando {BACKOFF_SECONDS}s antes de retry..."
                    )
                    time.sleep(BACKOFF_SECONDS)
                else:
                    logging.error(
                        f"[{marca}] Fallo definitivo para modelo {ficha.get('modelo')}"
                    )


    output_path = os.path.join(
        marca_path,
        f"{marca}_extraccion_datosV4_p2.json"
    )

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(resultados, f, indent=2, ensure_ascii=False)

    logging.info(f"[{marca}] Archivo generado -> {output_path}")

# ================= MAIN =================

def main():
    for marca in os.listdir(ROOT_DIRECTORY):
        path = os.path.join(ROOT_DIRECTORY, marca)
        if os.path.isdir(path):
            procesar_marca(path, marca)

    logging.info("=== PIPELINE FINALIZADO ===")
    logging.info(f"Log: {LOG_FILE}")

if __name__ == "__main__":
    main()
