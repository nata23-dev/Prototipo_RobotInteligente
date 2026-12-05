r"""Mide el PUNTO DE EMPUJE del último tramo con la MISMA visión de la app.

El punto de empuje es el último lugar, delante de la garra abierta, donde la
cámara todavía ve la pieza COMPLETA (una sola mancha que no toca el borde). Ahí
se miden ``x_target``, ``size_norm_grip`` y ``grip_roi`` cuando
``grip.final_push_ms`` está definido.

Uso (desde la carpeta de la app, con la app CERRADA: la cámara acepta un solo cliente):
    cd 03_Codigos_Fuente\05_Integracion_del_Sistema
    ..\..\.venv\Scripts\python.exe tools\medicion\medir_punto_empuje.py [--color rojo]

Solo lee la cámara y la configuración: NO mueve el robot ni escribe archivos de
configuración. Usa la rotación, el espejo, los ajustes y el perfil HSV de la app, y
reabre la cámara en cada medición para no medir un cuadro viejo. Guarda las imágenes
anotadas en logs/medicion_empuje_<fecha>/ (fuera de Git).
"""
import argparse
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

BORDE_PX = 3  # la caja a menos de 3 px del borde = la pieza toca el borde (sale cortada)
ROI_FACTOR = 1.6  # grip_roi sugerido: 1,6 veces la caja de la pieza, centrado en ella
COLORES = ("rojo", "verde", "azul")


def cuadro_fresco(url):
    """Abre la cámara, descarta cuadros viejos y devuelve uno actual (se cierra siempre)."""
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


def toca_borde(box, w, h, margen=BORDE_PX):
    """``True`` si la caja (x, y, ancho, alto) está a menos de ``margen`` px del borde."""
    x, y, bw, bh = box
    return x < margen or y < margen or x + bw > w - margen or y + bh > h - margen


def roi_sugerida(box, w, h, factor=ROI_FACTOR):
    """ROI normalizada (x, y, ancho, alto) de ``factor`` veces la caja, centrada en ella
    y recortada a la imagen."""
    x, y, bw, bh = box
    cx, cy = x + bw / 2.0, y + bh / 2.0
    rw, rh = bw * factor, bh * factor
    x0, y0 = max(0.0, cx - rw / 2.0), max(0.0, cy - rh / 2.0)
    x1, y1 = min(float(w), cx + rw / 2.0), min(float(h), cy + rh / 2.0)
    return (round(x0 / w, 3), round(y0 / h, 3), round((x1 - x0) / w, 3), round((y1 - y0) / h, 3))


def evaluar(objetos, color, w, h):
    """Resumen de una imagen: manchas del color, la mayor y si el punto es válido."""
    manchas = [o for o in objetos if o.color == color]
    if not manchas:
        return {"manchas": 0, "valido": False}
    o = max(manchas, key=lambda d: d.area_ratio)
    cx, cy = o.centroid
    borde = toca_borde(o.box, w, h)
    return {
        "manchas": len(manchas),
        "cx": cx / w,
        "cy": cy / h,
        "size_norm": math.sqrt(o.area_ratio),
        "toca_borde": borde,
        "box": tuple(o.box),
        "valido": len(manchas) == 1 and not borde,
    }


def medir(url, percepcion, color, carpeta):
    filas = []
    n = 0
    while True:
        r = input(f"[medición {n + 1}] Enter = capturar, f = terminar, c = cancelar: ")
        r = r.strip().lower()
        if r == "c":
            raise SystemExit("Cancelado. No se escribió nada.")
        if r == "f":
            return filas
        img = cuadro_fresco(url)
        if img is None:
            print("  No llegó imagen de la cámara. ¿La app está cerrada y el Wi-Fi conectado?")
            continue
        n += 1
        res = percepcion.process(Frame(id=n, received_at=time.time(), image=img,
                                       generation="medir-empuje"))
        h, w = res.normalized.shape[:2]
        fila = evaluar(res.observation.objects, color, w, h)
        overlay = res.overlay.copy()
        if fila["manchas"]:
            x, y, bw, bh = fila["box"]
            tono = (0, 200, 0) if fila["valido"] else (0, 0, 255)
            cv2.rectangle(overlay, (int(x), int(y)), (int(x + bw), int(y + bh)), tono, 2)
            texto = "PUNTO VALIDO" if fila["valido"] else "NO VALIDO"
            cv2.putText(overlay, texto, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, tono, 2,
                        cv2.LINE_AA)
        nombre = carpeta / f"empuje_{n:02d}.png"
        cv2.imwrite(str(nombre), overlay)
        if not fila["manchas"]:
            print(f"  Manchas de {color}: 0. No se detectó la pieza ({nombre.name}). "
                  "Ajusta la luz o la posición y repite.")
            continue
        print(f"  Manchas de {color}: {fila['manchas']} · cx={fila['cx']:.3f} · "
              f"cy={fila['cy']:.3f} · size_norm={fila['size_norm']:.3f} · "
              f"toca el borde: {'SÍ' if fila['toca_borde'] else 'no'}")
        if fila["valido"]:
            print(f"  PUNTO VÁLIDO (una mancha que no toca el borde) · imagen {nombre.name}")
            fila["w"], fila["h"] = w, h
            filas.append(fila)
        else:
            motivo = ("la pieza toca el borde (sale cortada)" if fila["toca_borde"]
                      else f"{fila['manchas']} manchas (la pieza se ve partida)")
            print(f"  NO válido: {motivo}. Aleja la pieza en línea recta y repite.")


def sugerir(filas):
    x_target = statistics.median(f["cx"] for f in filas)
    size_grip = statistics.median(f["size_norm"] for f in filas)
    central = min(filas, key=lambda f: abs(f["size_norm"] - size_grip))
    roi = roi_sugerida(central["box"], central["w"], central["h"])
    return x_target, size_grip, roi


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--color", choices=COLORES, default="rojo")
    args = parser.parse_args(argv)
    cfg = load()
    vision = cfg["vision"]
    url = cfg.get("camera_url")
    print(f"Rotación de la app: {vision.get('rotation')}° · espejo horizontal: "
          f"{vision.get('flip_horizontal')} · color medido: {args.color}")
    print(f"Zona de agarre actual (x, y, ancho, alto): {vision.get('grip_roi')}")
    if cuadro_fresco(url) is None:
        raise SystemExit("No se pudo abrir la cámara. Cierra la app y revisa el Wi-Fi.")
    carpeta = repo / "logs" / f"medicion_empuje_{datetime.now():%Y%m%d_%H%M}"
    carpeta.mkdir(parents=True, exist_ok=True)
    percepcion = create_perception(vision)
    print("\nBase en 75°, garra abierta (60°). Pon la pieza en el punto de empuje y retira la "
          "mano. Toma al menos 3 mediciones VÁLIDAS y escribe f para terminar.")
    filas = medir(url, percepcion, args.color, carpeta)
    print(f"\nImágenes anotadas en: {carpeta}")
    if not filas:
        raise SystemExit("Sin mediciones válidas: no hay valores que sugerir.")
    if len(filas) < 3:
        print(f"Aviso: solo {len(filas)} mediciones válidas (se recomiendan 3).")
    x_target, size_grip, roi = sugerir(filas)
    print("\nValores sugeridos EN EL PUNTO DE EMPUJE (NO se escribieron en ningún archivo):")
    print(f"  x_target       = {x_target:.3f}")
    print(f"  size_norm_grip = {size_grip:.3f}")
    print(f"  grip_roi       = [{roi[0]}, {roi[1]}, {roi[2]}, {roi[3]}]  (x, y, ancho, alto)")
    print("\nCómo copiarlos:")
    print("  1. grip_roi: en la app, Configuración > Visión artificial > «Región de agarre y "
          "seguimiento visual» (X, Y, Ancho y Alto normalizados) y Guardar.")
    print("  2. x_target y size_norm_grip: en autonomy.local.json, sección \"grip\" "
          "(size_norm_far debe seguir siendo menor que size_norm_grip).")
    print("  3. grip.final_push_ms: el tiempo calculado con la tabla de pulsos (50–200 ms), "
          "comprobado antes en la pestaña Manual.")


if __name__ == "__main__":
    main()
