import os
import json
import glob
import logging
from datetime import datetime

from google import genai
from google.genai import types

# =========================================================
# CONFIGURACION GENERAL
# =========================================================

SERVICE_ACCOUNT_FILE = r"D:\EuroMotors\GeminiPDF\ClaveCarlos.json"
MODEL_NAME = "gemini-3-flash-preview"

ROOT_PDF_DIRECTORY = r"D:\EuroMotors\GeminiPDF\UltimaExtraccionFinalV2"
LOG_DIR = r"D:\EuroMotors\GeminiPDF\UltimaExtraccionFinalV2\logs"

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = SERVICE_ACCOUNT_FILE
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(
    LOG_DIR,
    f"gemini_30flash_genai_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
)

# =========================================================
# LOGGING
# =========================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logging.info("=== INICIO PROCESAMIENTO GEMINI 3.0 FLASH (GENAI) ===")

# =========================================================
# INIT GENAI (VERTEX AI BACKEND)
# =========================================================

client = genai.Client(
    vertexai=True,
    location="global"
)

# =========================================================
# PROMPT
# =========================================================

PROMPT_TEMPLATE = """
Lee el PDF adjunto como lo haria un humano, no como codigo.

El documento es una ficha tecnica visual de un vehiculo.
Puede contener tablas, simbolos, checks, puntos, guiones o espacios vacios.
Puede haber versiones que compartan visualmente el mismo valor para una caracteristica.

CONTEXTO EXTERNO:
- La ficha tecnica pertenece a la marca: "{MARCA_DIRECTORIO}"
- Usa esta informacion solo como referencia si el PDF no contradice explicitamente la marca.

Tu tarea es TRANSFORMAR TODA la ficha tecnica completa en una representacion
estructurada en JSON, sin perder informacion.

REGLAS GENERALES:
- NO resumas
- NO elimines caracteristicas
- NO inventes informacion
- NO normalices nombres de caracteristicas
- NO completes campos faltantes
- NO mezcles informacion entre versiones
- NO asumas valores porque otras versiones los tengan
- Mantén el texto tal como aparece; solo interpreta simbolos visuales

INTERPRETACION DE SIMBOLOS:
- Simbolos de afirmacion (✔, ■, •, √, SI, S) significan "SI"
- Guiones "-", "--", "---", "x" y celdas vacias significan "NO"

REGLA CRITICA PARA EL VALOR "SI":
- Usa "SI" UNICAMENTE cuando el simbolo afirmativo sea claramente visible,
  bien alineado con la version correcta y sin ambiguedad visual.
- Si el simbolo es pequeno, esta borroso, compartido entre versiones
  o la alineacion no es clara, NO uses "SI".
- Ante cualquier duda visual, utiliza "NO".

REGLA IMPORTANTE:
- No asumas que una caracteristica esta presente solo porque otras versiones la tengan.
- No infieras presencia por contexto general del modelo o del vehiculo.

IDIOMA Y CLAVES:
- Usa SIEMPRE claves en español
- Usa EXACTAMENTE estas claves:
  "marca", "modelo", "versiones", "categorias"

ESTRUCTURA OBLIGATORIA DEL JSON:
{
  "marca": "...",
  "modelo": "...",
  "versiones": [
    {
      "nombre": "...",
      "categorias": {
        "NOMBRE_CATEGORIA": {
          "Caracteristica exacta del PDF": "SI | NO | texto"
        }
      }
    }
  ]
}

FORMATO DE SALIDA:
- Devuelve EXCLUSIVAMENTE JSON VALIDO
- NO incluyas texto fuera del JSON
"""

# =========================================================
# PROCESAMIENTO DE PDF
# =========================================================

def process_pdf(pdf_path: str, marca_directorio: str):
    file_name = os.path.basename(pdf_path)

    try:
        with open(pdf_path, "rb") as f:
            pdf_part = types.Part.from_bytes(
                data=f.read(),
                mime_type="application/pdf"
            )
    except Exception as e:
        logging.error(f"Error cargando PDF {file_name}: {e}")
        return None

    prompt = PROMPT_TEMPLATE.replace("{MARCA_DIRECTORIO}", marca_directorio)

    try:
        logging.info(f"Gemini 3.0 Flash analizando PDF: {file_name}")

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[pdf_part, prompt],
            config={
                "temperature": 0.0,
                "thinking_config": types.ThinkingConfig(
                            thinking_level=types.ThinkingLevel.MINIMAL
                        ),
                "response_mime_type": "application/json"
            }
        )

        if not response.text:
            logging.error(f"Respuesta vacia para {file_name}")
            return None

        raw_text = response.text.strip()

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError:
            logging.error(
                f"JSON invalido para {file_name}\n"
                f"--- RESPUESTA CRUDA ---\n{raw_text}\n----------------------"
            )
            return None

        if isinstance(data, dict):
            return data

        if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
            logging.warning(f"JSON raiz array, normalizado: {file_name}")
            return data[0]

        logging.error(f"JSON raiz invalido para {file_name}")
        return None

    except Exception as e:
        logging.error(f"Error Gemini procesando {file_name}: {e}")
        return None

# =========================================================
# PROCESAMIENTO POR MARCA
# =========================================================

def process_brand_folder(brand_path: str, brand_name: str):
    results = []
    pdf_files = glob.glob(os.path.join(brand_path, "*.pdf"))

    if not pdf_files:
        return

    logging.info(f"Procesando marca {brand_name} ({len(pdf_files)} PDFs)")

    for pdf_path in pdf_files:
        file_name = os.path.basename(pdf_path)
        logging.info(f"{brand_name}/{file_name}")

        data = process_pdf(pdf_path, brand_name)
        if not data:
            continue

        data["archivo_fuente"] = file_name
        results.append(data)

    if not results:
        logging.warning(f"No se genero data valida para {brand_name}")
        return

    output_path = os.path.join(
        brand_path,
        f"{brand_name}_fichas_tecnicas.json"
    )

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    logging.info(f"JSON generado -> {output_path}")

# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    for brand in os.listdir(ROOT_PDF_DIRECTORY):
        brand_path = os.path.join(ROOT_PDF_DIRECTORY, brand)
        if os.path.isdir(brand_path):
            process_brand_folder(brand_path, brand)

    logging.info("=== PROCESAMIENTO COMPLETO FINALIZADO ===")
    logging.info(f"Log guardado en: {LOG_FILE}")
