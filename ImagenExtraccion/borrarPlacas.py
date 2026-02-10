import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from ultralytics import YOLO
import cv2
import numpy as np
import os
from PIL import Image
import shutil

# === CONFIGURACION ===
model_path = r"D:\EuroMotors\ImagenesVertex\runs\detect\train5\weights\best.pt"
input_folder = r"D:\EuroMotors\ImagenesVertex\ImagenesSimilares"
output_folder = r"D:\EuroMotors\ImagenesVertex\ImagenesSimilares_sinPlaca"
no_detect_folder = r"D:\EuroMotors\ImagenesVertex\ImagenesSimilares_sindetectar"

# Crear carpetas si no existen
os.makedirs(output_folder, exist_ok=True)
os.makedirs(no_detect_folder, exist_ok=True)

# Cargar modelo YOLO entrenado
model = YOLO(model_path)

for file in os.listdir(input_folder):
    if not file.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        continue

    path = os.path.join(input_folder, file)
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)

    if img is None:
        continue

    # Si la imagen tiene transparencia (4 canales)
    has_alpha = img.shape[2] == 4
    if has_alpha:
        alpha = img[:, :, 3]  # guarda el canal alfa
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    else:
        img_rgb = img
        alpha = None

    # Deteccion de placas
    results = model(img_rgb, conf=0.4)
    r = results[0]

    # Si no se detectan placas, mover la imagen a la carpeta "no_detectadas"
    if len(r.boxes) == 0:
        print(f"⚠️ No se detectaron placas en {file}")
        shutil.copy(path, os.path.join(no_detect_folder, file))
        continue

    # Si hay detecciones, tapar con blanco
    roi_margin = 0.95
    for box in r.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])

        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        w, h = x2 - x1, y2 - y1
        new_w, new_h = int(w * roi_margin), int(h * roi_margin)

        x1 = max(cx - new_w // 2, 0)
        y1 = max(cy - new_h // 2, 0)
        x2 = min(cx + new_w // 2, img_rgb.shape[1])
        y2 = min(cy + new_h // 2, img_rgb.shape[0])

        img_rgb[y1:y2, x1:x2] = [255, 255, 255]

    # Guardar la imagen editada (manteniendo transparencia si existe)
    if has_alpha:
        img_bgra = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2BGRA)
        img_bgra[:, :, 3] = alpha
        img_pil = Image.fromarray(cv2.cvtColor(img_bgra, cv2.COLOR_BGRA2RGBA))
        img_pil.save(os.path.join(output_folder, file), format="PNG")
    else:
        cv2.imwrite(os.path.join(output_folder, file), img_rgb)

    print(f"✅ {file} procesada")

print("\n🎉 Proceso finalizado.")
print(f"🧾 Imágenes sin detección movidas a: {no_detect_folder}")
print(f"🖼️ Imágenes editadas guardadas en: {output_folder}")
