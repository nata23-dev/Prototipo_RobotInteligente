r"""Mide la geometría de agarre con la MISMA visión de la app (rotación, ajustes y perfil HSV).

Uso (desde la carpeta del proyecto, con la app CERRADA):
    cd 03_Codigos_Fuente\05_Integracion_del_Sistema
    python tools\medicion\medir_agarre_app.py
Solo lee la cámara y la configuración: no mueve el robot ni escribe archivos de configuración.
Guarda imágenes anotadas en logs/medicion_agarre_<fecha>/ (fuera de Git).
"""
import math
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

repo = Path.cwd()
sys.path.insert(0, str(repo))

import cv2  # noqa: E402

from ai.perception import create_perception  # noqa: E402
from app.config import load  # noqa: E402
from app.models import Frame  # noqa: E402

CAPTURAS = 5


def cuadro_fresco(url):
    """Abre la cámara, descarta cuadros viejos y devuelve uno actual.

    Se abre y se cierra en cada captura: si la conexión queda abierta mientras se
    espera el Enter, OpenCV acumula cuadros viejos y se mediría una escena pasada.
    """
    cap = cv2.VideoCapture(url)
    try:
        if not cap.isOpened():
            return None
        for _ in range(3):
            cap.read()
        ok, img = cap.read()
        return img if ok else None
    finally:
        cap.release()


def medir(url, percepcion, grip_roi, carpeta, etiqueta, n):
    filas = []
    while len(filas) < n:
        r = input(f"[{etiqueta} {len(filas) + 1}/{n}] Enter = capturar, c = cancelar: ").strip().lower()
        if r == "c":
            raise SystemExit("Cancelado.")
        img = cuadro_fresco(url)
        if img is None:
            print("  No llegó imagen de la cámara. ¿La app está cerrada y el Wi-Fi conectado?")
            continue
        res = percepcion.process(Frame(id=len(filas), received_at=time.time(), image=img,
                                       generation=f"medir-{etiqueta}"))
        h, w = res.normalized.shape[:2]
        rojos = [o for o in res.observation.objects if o.color == "rojo"]
        nombre = carpeta / f"{etiqueta}_{len(filas) + 1:02d}.png"
        cv2.imwrite(str(nombre), res.overlay)
        if not rojos:
            print(f"  No se detectó rojo con el perfil de la app (imagen: {nombre.name}). "
                  "Ajusta la luz o la posición y repite.")
            continue
        o = max(rojos, key=lambda d: d.area_ratio)
        cx, cy = o.centroid
        nx, ny = cx / w, cy / h
        rx, ry, rw, rh = grip_roi
        dentro = rx <= nx <= rx + rw and ry <= ny <= ry + rh
        fila = {"cx_norm": nx, "cy_norm": ny, "size_norm": math.sqrt(o.area_ratio),
                "crop_px": int(min(o.box[2], o.box[3])), "en_zona_agarre": dentro}
        filas.append(fila)
        print(f"  OK: cx={nx:.3f}  cy={ny:.3f}  size_norm={fila['size_norm']:.3f}  "
              f"lado_min={fila['crop_px']} px  en_zona_agarre={'sí' if dentro else 'NO'}")
    return filas


def resumen(etiqueta, filas):
    cxs = [f["cx_norm"] for f in filas]
    ss = [f["size_norm"] for f in filas]
    print(f"\n{etiqueta}: cx mediana={statistics.median(cxs):.3f} (rango {min(cxs):.3f}–{max(cxs):.3f}) · "
          f"size_norm mediana={statistics.median(ss):.3f} (rango {min(ss):.3f}–{max(ss):.3f}) · "
          f"en zona de agarre {sum(f['en_zona_agarre'] for f in filas)}/{len(filas)} · "
          f"lado mínimo {min(f['crop_px'] for f in filas)} px")


def main():
    cfg = load()
    vision = cfg["vision"]
    url = cfg.get("camera_url")
    print(f"Rotación de la app: {vision.get('rotation')}° · colores: {vision.get('enabled_colors')}")
    print(f"Zona de agarre (x, y, ancho, alto): {vision.get('grip_roi')}")
    if cuadro_fresco(url) is None:
        raise SystemExit("No se pudo abrir la cámara. Cierra la app y revisa el Wi-Fi.")
    carpeta = repo / "logs" / f"medicion_agarre_{datetime.now():%Y%m%d_%H%M}"
    carpeta.mkdir(parents=True, exist_ok=True)
    percepcion = create_perception(vision)
    grip_roi = tuple(vision.get("grip_roi") or (0.0, 0.0, 1.0, 1.0))
    print("\nPOSICIÓN A: figura roja en la punta de la garra abierta (base 75°). Retira la mano.")
    a = medir(url, percepcion, grip_roi, carpeta, "garra", CAPTURAS)
    print("\nPOSICIÓN B: figura roja a unos 50 cm, de frente, completa en la imagen.")
    b = medir(url, percepcion, grip_roi, carpeta, "lejos", CAPTURAS)
    resumen("GARRA", a)
    resumen("LEJOS", b)
    print("\nValores propuestos (NO se escribieron en ningún archivo):")
    print(f"  x_target       = {statistics.median(f['cx_norm'] for f in a):.3f}")
    print(f"  size_norm_grip = {statistics.median(f['size_norm'] for f in a):.3f}")
    print(f"  size_norm_far  = {statistics.median(f['size_norm'] for f in b):.3f}")
    print(f"Imágenes anotadas en: {carpeta}")


if __name__ == "__main__":
    main()
