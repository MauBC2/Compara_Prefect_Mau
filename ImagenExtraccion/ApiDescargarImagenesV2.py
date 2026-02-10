import pandas as pd
import requests
import os
import re
import json
import shutil

angles = ["01", "29", "28", "09", "13"]
base_url = "https://cdn.imagin.studio/getImage"

excel_path = "DATA.xlsx"
output_dir = "NuevasImagenesCompara2026"
default_dir = "imagenes_default"
report_path = "reporte_imagenes.xlsx"

os.makedirs(output_dir, exist_ok=True)
os.makedirs(default_dir, exist_ok=True)

descargados = set()

def clean_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()

def api_token(s: str) -> str:
    s = clean_spaces(s).split("(")[0].strip().lower()
    return s

def file_token(s: str) -> str:
    s = clean_spaces(s).upper().replace(" ", "")
    s = re.sub(r"[^A-Z0-9_]", "", s)
    return s

def header_bool(headers: dict, key: str) -> bool:
    return str(headers.get(key, "")).strip().lower() == "true"

def safe_json_load(s: str):
    try:
        return json.loads(s)
    except Exception:
        return None

def get_params(marca_api: str, modelo_api: str, angle: str) -> dict:
    return {
        "customer": "arelcerokm",
        "countryCode": "AR",
        "zoomLevel": 30,
        "width": 800,
        "make": marca_api,
        "modelFamily": modelo_api,
        "angle": angle
    }

def ensure_default_images():
    ok = True
    for i in range(1, 6):
        p = os.path.join(default_dir, f"DEFAULT_{i}.webp")
        if not os.path.exists(p):
            ok = False
            break
    if ok:
        return

    print("Generando imagenes default (una vez)...")
    for i, angle in enumerate(angles, start=1):
        params = get_params("zz", "zz", angle)
        r = requests.get(base_url, params=params, timeout=20)
        p = os.path.join(default_dir, f"DEFAULT_{i}.webp")
        with open(p, "wb") as f:
            f.write(r.content)

def copy_default_set(marca_file: str, modelo_file: str):
    for i in range(1, 6):
        src = os.path.join(default_dir, f"DEFAULT_{i}.webp")
        dst = os.path.join(output_dir, f"{marca_file}_{modelo_file}_{i}.webp")
        shutil.copyfile(src, dst)

ensure_default_images()

encontrados_rows = []
no_encontrados_rows = []

xls = pd.ExcelFile(excel_path)

for sheet_name in xls.sheet_names:
    print(f"\nProcesando hoja: {sheet_name}")
    df = pd.read_excel(excel_path, sheet_name=sheet_name)
    df.columns = [str(c).strip().lower() for c in df.columns]

    required = {"marca", "modelo", "version"}
    if not required.issubset(df.columns):
        faltan = sorted(list(required - set(df.columns)))
        print(f"Advertencia: faltan columnas requeridas en {sheet_name}: {', '.join(faltan)}")
        continue

    for _, row in df.iterrows():
        marca_raw = row.get("marca", "")
        modelo_raw = row.get("modelo", "")

        marca_api = api_token(marca_raw)
        modelo_api = api_token(modelo_raw)

        if not marca_api or marca_api == "nan" or not modelo_api or modelo_api == "nan":
            continue

        clave = f"{marca_api}|{modelo_api}"
        if clave in descargados:
            continue
        descargados.add(clave)

        marca_file = file_token(marca_raw)
        modelo_file = file_token(modelo_raw)

        # Probe request: solo 1 llamada para clasificar y mapear headers
        probe_params = get_params(marca_api, modelo_api, angles[0])

        try:
            r0 = requests.get(base_url, params=probe_params, timeout=20)
        except Exception as e:
            no_encontrados_rows.append({
                "marca": marca_file,
                "modelo": modelo_file,
                "sheet": sheet_name,
                "status_code": "",
                "found": False,
                "resolved": False,
                "nearmatching": "",
                "nearmatching_logic": "",
                "resolved_to_make": "",
                "resolved_to_modelFamily": "",
                "resolved_to_modelRange": "",
                "resolved_to_modelYear": "",
                "resolved_to_trim": "",
                "error": str(e)
            })
            copy_default_set(marca_file, modelo_file)
            continue

        headers = r0.headers

        found = header_bool(headers, "X-ImaginStudio-Request-Found")
        resolved = header_bool(headers, "X-ImaginStudio-Request-Resolved")
        nearmatching = str(headers.get("X-ImaginStudio-Nearmatching", ""))
        nearmatching_logic = str(headers.get("X-ImaginStudio-Nearmatching-Logic", ""))

        resolved_to_raw = headers.get("X-ImaginStudio-Request-Resolved-To", "")
        resolved_to = safe_json_load(resolved_to_raw) if resolved_to_raw else None

        info = {
            "marca": marca_file,
            "modelo": modelo_file,
            "sheet": sheet_name,
            "status_code": r0.status_code,
            "found": found,
            "resolved": resolved,
            "nearmatching": nearmatching,
            "nearmatching_logic": nearmatching_logic,
            "resolved_to_make": (resolved_to or {}).get("make", ""),
            "resolved_to_modelFamily": (resolved_to or {}).get("modelFamily", ""),
            "resolved_to_modelRange": (resolved_to or {}).get("modelRange", ""),
            "resolved_to_modelYear": (resolved_to or {}).get("modelYear", ""),
            "resolved_to_trim": (resolved_to or {}).get("trim", ""),
            "error": ""
        }

        if r0.status_code == 200 and found and resolved:
            # Guardar la imagen del probe como la 1
            fn1 = f"{marca_file}_{modelo_file}_1.webp"
            fp1 = os.path.join(output_dir, fn1)
            with open(fp1, "wb") as f:
                f.write(r0.content)

            # Descargar las 4 restantes
            print(f"Descargando imagenes para: {marca_file} - {modelo_file}")
            for i, angle in enumerate(angles[1:], start=2):
                params = get_params(marca_api, modelo_api, angle)
                fn = f"{marca_file}_{modelo_file}_{i}.webp"
                fp = os.path.join(output_dir, fn)
                try:
                    r = requests.get(base_url, params=params, timeout=20)
                    if r.status_code == 200:
                        with open(fp, "wb") as f:
                            f.write(r.content)
                    else:
                        # si falla un angulo puntual, poner default para ese angulo
                        src = os.path.join(default_dir, f"DEFAULT_{i}.webp")
                        shutil.copyfile(src, fp)
                except Exception:
                    src = os.path.join(default_dir, f"DEFAULT_{i}.webp")
                    shutil.copyfile(src, fp)

            encontrados_rows.append(info)
        else:
            # No encontrado: no mas requests, solo copiar default 5 angulos
            print(f"Sin imagen real: {marca_file} - {modelo_file} (found={found}, resolved={resolved}, near={nearmatching})")
            copy_default_set(marca_file, modelo_file)
            no_encontrados_rows.append(info)

# Reporte Excel
df_ok = pd.DataFrame(encontrados_rows)
df_no = pd.DataFrame(no_encontrados_rows)

resumen = pd.DataFrame([{
    "total_modelos_unicos": len(descargados),
    "encontrados": len(df_ok),
    "no_encontrados": len(df_no)
}])

with pd.ExcelWriter(report_path, engine="openpyxl") as writer:
    df_ok.to_excel(writer, sheet_name="encontrados", index=False)
    df_no.to_excel(writer, sheet_name="no_encontrados", index=False)
    resumen.to_excel(writer, sheet_name="resumen", index=False)

print("\nProceso completado.")
print(f"Reporte generado: {report_path}")
