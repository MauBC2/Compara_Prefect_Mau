import os
import glob
from pathlib import Path

import torch
import layoutparser as lp
from pdf2image import convert_from_path
import numpy as np
import fitz  # PyMuPDF


# =========================================================
# CONFIG
# =========================================================
PDF_DIR = r"D:\EuroMotors\PrefectCompara\PDFRecortar\PDFS_RAW"
POPPLER_PATH = r"D:\Poppler\Library\bin"

CONFIG_PATH = r"D:\EuroMotors\PrefectCompara\PDFRecortar\models\TableBank\faster_rcnn_R_50_FPN_3x\config.yml"
MODEL_PATH  = r"D:\EuroMotors\PrefectCompara\PDFRecortar\models\TableBank\faster_rcnn_R_50_FPN_3x\model_final.pth"

OUT_DIR = r"D:\EuroMotors\PrefectCompara\PDFRecortar\PDFS_CUT"

DPI = 300
SCORE = 0.4

# Solo para LOGS (no genera pngs). Si lo pones True, guardara una imagen por pagina con bbox dibujadas.
SAVE_DEBUG_IMAGES = False
DEBUG_IMG_DIR = r"D:\EuroMotors\PrefectCompara\PDFRecortar\IMAGES_DEBUG"


# =========================================================
# UTILS
# =========================================================
def ensure_dir(p: str) -> None:
    os.makedirs(p, exist_ok=True)

def log(msg: str) -> None:
    print(msg, flush=True)

def build_table_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    log(f"[INIT] CUDA disponible: {torch.cuda.is_available()} | device={device}")

    model = lp.Detectron2LayoutModel(
        config_path=CONFIG_PATH,
        model_path=MODEL_PATH,
        label_map={0: "Table"},
        extra_config=["MODEL.ROI_HEADS.SCORE_THRESH_TEST", SCORE],
        device=device,
    )
    return model

def detect_tables_in_pdf(pdf_path: str, model):
    """
    Retorna:
    - pages_with_tables: lista 0-based de paginas con al menos 1 tabla
    - tables_by_page: dict {page_idx_0based: [ (x1,y1,x2,y2), ... ] } en pixeles de la imagen renderizada
    """
    log(f"\n[PDF] Procesando: {pdf_path}")
    pages = convert_from_path(pdf_path, dpi=DPI, poppler_path=POPPLER_PATH)
    log(f"[PDF] Paginas renderizadas: {len(pages)} (dpi={DPI})")

    pages_with_tables = []
    tables_by_page = {}

    for i, pil_img in enumerate(pages):
        page_num = i + 1
        img = np.array(pil_img)[:, :, ::-1]  # BGR
        h, w = img.shape[:2]

        layout = model.detect(img)
        tables = [b for b in layout if b.type == "Table"]

        if tables:
            pages_with_tables.append(i)
            tables_by_page[i] = []
            log(f"[HIT] Pagina {page_num}: tablas={len(tables)} | size_px=({w}x{h})")

            for t_idx, t in enumerate(tables, start=1):
                x1, y1, x2, y2 = map(float, t.coordinates)
                tables_by_page[i].append((x1, y1, x2, y2))
                log(f"      - Tabla {t_idx}: bbox_px=({x1:.1f},{y1:.1f},{x2:.1f},{y2:.1f})")

            if SAVE_DEBUG_IMAGES:
                ensure_dir(DEBUG_IMG_DIR)
                dbg = img.copy()
                for (x1, y1, x2, y2) in tables_by_page[i]:
                    x1i, y1i, x2i, y2i = map(int, [x1, y1, x2, y2])
                    cv2 = __import__("cv2")
                    cv2.rectangle(dbg, (x1i, y1i), (x2i, y2i), (0, 255, 0), 3)

                pdf_name = Path(pdf_path).stem
                out_img = os.path.join(DEBUG_IMG_DIR, f"{pdf_name}_p{page_num}.png")
                __import__("cv2").imwrite(out_img, dbg)
                log(f"[DBG] Imagen debug guardada: {out_img}")
        else:
            log(f"[MISS] Pagina {page_num}: tablas=0")

    return pages_with_tables, tables_by_page

def export_pages_only(pdf_path: str, out_pdf_path: str, pages_0based):
    src = fitz.open(pdf_path)
    out = fitz.open()

    for pno in pages_0based:
        out.insert_pdf(src, from_page=pno, to_page=pno)

    ensure_dir(str(Path(out_pdf_path).parent))
    out.save(out_pdf_path)
    out.close()
    src.close()

def process_all_pdfs():
    ensure_dir(OUT_DIR)
    if SAVE_DEBUG_IMAGES:
        ensure_dir(DEBUG_IMG_DIR)

    model = build_table_model()

    pdf_paths = sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
    if not pdf_paths:
        log(f"[WARN] No se encontraron PDFs en: {PDF_DIR}")
        return

    log(f"[INIT] PDFs encontrados: {len(pdf_paths)}")

    for pdf_path in pdf_paths:
        pages, tables_by_page = detect_tables_in_pdf(pdf_path, model)

        pdf_name = Path(pdf_path).stem
        out_pdf = os.path.join(OUT_DIR, f"{pdf_name}_tables_pages_only.pdf")

        if not pages:
            log(f"[RESULT] {pdf_name}: 0 paginas con tablas -> NO se genera PDF")
            continue

        log(f"[RESULT] {pdf_name}: paginas con tablas (1-based) = {[p+1 for p in pages]}")
        log(f"[INFO] Preview recortes (bboxes) por pagina detectada:")
        for pno in pages:
            log(f"       Pagina {pno+1}: {len(tables_by_page.get(pno, []))} bboxes")

        export_pages_only(pdf_path, out_pdf, pages)
        log(f"[SAVE] PDF guardado: {out_pdf}")

if __name__ == "__main__":
    process_all_pdfs()