import os
import re
import pandas as pd
import requests

# ========= CONFIG =========
ERRORS_XLSX = "links_rotos.xlsx"        # tu archivo de rotos
OUTPUT_DIR = "imagenes_rotas_faltantes"

BASE_URL = "https://cdn.imagin.studio/getImage"

CUSTOMER = "arelcerokm"
COUNTRY_CODE = "AR"
ZOOM_LEVEL = 30
WIDTH = 800
TIMEOUT = 20

# Mapeo: columna -> (numero_imagen, angle)
# Ajusta este mapeo si tu equivalencia IMAGEN1..5 es distinta.
COL_TO_IMG_ANGLE = {
    "imagen_frontal_derecha_url": (1, "01"),
    "imagen_frontal_url":         (2, "29"),
    "imagen_frontal_izquierda_url": (3, "28"),
    "imagen_trasera_derecha_url": (4, "09"),
    "imagen_trasera_url":         (5, "13"),
}

# ========= HELPERS =========
def slug_upper(s: str) -> str:
    """Convierte a MAYUSC_ con solo A-Z0-9_ (sin tildes, sin dobles __)."""
    s = "" if s is None else str(s)
    s = s.strip().upper()

    # Normaliza espacios y separadores a _
    s = re.sub(r"[^\w]+", "_", s, flags=re.UNICODE)  # reemplaza no-alfanum por _
    s = re.sub(r"_+", "_", s).strip("_")
    return s

def download_image(make: str, model_family: str, angle: str, out_path: str) -> tuple[bool, str]:
    params = {
        "customer": CUSTOMER,
        "countryCode": COUNTRY_CODE,
        "zoomLevel": ZOOM_LEVEL,
        "width": WIDTH,
        "make": make,
        "modelFamily": model_family,
        "angle": angle,
    }

    try:
        r = requests.get(BASE_URL, params=params, timeout=TIMEOUT)
        if r.status_code == 200 and r.content:
            with open(out_path, "wb") as f:
                f.write(r.content)
            return True, "OK"
        return False, f"HTTP_{r.status_code}"
    except Exception as e:
        return False, f"EXC_{type(e).__name__}: {e}"

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    df = pd.read_excel(ERRORS_XLSX)

    # Espera columnas: marca, modelo, column (y opcionalmente version)
    # Si tu excel tiene "modelo" con otro nombre, cámbialo aquí:
    if "marca" not in df.columns or "modelo" not in df.columns or "column" not in df.columns:
        raise ValueError(
            "El archivo de errores debe tener columnas: 'marca', 'modelo', 'column'. "
            f"Columnas actuales: {list(df.columns)}"
        )

    # Filtramos solo columnas de imagen que estén en el mapeo
    df = df[df["column"].isin(COL_TO_IMG_ANGLE.keys())].copy()

    # Crear tarea por (marca, modelo, numero_imagen) => dedup (porque se repite por versiones)
    tasks = []
    seen = set()

    for _, row in df.iterrows():
        marca = str(row["marca"]).strip()
        modelo = str(row["modelo"]).strip()
        col = str(row["column"]).strip()

        if not marca or not modelo or marca.lower() == "nan" or modelo.lower() == "nan":
            continue

        img_num, angle = COL_TO_IMG_ANGLE[col]

        key = (marca.lower(), modelo.lower(), img_num)
        if key in seen:
            continue
        seen.add(key)

        tasks.append((marca, modelo, img_num, angle))

    print(f"Modelos únicos con imagen faltante a descargar: {len(tasks)}")

    ok_count = 0
    fail_count = 0

    for i, (marca, modelo, img_num, angle) in enumerate(tasks, start=1):
        # Nombre de archivo: MARCA_MODELO_NUMERO.webp
        file_base = f"{slug_upper(marca)}_{slug_upper(modelo)}_{img_num}.webp"
        out_path = os.path.join(OUTPUT_DIR, file_base)

        # Si ya existe, no lo vuelvo a bajar
        if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
            print(f"[{i}/{len(tasks)}] SKIP ya existe -> {file_base}")
            continue

        # Llamada a API (make/modelFamily deben ir como espera imagin)
        # Usamos marca/modelo en minúsculas para la API (como tu script anterior)
        make_api = str(marca).strip().lower()
        model_api = str(modelo).strip().lower()

        ok, msg = download_image(make_api, model_api, angle, out_path)
        if ok:
            ok_count += 1
            print(f"[{i}/{len(tasks)}] OK  angle={angle} -> {file_base}")
        else:
            fail_count += 1
            print(f"[{i}/{len(tasks)}] FAIL angle={angle} -> {file_base} ({msg})")

    print("\nResumen descarga faltantes:")
    print(f"  OK:   {ok_count}")
    print(f"  FAIL: {fail_count}")
    print(f"  Carpeta salida: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
