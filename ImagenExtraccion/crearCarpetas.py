import os
import re
import shutil

# INPUT: carpetas donde ya tienes las imagenes (formato MARCA_MODELO_NUMERO.webp)
sources = [
    r"NuevasImagenesCompara2026_SINPLACA",
    r"ImagenesSimilares_sinPlaca",
]

# OUTPUT: aqui pones la ruta completa donde quieres que se cree COMPARATUSIMAGENES
# Ejemplo Windows:
# dest_parent = r"D:\EuroMotors\EXPORTS"
dest_parent = r"D:\EuroMotors"

dest_root = os.path.join(dest_parent, "COMPARATUSIMAGENES")

# Si True: mueve archivos. Si False: copia archivos.
MOVE_FILES = False

ALLOWED_EXT = {".webp", ".jpg", ".jpeg", ".png"}

# Prioridad: si existe en varias sources, se queda con la primera
PRIORITY_FIRST_WINS = True

os.makedirs(dest_root, exist_ok=True)

def safe_folder(s: str) -> str:
    s = str(s).strip()
    s = re.sub(r"[^\w\-]", "_", s)
    s = re.sub(r"_+", "_", s)
    return s.strip("_") or "UNKNOWN"

def parse_filename(filename: str):
    # Espera: MARCA_MODELO_NUMERO.ext
    name, ext = os.path.splitext(filename)
    if ext.lower() not in ALLOWED_EXT:
        return None

    parts = name.split("_")
    if len(parts) < 3:
        return None

    numero = parts[-1]
    marca = parts[0]
    modelo = "_".join(parts[1:-1])

    if not numero.isdigit():
        return None

    return marca, modelo, numero, ext.lower()

seen = set()

for src in sources:
    if not os.path.isdir(src):
        print(f"No existe la carpeta fuente: {src}")
        continue

    for fn in os.listdir(src):
        parsed = parse_filename(fn)
        if not parsed:
            continue

        marca, modelo, numero, ext = parsed

        marca_dir = safe_folder(marca)
        modelo_dir = safe_folder(modelo)

        dst_dir = os.path.join(dest_root, marca_dir, modelo_dir)
        os.makedirs(dst_dir, exist_ok=True)

        src_path = os.path.join(src, fn)
        dst_path = os.path.join(dst_dir, fn)

        key = (marca_dir, modelo_dir, fn)

        if PRIORITY_FIRST_WINS and key in seen:
            continue

        if os.path.exists(dst_path):
            if PRIORITY_FIRST_WINS:
                seen.add(key)
                continue
            else:
                base, ext2 = os.path.splitext(fn)
                k = 2
                while True:
                    alt = f"{base}__DUP{k}{ext2}"
                    alt_path = os.path.join(dst_dir, alt)
                    if not os.path.exists(alt_path):
                        dst_path = alt_path
                        break
                    k += 1

        try:
            if MOVE_FILES:
                shutil.move(src_path, dst_path)
            else:
                shutil.copy2(src_path, dst_path)
            seen.add(key)
        except Exception as e:
            print(f"Error copiando/moviendo {src_path} -> {dst_path}: {e}")

print(f"Listo. Salida en: {dest_root}")
