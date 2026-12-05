r"""Mide el tamaño aparente del ArUco con la MISMA visión de la app (rotación y espejo incluidos).

Uso (con la app CERRADA y el robot desarmado; el robot se coloca A MANO):
    cd 03_Codigos_Fuente\05_Integracion_del_Sistema
    python tools\medicion\medir_aruco_app.py
Solo lee la cámara y la configuración: no mueve el robot ni escribe la configuración.
Guarda imágenes anotadas en logs/medicion_aruco_<fecha>/ (fuera de Git).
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
    """Abre la cámara, descarta cuadros viejos y devuelve uno actual."""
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


def medir(url, percepcion, carpeta, etiqueta, n):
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
                                       generation=f"aruco-{etiqueta}"))
        h, w = res.normalized.shape[:2]
        nombre = carpeta / f"{etiqueta}_{len(filas) + 1:02d}.png"
        cv2.imwrite(str(nombre), res.overlay)
        marcas = [m for m in res.observation.markers if m.valid]
        if not marcas:
            print(f"  No se detectó ningún ArUco (imagen: {nombre.name}). Revisa luz, distancia "
                  "o que la hoja esté plana y completa en la imagen.")
            continue
        m = max(marcas, key=lambda k: k.apparent_size)
        size = m.apparent_size / math.sqrt(w * h)
        cx = m.center[0] / w
        filas.append({"id": m.id, "size_norm": size, "cx": cx})
        otros = ", ".join(str(k.id) for k in marcas if k is not m)
        print(f"  OK: ArUco id={m.id}  size_norm={size:.3f}  cx={cx:.3f}"
              + (f"  (también se ven: {otros})" if otros else ""))
    return filas


def main():
    cfg = load()
    vision = cfg["vision"]
    url = cfg.get("camera_url")
    print(f"Rotación: {vision.get('rotation')}° · espejo horizontal: {vision.get('flip_horizontal')}")
    if cuadro_fresco(url) is None:
        raise SystemExit("No se pudo abrir la cámara. Cierra la app y revisa el Wi-Fi.")
    carpeta = repo / "logs" / f"medicion_aruco_{datetime.now():%Y%m%d_%H%M}"
    carpeta.mkdir(parents=True, exist_ok=True)
    percepcion = create_perception(vision)
    print("\nPOSICIÓN LEJOS: base a 35°. Robot en el punto MÁS LEJANO desde el que debe empezar "
          "a ir a la estación, mirando de frente a su ArUco.")
    lejos = medir(url, percepcion, carpeta, "lejos", CAPTURAS)
    print("\nPOSICIÓN DEPÓSITO: base a 35°. Robot JUSTO donde debe soltar la pieza, frente al "
          "mismo ArUco.")
    dep = medir(url, percepcion, carpeta, "deposito", CAPTURAS)
    far = statistics.median(f["size_norm"] for f in lejos)
    deposit = statistics.median(f["size_norm"] for f in dep)
    print(f"\nLEJOS:    size_norm mediana={far:.3f} (rango {min(f['size_norm'] for f in lejos):.3f}"
          f"–{max(f['size_norm'] for f in lejos):.3f}) · ids {sorted({f['id'] for f in lejos})}")
    print(f"DEPÓSITO: size_norm mediana={deposit:.3f} (rango {min(f['size_norm'] for f in dep):.3f}"
          f"–{max(f['size_norm'] for f in dep):.3f}) · ids {sorted({f['id'] for f in dep})}")
    if deposit <= far:
        print("AVISO: el depósito debe verse MÁS GRANDE que lejos. Revisa las posiciones.")
    print("\nValores propuestos (NO se escribieron en ningún archivo):")
    print(f"  marker_size_norm_far     = {far:.3f}")
    print(f"  marker_size_norm_deposit = {deposit:.3f}")
    print(f"Imágenes anotadas en: {carpeta}")


if __name__ == "__main__":
    main()
