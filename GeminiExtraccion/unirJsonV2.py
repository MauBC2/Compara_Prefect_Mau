import os
import json

# =========================================================
# CONFIGURACION
# =========================================================

ROOT_DIR = os.path.join(os.getcwd(), "UltimoHilux")

# =========================================================
# UTILIDADES
# =========================================================

def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# =========================================================
# MERGE PLANO
# =========================================================

def merge_items(base, extra):
    """
    Merge campo a campo, sin 'campos'
    - si no existe -> agrega
    - si existe y base es None -> reemplaza
    - si ambos tienen valor -> conserva base
    """
    for k, v in extra.items():
        if k in ("marca", "modelo", "version"):
            continue

        if k not in base:
            base[k] = v
        else:
            if base[k] is None and v is not None:
                base[k] = v

# =========================================================
# PROCESO PRINCIPAL
# =========================================================
def norm(s):
    if s is None:
        return None
    return (
        s.strip()
         .upper()
         .replace("  ", " ")
    )


def make_key(item):
    return (
        norm(item.get("marca")),
        norm(item.get("modelo")),
        norm(item.get("version"))
    )


def unir_p1_p2_por_marca(marca_dir):
    archivos = os.listdir(marca_dir)

    p1_file = next((f for f in archivos if f.endswith("_p1.json")), None)
    p2_file = next((f for f in archivos if f.endswith("_p2.json")), None)

    if not p1_file or not p2_file:
        print(f"Saltando {marca_dir}: no se encontro p1 o p2")
        return

    data_p1 = load_json(os.path.join(marca_dir, p1_file))
    data_p2 = load_json(os.path.join(marca_dir, p2_file))

    # ---- INDEXAR P2 POR CLAVE ----
    index_p2 = {}
    for item in data_p2:
        key = make_key(item)
        index_p2[key] = item

    usadas_p2 = set()
    final = []

    # ---- RECORRER P1 ----
    for item_p1 in data_p1:
        key = make_key(item_p1)
        base = dict(item_p1)

        extra = index_p2.get(key)
        if extra:
            merge_items(base, extra)
            usadas_p2.add(key)
        else:
            print(
                f"--- [{os.path.basename(marca_dir)}] "
                f"NO ENCONTRADO EN P2 -> "
                f"MODELO={item_p1.get('modelo')} | VERSION={item_p1.get('version')}"
            )

        final.append(base)

    # ---- DETECTAR SOBRANTES EN P2 ----
    for key, item_p2 in index_p2.items():
        if key not in usadas_p2:
            print(
                f"⚠️ [{os.path.basename(marca_dir)}] "
                f"SOBRA EN P2 (NO ESTA EN P1) -> "
                f"MODELO={item_p2.get('modelo')} | VERSION={item_p2.get('version')}"
            )

    if not final:
        print(f"{marca_dir}: sin datos finales")
        return

    marca = final[0].get("marca", "MARCA")
    output_file = f"{marca}_extraccion_datos_FINAL.json"
    output_path = os.path.join(marca_dir, output_file)

    save_json(output_path, final)
    print(f"Generado: {output_path}")

# =========================================================
# EJECUCION
# =========================================================

def main():
    for marca in os.listdir(ROOT_DIR):
        marca_path = os.path.join(ROOT_DIR, marca)

        if not os.path.isdir(marca_path):
            continue

        unir_p1_p2_por_marca(marca_path)

    print("Proceso finalizado")

if __name__ == "__main__":
    main()
