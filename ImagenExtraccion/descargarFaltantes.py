import pandas as pd
import requests
import os
import re
import json
import shutil

reporte_path = "reporte_imagenes.xlsx"
sheet_no = "no_encontrados"

output_dir = "ImagenesSimilares"
default_dir = "imagenes_default"
log_path = "reporte_similares.xlsx"

angles = ["01", "29", "28", "09", "13"]
base_url = "https://cdn.imagin.studio/getImage"

DEFAULT_COUNTRY = "PE"

os.makedirs(output_dir, exist_ok=True)
os.makedirs(default_dir, exist_ok=True)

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

def build_params(marca_api: str, model_family_api: str, angle: str, country: str, model_year: str = "") -> dict:
    params = {
        "customer": "arelcerokm",
        "countryCode": country,
        "zoomLevel": 30,
        "width": 800,
        "make": marca_api,
        "modelFamily": model_family_api,
        "angle": angle
    }
    if model_year:
        params["modelYear"] = str(model_year).strip()
    return params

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
        params = build_params("zz", "zz", angle, DEFAULT_COUNTRY, "")
        r = requests.get(base_url, params=params, timeout=20)
        p = os.path.join(default_dir, f"DEFAULT_{i}.webp")
        with open(p, "wb") as f:
            f.write(r.content)

def copy_default_set(marca_file: str, modelo_original_file: str):
    for i in range(1, 6):
        src = os.path.join(default_dir, f"DEFAULT_{i}.webp")
        dst = os.path.join(output_dir, f"{marca_file}_{modelo_original_file}_{i}.webp")
        shutil.copyfile(src, dst)

def pick_model_year(row: dict) -> str:
    candidates = ["MODEL_YEAR", "MODELYEAR", "ANIO", "AÑO", "YEAR", "anio", "year", "model_year", "modelyear"]
    for c in candidates:
        if c in row and str(row.get(c, "")).strip() and str(row.get(c, "")).strip().lower() != "nan":
            return str(row.get(c, "")).strip()
    return ""

ensure_default_images()

df = pd.read_excel(reporte_path, sheet_name=sheet_no)
df.columns = [str(c).strip() for c in df.columns]

if "SIMILAR" not in df.columns:
    raise ValueError("No existe la columna SIMILAR en la hoja no_encontrados.")

logs = []
procesados = set()

for _, row in df.iterrows():
    marca_in = row.get("marca", "")
    modelo_original_in = row.get("modelo", "")
    similar_in = row.get("SIMILAR", "")

    marca_api = api_token(marca_in)
    similar_api = api_token(similar_in)

    marca_file = file_token(marca_in)
    modelo_original_file = file_token(modelo_original_in)

    # Esta variable es solo para log, NO para nombre de archivo
    similar_file = file_token(similar_in)

    if not marca_api or marca_api == "nan":
        continue

    if not similar_api or similar_api == "nan":
        logs.append({
            "marca": marca_file,
            "modelo_original": modelo_original_file,
            "similar_input": "",
            "country_usado": "",
            "modelYear_usado": "",
            "intentos": 0,
            "intento_ganador": "",
            "params_ganador": "",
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
            "accion": "skip_no_similar",
            "error": "SIMILAR vacio"
        })
        continue

    # Dedup por: marca + modelo_original (lo que estas arreglando)
    clave = f"{marca_api}|{api_token(modelo_original_in)}"
    if clave in procesados:
        continue
    procesados.add(clave)

    model_year = pick_model_year(row)

    attempts = []
    attempts.append({"country": DEFAULT_COUNTRY, "modelYear": ""})
    if model_year:
        attempts.append({"country": DEFAULT_COUNTRY, "modelYear": model_year})

    best = None
    last_probe_info = None

    for idx, att in enumerate(attempts, start=1):
        probe_params = build_params(marca_api, similar_api, angles[0], att["country"], att["modelYear"])
        try:
            r0 = requests.get(base_url, params=probe_params, timeout=20)
        except Exception as e:
            last_probe_info = {"idx": idx, "att": att, "error": str(e)}
            best = None
            break

        headers = r0.headers
        found = header_bool(headers, "X-ImaginStudio-Request-Found")
        resolved = header_bool(headers, "X-ImaginStudio-Request-Resolved")
        last_probe_info = {"idx": idx, "att": att, "r0": r0, "found": found, "resolved": resolved}

        if r0.status_code == 200 and found and resolved:
            best = (idx, att, r0)
            break

    if best:
        idx_win, att_win, r0 = best
        headers = r0.headers

        nearmatching = str(headers.get("X-ImaginStudio-Nearmatching", ""))
        nearmatching_logic = str(headers.get("X-ImaginStudio-Nearmatching-Logic", ""))

        resolved_to_raw = headers.get("X-ImaginStudio-Request-Resolved-To", "")
        resolved_to = safe_json_load(resolved_to_raw) if resolved_to_raw else None

        print(f"Descargando similar para ORIGINAL: {marca_file} - {modelo_original_file} (usando SIMILAR={similar_file}, intento {idx_win})")

        # Guardar usando nombre ORIGINAL
        fn1 = f"{marca_file}_{modelo_original_file}_1.webp"
        fp1 = os.path.join(output_dir, fn1)
        with open(fp1, "wb") as f:
            f.write(r0.content)

        # Descargar otras 4 (si fallan, default por angulo)
        for i, angle in enumerate(angles[1:], start=2):
            params = build_params(marca_api, similar_api, angle, att_win["country"], att_win["modelYear"])
            fn = f"{marca_file}_{modelo_original_file}_{i}.webp"
            fp = os.path.join(output_dir, fn)
            try:
                r = requests.get(base_url, params=params, timeout=20)
                if r.status_code == 200 and r.content:
                    with open(fp, "wb") as f:
                        f.write(r.content)
                else:
                    src = os.path.join(default_dir, f"DEFAULT_{i}.webp")
                    shutil.copyfile(src, fp)
            except Exception:
                src = os.path.join(default_dir, f"DEFAULT_{i}.webp")
                shutil.copyfile(src, fp)

        logs.append({
            "marca": marca_file,
            "modelo_original": modelo_original_file,
            "similar_input": similar_file,
            "country_usado": att_win["country"],
            "modelYear_usado": att_win["modelYear"],
            "intentos": idx_win,
            "intento_ganador": f"{idx_win}/{len(attempts)}",
            "params_ganador": f"countryCode={att_win['country']}; modelYear={att_win['modelYear']}; modelFamily={similar_api}",
            "status_code": 200,
            "found": True,
            "resolved": True,
            "nearmatching": nearmatching,
            "nearmatching_logic": nearmatching_logic,
            "resolved_to_make": (resolved_to or {}).get("make", ""),
            "resolved_to_modelFamily": (resolved_to or {}).get("modelFamily", ""),
            "resolved_to_modelRange": (resolved_to or {}).get("modelRange", ""),
            "resolved_to_modelYear": (resolved_to or {}).get("modelYear", ""),
            "resolved_to_trim": (resolved_to or {}).get("trim", ""),
            "accion": "download_real_using_similar",
            "error": ""
        })

    else:
        print(f"Sin imagen real usando SIMILAR para ORIGINAL: {marca_file} - {modelo_original_file} (SIMILAR={similar_file})")
        copy_default_set(marca_file, modelo_original_file)

        err = ""
        if last_probe_info and "error" in last_probe_info:
            err = last_probe_info["error"]

        logs.append({
            "marca": marca_file,
            "modelo_original": modelo_original_file,
            "similar_input": similar_file,
            "country_usado": DEFAULT_COUNTRY,
            "modelYear_usado": model_year,
            "intentos": len(attempts),
            "intento_ganador": "",
            "params_ganador": "",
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
            "accion": "default_not_found_using_similar",
            "error": err
        })

df_logs = pd.DataFrame(logs)

resumen = pd.DataFrame([{
    "total_originales_unicos": len(procesados),
    "descargados_reales": int((df_logs["accion"] == "download_real_using_similar").sum()) if "accion" in df_logs.columns else 0,
    "defaults": int((df_logs["accion"].str.startswith("default_")).sum()) if "accion" in df_logs.columns else 0,
    "skips": int((df_logs["accion"] == "skip_no_similar").sum()) if "accion" in df_logs.columns else 0
}])

with pd.ExcelWriter(log_path, engine="openpyxl") as writer:
    df_logs.to_excel(writer, sheet_name="logs", index=False)
    resumen.to_excel(writer, sheet_name="resumen", index=False)

print("\nProceso completado.")
print(f"Carpeta salida: {output_dir}")
print(f"Reporte logs: {log_path}")
