import os
import json
import time
import logging
import traceback
from datetime import datetime

from google import genai

# =========================================================
# CONFIGURACION GENERAL
# =========================================================

ROOT_DIRECTORY = r"D:\EuroMotors\GeminiPDF\UltimoHilux"
SERVICE_ACCOUNT_FILE = r"D:\EuroMotors\GeminiPDF\ClaveCarlos.json"

MODEL_NAME = "gemini-2.5-pro"

MAX_RETRIES = 2
BACKOFF_SECONDS = 40
TIMEOUT_SECONDS = 180

# =========================================================
# LOGGING
# =========================================================

LOG_DIR = os.path.join(ROOT_DIRECTORY, "_logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(
    LOG_DIR,
    f"gemini_json_pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logging.info("=== INICIO PIPELINE JSON -> GEMINI -> JSON NORMALIZADO ===")

# =========================================================
# INIT GENAI
# =========================================================

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = SERVICE_ACCOUNT_FILE

client = genai.Client(
    vertexai=True,
    location="global"
)

# =========================================================
# FIELDS CON DESCRIPTORES (COMO PEDISTE)
# =========================================================

FIELDS = [

    {
        "field": "alerta_colision_frontal",
        "descripcion": "Alerta de colisión frontal (FCW). Indica si el vehículo cuenta con un sistema de advertencia de colisión frontal o equivalente. Ejemplos: FCW, Forward Collision Warning. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "alerta_trafico_cruzado_trasero",
        "descripcion": "Alerta de tráfico cruzado trasero (RCTA). Indica si el vehículo advierte sobre vehículos que cruzan por detrás al retroceder. Ejemplos: RCTA, Rear Cross Traffic Alert. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "asistente_salida_carril",
        "descripcion": "Asistencia o alerta de salida/mantenimiento de carril (LKA/LDW). Marcar TRUE si incluye LKA, LDW o ambos. Ejemplos: Lane Keep Assist, Lane Departure Warning. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "control_crucero_adaptativo",
        "descripcion": "Control de crucero adaptativo (ACC). Mantiene automáticamente la velocidad y la distancia respecto al vehículo delantero. Ejemplos: ACC, Adaptive Cruise Control. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "frenado_autonomo_emergencia",
        "descripcion": "Frenado autónomo de emergencia (AEB). El vehículo frena automáticamente para evitar o reducir una colisión. Ejemplos: AEB, Autonomous Emergency Braking. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "monitor_punto_ciego",
        "descripcion": "Monitoreo o alerta de punto ciego (BSM/BSD). Advierte sobre vehículos en zonas no visibles por los espejos. Ejemplos: Blind Spot Monitoring, BSD. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "asistente_arranque_pendiente",
        "descripcion": "Asistente de arranque en pendiente (HAC/HSA). Evita que el vehículo retroceda al iniciar la marcha en pendientes. Ejemplos: Hill Assist Control, Hill Start Assist. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "control_estabilidad",
        "descripcion": "Control electrónico de estabilidad (ESC/ESP). Ayuda a mantener el control del vehículo durante maniobras bruscas. Ejemplos: ESC, ESP, VSC. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "control_traccion",
        "descripcion": "Control de tracción (TCS). Evita el deslizamiento de las ruedas durante la aceleración. Ejemplos: TCS, ASR. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "anclajes_isofix",
        "descripcion": "Anclajes ISOFIX/LATCH para sillas de niños. Permite la instalación segura de sistemas de retención infantil. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "chasis_deformacion_programada",
        "descripcion": "Chasis o carrocería con deformación programada. Indica si la ficha menciona explícitamente zonas de deformación controlada para absorción de impactos. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "apoyabrazos_central_delantero",
        "descripcion": "Apoyabrazos central delantero. Mejora la comodidad del conductor y copiloto. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "apoyabrazos_central_trasero",
        "descripcion": "Apoyabrazos central trasero. Mejora el confort de los pasajeros de la segunda fila. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "calefaccion_asientos_delanteros",
        "descripcion": "Calefacción en asientos delanteros. Proporciona confort térmico en climas fríos. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "masaje_asientos_delanteros",
        "descripcion": "Función de masaje en asientos delanteros. Ofrece mayor confort en viajes largos. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "memoria_asientos_delanteros",
        "descripcion": "Memoria en asientos delanteros. Permite guardar y recuperar posiciones predefinidas. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "ventilacion_asientos_delanteros",
        "descripcion": "Ventilación en asientos delanteros. Ayuda a reducir calor y humedad en climas cálidos. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "volante_calefactable",
        "descripcion": "Volante calefactable. Proporciona confort adicional al conductor en climas fríos. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "volante_paddle_shift",
        "descripcion": "Volante con paddle shift. Incluye levas para el cambio manual de marchas. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "volante_multifuncion",
        "descripcion": "Volante multifunción. Permite controlar audio, teléfono y otras funciones desde el volante. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "cortinillas_parasol_segunda_fila",
        "descripcion": "Cortinillas parasol en segunda fila. Incrementan el confort de los pasajeros traseros en trayectos soleados. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "espejo_interior_antideslumbrante_auto",
        "descripcion": "Espejo interior antideslumbrante automático (electrocrómico). Reduce el deslumbramiento de luces traseras. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "desempaniador_espejos_exteriores",
        "descripcion": "Desempañador en espejos exteriores. Mejora la visibilidad en condiciones de humedad o frío. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "memoria_espejos_exteriores",
        "descripcion": "Memoria en espejos exteriores. Permite recuperar posiciones guardadas. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "regulacion_electrica_espejos_exteriores",
        "descripcion": "Regulación eléctrica de espejos exteriores. Permite ajustar los espejos mediante controles eléctricos. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "iluminacion_reposapies",
        "descripcion": "Iluminación en reposapiés. Iluminación interior a nivel del suelo (footwell lighting). Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "iluminacion_ambiental_led",
        "descripcion": "Iluminación ambiental LED interior. Mejora la sensación premium del habitáculo. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "portaobjetos_puertas",
        "descripcion": "Portaobjetos o compartimentos en puertas. Mejora la practicidad del uso diario. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "pantalla_central",
        "descripcion": "Pantalla central de infoentretenimiento. Indica si el vehículo cuenta con una pantalla central. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "compatibilidad_smartphone_basica",
        "descripcion": "Compatibilidad básica con smartphone. Incluye Bluetooth manos libres y/o Apple CarPlay / Android Auto. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "carga_inalambrica",
        "descripcion": "Carga inalámbrica para smartphones. Permite cargar dispositivos sin cables (Qi o equivalente). Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "camara_360",
        "descripcion": "Sistema de cámara 360° o vista envolvente. Proporciona una vista panorámica del entorno del vehículo. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "boton_encendido",
        "descripcion": "Botón de encendido (push button start). Permite encender el vehículo sin llave tradicional. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "llave_inteligente",
        "descripcion": "Llave inteligente o acceso sin llave (keyless). Permite abrir y arrancar el vehículo sin sacar la llave. Valores permitidos: TRUE, FALSE, NULL."
    },

    {
        "field": "comando_voz",
        "descripcion": "Comando o control por voz. Permite interactuar con funciones del vehículo mediante la voz. Valores permitidos: TRUE, FALSE, NULL."
    }

]



# =========================================================
# CAMPOS QUE PASAN DE NO ESPECIFICA -> INFERIR
# =========================================================

INFERIBLE_FIELDS = {
    "",
}

# =========================================================
# PROMPT
# =========================================================

PROMPT_TEMPLATE = """
Eres un extractor de características automotrices (booleanos).

Recibirás:
- Un JSON técnico estructurado (JSON DE ENTRADA) que representa la ficha técnica COMPLETA de uno o más vehículos.
- Una lista de CAMPOS booleanos. Cada campo tiene:
  - field: el nombre exacto de la key de salida
  - descripcion: definición del feature + ejemplos + reglas

OBJETIVO
Generar una LISTA de objetos JSON (array).
Cada objeto representa UNA versión/variante del vehículo e incluye:
- marca
- modelo
- version
- y TODOS los campos booleanos solicitados (como keys planas, NO anidadas).

FORMATO DE SALIDA (OBLIGATORIO)
- La salida DEBE ser JSON válido.
- La salida SIEMPRE debe ser una LISTA, aunque haya una sola versión.
- Cada elemento debe ser un objeto PLANO con esta estructura:

{
  "marca": "string",
  "modelo": "string",
  "version": "string",
  "campo_1": true | false | null,
  "campo_2": true | false | null,
  ...
}

REGLA CRITICA: SIN INFERENCIAS
- NO uses conocimiento externo.
- NO asumas equipamiento por segmento, precio o marca.
- SOLO usa evidencia explícita en el JSON DE ENTRADA.

REGLAS PARA IDENTIFICADORES (marca/modelo/version)
- Pobla marca/modelo/version SOLO si aparecen explícitamente en el JSON DE ENTRADA.
- NO deduzcas por nombre de archivo ni por contexto externo.
- Si no aparecen claros, usa null.
- Si hay múltiples versiones/variantes, genera un objeto por cada una.
- Mantén el orden en que aparecen en el JSON DE ENTRADA.

INTERPRETACION DE BOOLEANOS (MUY IMPORTANTE)

1) TRUE (true)
Usa true SOLO si hay evidencia explícita de presencia del feature.
Cuenta como evidencia explícita:
- Valores literales: "SI", "SÍ", "YES", "TRUE"
- Frases afirmativas: "Incluye", "Cuenta con", "Equipado con", "Disponible", "Con", "Presenta", "Incorpora"
- Checks/indicadores positivos si el JSON ya los representó como afirmación
- TABLAS: si una celda/fila del JSON dice explícitamente "SI" para ese feature, eso es TRUE.

2) FALSE (false)
Usa false SOLO si hay evidencia explícita de ausencia del feature.
Cuenta como evidencia explícita:
- Valores literales: "NO", "NO TIENE", "NO INCLUYE", "NO DISPONIBLE", "FALSE"
- Frases negativas: "Sin ..."
- TABLAS: si una celda/fila del JSON dice explícitamente "NO" para ese feature, eso es FALSE.
- Valores de ausencia SOLO si el JSON los usa claramente como ausencia del feature:
  - "N/A", "—", "-" o "0" (pero SOLO si el contexto del campo indica ausencia)
Ejemplos:
- "AEB: NO" => false
- "Cámara 360: NO" => false

3) NULL (null)
Usa null cuando:
- El feature NO aparece en ninguna parte del JSON DE ENTRADA, osea no lo especifica
- Hay ambigüedad (menciona algo parecido pero no equivalente)
- No puedes afirmar ni negar con certeza

Ejemplos típicos:
- "Cámara de retroceso" NO implica "Cámara 360" => camara_360 = null
- "ABS" NO implica "AEB" => frenado_autonomo_emergencia = null

REGLA ESPECIAL (IMPORTANTE PARA TU CASO)
- Si el JSON DE ENTRADA ya viene en formato tipo tabla/pares "campo: SI/NO",
  entonces "SI" y "NO" SON evidencia suficiente.
  NO exijas frases largas de negación para asignar false.
  Ejemplo: "Alerta de colisión frontal (FCW): NO" => false.

VERSION
Si la version comienza con el nombre de modelo seguido de 
(" ", "-", "_", "/", "|", ":"), elimina ese prefijo.
- Si al eliminar queda vacío → conserva la versión original.

CAMPOS A EXTRAER (DEBES INCLUIRLOS TODOS EN CADA OBJETO)
{CAMPOS}

JSON DE ENTRADA
{JSON_MODELO}

SALIDA
Devuelve ÚNICAMENTE el ARRAY JSON final (lista).
Sin texto adicional. Sin markdown. Sin comentarios.
"""

# =========================================================
# HELPERS
# =========================================================

def normalizar_modelo_version(version):
    if not version:
        return "DESCONOCIDA"
    return version.strip()


def build_campos_prompt(fields):
    return "\n".join(
        f"- {f['field']}: {f['descripcion']}"
        for f in fields
    )

def marcar_inferibles(campos):
    for k in INFERIBLE_FIELDS:
        if campos.get(k) == "NO ESPECIFICA":
            campos[k] = "INFERIR"
    return campos

def cargar_existente(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def deduplicar(registros):
    unicos = {}
    for r in registros:
        key = (r.get("marca"), r.get("modelo"), r.get("version"))
        unicos[key] = r
    return list(unicos.values())

def limpiar_identificadores(registros):
    for r in registros:
        if not r.get("marca"):
            r["marca"] = "DESCONOCIDA"
        if not r.get("modelo"):
            r["modelo"] = "DESCONOCIDO"
        if not r.get("version"):
            r["version"] = "DESCONOCIDA"
    return registros


def ordenar(registros):
    return sorted(
        registros,
        key=lambda r: (
            r.get("marca") or "",
            r.get("modelo") or "",
            r.get("version") or ""
        )
    )

def guardar_consolidado(path, nuevos):
    existentes = cargar_existente(path)
    existentes.extend(nuevos)
    existentes = deduplicar(existentes)
    existentes = limpiar_identificadores(existentes)
    existentes = ordenar(existentes)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(existentes, f, indent=2, ensure_ascii=False)

# =========================================================
# GEMINI CALL
# =========================================================

def llamar_gemini(ficha_modelo):
    prompt = PROMPT_TEMPLATE \
        .replace("{CAMPOS}", build_campos_prompt(FIELDS)) \
        .replace("{JSON_MODELO}", json.dumps(ficha_modelo, ensure_ascii=False))

    logging.info(
        f"JSON enviado | Modelo={ficha_modelo.get('modelo')} | "
        f"Chars={len(json.dumps(ficha_modelo, ensure_ascii=False))}"
    )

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
    except Exception as e:
        logging.error(repr(e))
        logging.error(traceback.format_exc())
        raise

    duracion = time.perf_counter() - inicio

    if not response.text:
        raise RuntimeError("Respuesta vacia de Gemini")

    return json.loads(response.text), duracion

# =========================================================
# PROCESAMIENTO POR MARCA
# =========================================================

def procesar_marca(marca_path, marca):
    json_fichas = os.path.join(marca_path, f"{marca}_fichas_tecnicas.json")

    if not os.path.exists(json_fichas):
        return

    with open(json_fichas, "r", encoding="utf-8") as f:
        fichas = json.load(f)

    resultados = []

    for ficha in fichas:
        modelo = ficha.get("modelo")
        logging.info(f"[{marca}] Procesando modelo: {modelo}")

        for intento in range(1, MAX_RETRIES + 1):
            try:
                data, duracion = llamar_gemini(ficha)
                logging.info(f"[{marca}] OK | {modelo} | {duracion:.2f}s")

                for v in data:
                    registro = {
                        "marca": ficha.get("marca"),
                        "modelo": ficha.get("modelo"),
                        "version": normalizar_modelo_version( v.get("version") or v.get("nombre"))
                    }

                    for f in FIELDS:
                        registro[f["field"]] = v.get(f["field"], None)

                    resultados.append(registro)


                break

            except Exception as e:
                logging.error(f"[{marca}] Error intento {intento}/{MAX_RETRIES} | {e}")
                if intento < MAX_RETRIES:
                    time.sleep(BACKOFF_SECONDS)

    output_path = os.path.join(marca_path, f"{marca}_extraccion_datosV4_p1.json")
    guardar_consolidado(output_path, resultados)

    logging.info(f"[{marca}] Archivo generado -> {output_path}")

# =========================================================
# MAIN
# =========================================================

def main():
    for marca in os.listdir(ROOT_DIRECTORY):
        path = os.path.join(ROOT_DIRECTORY, marca)
        if os.path.isdir(path):
            procesar_marca(path, marca)

    logging.info("=== PIPELINE FINALIZADO ===")
    logging.info(f"Log: {LOG_FILE}")

if __name__ == "__main__":
    main()
