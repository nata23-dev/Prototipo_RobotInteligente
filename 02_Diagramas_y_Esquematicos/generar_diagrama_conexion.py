#!/usr/bin/env python3
"""Genera el diagrama de conexión eléctrica del Robot Inteligente 4WD (SVG editable).

Pines tomados de firmware/Robot4WD_Firmware_V1/Robot4WD_Firmware_V1.ino (1.0.0 / API 1):
  MOTOR_PINS = {{26,25},{33,32},{13,12},{14,27}}  // FL FR RL RR
  SERVO_PINS = {21,18}                            // garra, base
La topología de alimentación sigue el esquema de referencia del kit y queda marcada
como pendiente de verificación física (nota 5 y 9 del diagrama).
"""
import sys

W, H = 1800, 1010
FONT = "Liberation Sans, Arial, Helvetica, sans-serif"

# Paleta
INK = "#1f2937"
SLATE = "#334155"
BODY = "#f8fafc"
RED = "#dc2626"
BLACK = "#111827"
ORANGE = "#f97316"
YELLOW = "#eab308"
GREEN = "#16a34a"
BLUE = "#2563eb"
PURPLE = "#9333ea"
GRAY = "#6b7280"
WHITE_W = "#d1d5db"
BROWN = "#92400e"
TEAL = "#0f766e"
WARN = "#b45309"

out = []


def add(s):
    out.append(s)


def text(x, y, s, size=12, weight="normal", anchor="start", fill=INK, rotate=None, italic=False):
    tr = f' transform="rotate({rotate} {x} {y})"' if rotate is not None else ""
    st = ' font-style="italic"' if italic else ""
    add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'text-anchor="{anchor}" fill="{fill}"{st}{tr}>{s}</text>')


def wire(points, color, width=2.6, dash=None, outline=False):
    d = "M" + " L".join(f"{x} {y}" for x, y in points)
    da = f' stroke-dasharray="{dash}"' if dash else ""
    if outline:
        add(f'<path d="{d}" fill="none" stroke="{GRAY}" stroke-width="{width + 1.6}" '
            f'stroke-linejoin="round" stroke-linecap="round"{da}/>')
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
        f'stroke-linejoin="round" stroke-linecap="round"{da}/>')


def dot(x, y, color=INK, r=3.6):
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')


def pin(x, y, color=INK):
    add(f'<circle cx="{x}" cy="{y}" r="4.2" fill="#ffffff" stroke="{color}" stroke-width="1.8"/>')


def block(x, y, w, h, title, fill=BODY, head=SLATE, head_h=26, sub=None, off=0):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" '
        f'stroke="{SLATE}" stroke-width="2"/>')
    if off == 0:
        add(f'<path d="M{x} {y + head_h} V{y + 6} a6 6 0 0 1 6 -6 H{x + w - 6} a6 6 0 0 1 6 6 V{y + head_h} Z" '
            f'fill="{head}"/>')
    else:
        add(f'<rect x="{x}" y="{y + off}" width="{w}" height="{head_h}" fill="{head}"/>')
    text(x + 10, y + off + 18, title, 13, "bold", fill="#ffffff")
    if sub:
        text(x + w / 2, y + h - 8, sub, 10.5, anchor="middle", fill=GRAY, italic=True)


# ------------------------------------------------------------------ cabecera
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
    f'font-family="{FONT}">')
add(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
add(f'<rect x="8" y="8" width="{W - 16}" height="{H - 16}" fill="none" stroke="{SLATE}" stroke-width="1.5"/>')
text(40, 52, "Diagrama de conexión eléctrica — Robot Inteligente 4WD", 26, "bold", fill=SLATE)
text(40, 76, "ESP32 principal · ESP32-CAM · 2 × L298N · 4 motores DC con ruedas Mecanum · 2 servomotores (garra y base)", 14, fill=GRAY)

# ------------------------------------------------------------------ U1 ESP32
U1x, U1y, U1w, U1h = 640, 92, 360, 298
block(U1x, U1y, U1w, U1h, "U1 · ESP32 Dev Module + placa de expansión")
text(U1x + 180, U1y + 64, "Firmware Robot4WD 1.0.0 / API 1", 12, anchor="middle", fill=GRAY)
text(U1x + 180, U1y + 82, "Wi-Fi AP + STA", 11, anchor="middle", fill=GRAY)
text(U1x + 180, U1y + 100, "VIN por J1 (jack DC 6,5–16 V)", 11, anchor="middle", fill=GRAY)
# USB
add(f'<rect x="{U1x - 16}" y="296" width="16" height="30" rx="2" fill="#e5e7eb" stroke="{SLATE}" stroke-width="1.5"/>')
text(U1x - 22, 308, "USB", 11, "bold", anchor="end")
text(U1x - 22, 322, "(solo programación)", 10, anchor="end", fill=GRAY)

# pines inferiores (GPIO a drivers + alimentación)
bottom_pins = [
    (660, "GPIO26", ORANGE), (690, "GPIO25", YELLOW), (720, "GPIO33", GREEN), (750, "GPIO32", BLUE),
    (795, "VIN +", RED), (825, "GND", BLACK),
    (870, "GPIO13", PURPLE), (900, "GPIO12", GRAY), (930, "GPIO14", WHITE_W), (960, "GPIO27", BROWN),
]
for x, name, c in bottom_pins:
    pin(x, U1y + U1h, c if c != WHITE_W else GRAY)
    text(x + 4, U1y + U1h - 10, name, 11, "bold", rotate=-90)

# pines derechos (headers de servo S/V/G)
right_pins = [
    (130, "GPIO21 (S)", ORANGE), (155, "5 V (V)", RED), (180, "GND (G)", BLACK),
    (250, "GPIO18 (S)", ORANGE), (275, "5 V (V)", RED), (300, "GND (G)", BLACK),
]
for y, name, c in right_pins:
    pin(U1x + U1w, y, c)
    text(U1x + U1w - 10, y + 4, name, 11, "bold", anchor="end")

# ------------------------------------------------------------------ U4 ESP32-CAM
U4x, U4y, U4w, U4h = 60, 92, 240, 208
block(U4x, U4y, U4w, U4h, "U4 · ESP32-CAM (OV5640)")
text(U4x + U4w / 2, U4y + 120, "Solo alimentación por cable", 12, anchor="middle", fill=GRAY)
text(U4x + U4w / 2, U4y + 138, "Datos y video por Wi-Fi", 12, anchor="middle", fill=GRAY)
pin(U4x, 170, BLACK); text(U4x + 10, 174, "GND", 11, "bold")
pin(U4x, 210, RED); text(U4x + 10, 214, "5 V", 11, "bold")

# ------------------------------------------------------------------ servos
for (sy, name, sig_y, v_y, g_y, gp) in [
    (92, "SV1 · Servo garra", 130, 155, 180, "GPIO21"),
    (212, "SV2 · Servo base", 250, 275, 300, "GPIO18"),
]:
    block(1200, sy, 170, 112, name)
    for yy, lab, c in [(sig_y, "S (señal)", ORANGE), (v_y, "V (+5 V)", RED), (g_y, "G (GND)", BLACK)]:
        pin(1200, yy, c)
        text(1210, yy + 4, lab, 11, "bold")
    text(1285, sy + 104, "PWM 50 Hz · 500–2400 µs", 10, anchor="middle", fill=GRAY, italic=True)
    wire([(U1x + U1w, sig_y), (1200, sig_y)], ORANGE)
    wire([(U1x + U1w, v_y), (1200, v_y)], RED)
    wire([(U1x + U1w, g_y), (1200, g_y)], BLACK)

# ------------------------------------------------------------------ drivers
def driver(x, title, order, sub):
    y, w, h = 520, 240, 200
    block(x, y, w, h, title, off=34)
    text(x + w / 2, y + 140, sub, 11, anchor="middle", fill=GRAY)
    text(x + w / 2, y + 158, "ENA/ENB con puente (jumper):", 10.5, anchor="middle", fill=GRAY)
    text(x + w / 2, y + 172, "dirección sin regulación PWM", 10.5, anchor="middle", fill=GRAY)
    return y, w, h


# U2 (A) y U3 (B)
U2x, U3x = 250, 1030
dy, dw, dh = driver(U2x, "U2 · Driver L298N A (eje delantero)", None, "Canal 1: FL · Canal 2: FR")
driver(U3x, "U3 · Driver L298N B (eje trasero)", None, "Canal 1: RL · Canal 2: RR")


def driver_pins(x, in_xs, in_cols, out_left, out_right):
    # IN1..IN4 en el borde superior
    for i, (px, c) in enumerate(zip(in_xs, in_cols)):
        pin(px, 520, c if c != WHITE_W else GRAY)
        text(px, 540, f"IN{i + 1}", 11, "bold", anchor="middle")
    # puentes ENA / ENB
    for jx, lab in [(x + 20, "ENA"), (x + 220, "ENB")]:
        add(f'<rect x="{jx - 6}" y="513" width="12" height="14" fill="{YELLOW}" stroke="{SLATE}" stroke-width="1.4"/>')
        text(jx, 540, lab, 10, anchor="middle", fill=GRAY)
    # salidas OUT
    for yy, lab in [(600, out_left[0]), (640, out_left[1])]:
        pin(x, yy, TEAL); text(x + 10, yy + 4, lab, 11, "bold")
    for yy, lab in [(600, out_right[0]), (640, out_right[1])]:
        pin(x + 240, yy, TEAL); text(x + 230, yy + 4, lab, 11, "bold", anchor="end")


A_in = [300, 340, 380, 420]
A_col = [ORANGE, YELLOW, GREEN, BLUE]
B_in = [1080, 1120, 1160, 1200]
B_col = [PURPLE, GRAY, WHITE_W, BROWN]
driver_pins(U2x, A_in, A_col, ("OUT1", "OUT2"), ("OUT3", "OUT4"))
driver_pins(U3x, B_in, B_col, ("OUT1", "OUT2"), ("OUT3", "OUT4"))

# cableado GPIO -> IN (sin cruces)
a_s = [660, 690, 720, 750]
a_hy = [420, 440, 460, 480]
for s, t, hy, c in zip(a_s, A_in, a_hy, A_col):
    wire([(s, 390), (s, hy), (t, hy), (t, 520)], c, outline=(c == WHITE_W))
b_s = [870, 900, 930, 960]
b_hy = [480, 460, 440, 420]
for s, t, hy, c in zip(b_s, B_in, b_hy, B_col):
    wire([(s, 390), (s, hy), (t, hy), (t, 520)], c, outline=(c == WHITE_W))

# etiquetas de señal sobre los cables
for t, hy, lab in zip(A_in, a_hy, ["FL-1", "FL-2", "FR-1", "FR-2"]):
    text(t - 6, hy - 5, lab, 10, anchor="end", fill=GRAY)
for t, hy, lab in zip(B_in, b_hy, ["RL-1", "RL-2", "RR-1", "RR-2"]):
    text(t + 6, hy - 5, lab, 10, anchor="start", fill=GRAY)


# ------------------------------------------------------------------ motores
def motor(x, y, name, term_side, label, sub):
    add(f'<rect x="{x}" y="{y}" width="100" height="80" rx="8" fill="#fef3c7" stroke="{SLATE}" stroke-width="2"/>')
    add(f'<circle cx="{x + 50}" cy="{y + 40}" r="24" fill="#ffffff" stroke="{SLATE}" stroke-width="2"/>')
    text(x + 50, y + 47, "M", 20, "bold", anchor="middle", fill=SLATE)
    text(x + 50, y - 22, name, 12, "bold", anchor="middle")
    text(x + 50, y - 8, label, 10.5, anchor="middle", fill=GRAY)
    text(x + 50, y + 98, sub, 10, anchor="middle", fill=GRAY)
    tx = x + 100 if term_side == "right" else x
    for yy in (y + 20, y + 60):
        pin(tx, yy, TEAL)


motor(70, 580, "M1 · FL", "right", "rueda delantera izq.", "DC 3–6 V")
motor(570, 580, "M2 · FR", "left", "rueda delantera der.", "DC 3–6 V")
motor(850, 580, "M3 · RL", "right", "rueda trasera izq.", "DC 3–6 V")
motor(1350, 580, "M4 · RR", "left", "rueda trasera der.", "DC 3–6 V")
for (x0, x1) in [(250, 170), (490, 570), (1030, 950), (1270, 1350)]:
    wire([(x0, 600), (x1, 600)], TEAL)
    wire([(x0, 640), (x1, 640)], TEAL)

# ------------------------------------------------------------------ alimentación
VB_Y, GND_Y = 800, 960
# terminales de potencia
def power_terms(x_first, names):
    xs = [x_first, x_first + 50, x_first + 100]
    for px, n in zip(xs, names):
        add(f'<rect x="{px - 9}" y="711" width="18" height="18" rx="2" fill="#bfdbfe" stroke="{SLATE}" stroke-width="1.6"/>')
        text(px, 706, n, 10.5, "bold", anchor="middle")
    return xs


a_terms = power_terms(300, ["5V", "GND", "12V"])      # A: 5V a la cámara
b_terms = power_terms(1080, ["12V", "GND", "5V"])
text(a_terms[0], 748, "", 10)

# rieles
wire([(a_terms[2], VB_Y), (b_terms[0], VB_Y)], RED, 3.4)
wire([(15, GND_Y), (b_terms[1], GND_Y)], BLACK, 3.4)
text(430, VB_Y - 8, "VBAT (+ tras SW1)", 11, "bold", fill=RED)
text(430, GND_Y + 20, "GND común", 11, "bold")

# bajadas de los drivers
wire([(a_terms[2], 720), (a_terms[2], VB_Y)], RED, 3.4); dot(a_terms[2], VB_Y, RED)
wire([(a_terms[1], 720), (a_terms[1], GND_Y)], BLACK, 3.4); dot(a_terms[1], GND_Y)
wire([(b_terms[0], 720), (b_terms[0], VB_Y)], RED, 3.4); dot(b_terms[0], VB_Y, RED)
wire([(b_terms[1], 720), (b_terms[1], GND_Y)], BLACK, 3.4); dot(b_terms[1], GND_Y)
text(b_terms[2], 748, "sin uso", 10, anchor="middle", fill=GRAY, italic=True)

# 5 V de U2 hacia la cámara (tronco x=30)
wire([(a_terms[0], 729), (a_terms[0], 752), (30, 752), (30, 210), (60, 210)], RED, 3)
# GND de la cámara al riel (tronco x=15)
wire([(60, 170), (15, 170), (15, GND_Y)], BLACK, 3)
dot(15, GND_Y)

# batería + interruptor
BTx, BTy = 560, 850
add(f'<rect x="{BTx}" y="{BTy}" width="200" height="80" rx="8" fill="#ecfccb" stroke="{SLATE}" stroke-width="2"/>')
text(BTx + 100, BTy + 28, "BT1 · Pack 2 × 18650", 13, "bold", anchor="middle")
text(BTx + 100, BTy + 46, "2 celdas en serie", 11, anchor="middle", fill=GRAY)
# terminales
pin(600, BTy, RED); text(588, BTy + 16, "+", 15, "bold", anchor="end", fill=RED)
pin(720, BTy + 80, BLACK); text(734, BTy + 100, "−", 18, "bold", anchor="start")
# SW1 en la línea positiva
wire([(600, BTy), (600, 836)], RED, 3.4)
add(f'<path d="M600 836 L 612 822" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>')
wire([(600, 814), (600, VB_Y)], RED, 3.4)
dot(600, 836, INK, 3); dot(600, 814, INK, 3)
text(626, 828, "SW1 · interruptor general", 11, "bold")
dot(600, VB_Y, RED)
wire([(720, BTy + 80), (720, GND_Y)], BLACK, 3.4); dot(720, GND_Y)

# ESP32 VIN y GND
wire([(795, 390), (795, VB_Y)], RED, 3.4); dot(795, VB_Y, RED)
# GND con salto sobre VBAT
add(f'<path d="M825 390 V 792 a8 8 0 0 1 0 16 V {GND_Y}" fill="none" stroke="{BLACK}" stroke-width="3.4" stroke-linecap="round"/>')
dot(825, GND_Y)

# ------------------------------------------------------------------ recuadro enlaces inalámbricos
LX, LY, LW, LH = 1470, 92, 300, 330
add(f'<rect x="{LX}" y="{LY}" width="{LW}" height="{LH}" rx="6" fill="#f1f5f9" stroke="{SLATE}" stroke-width="1.6" stroke-dasharray="6 4"/>')
text(LX + LW / 2, LY + 24, "Enlaces inalámbricos (esquema lógico)", 13, "bold", anchor="middle")
def node(x, y, w, h, l1, l2):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="{SLATE}" stroke-width="1.6"/>')
    text(x + w / 2, y + 22, l1, 12, "bold", anchor="middle")
    text(x + w / 2, y + 38, l2, 10, anchor="middle", fill=GRAY)
node(LX + 55, LY + 48, 190, 56, "PC · aplicación Python", "IA, control y decisiones")
node(LX + 8, LY + 215, 130, 70, "U4 · ESP32-CAM", "AP · 192.168.4.1")
text(LX + 73, LY + 276, "video :81/stream", 10, anchor="middle", fill=GRAY)
node(LX + 162, LY + 215, 130, 70, "U1 · ESP32 principal", "STA · IP por DHCP")
text(LX + 227, LY + 276, "API HTTP", 10, anchor="middle", fill=GRAY)
wire([(LX + 100, LY + 104), (LX + 73, LY + 215)], BLUE, 2, dash="7 5")
wire([(LX + 200, LY + 104), (LX + 227, LY + 215)], BLUE, 2, dash="7 5")
wire([(LX + 138, LY + 250), (LX + 162, LY + 250)], BLUE, 2, dash="7 5")
text(LX + 70, LY + 150, "video + HTTP", 10, anchor="end", fill=BLUE)
text(LX + 232, LY + 150, "órdenes (AP)", 10, anchor="start", fill=BLUE)
text(LX + LW / 2, LY + 314, "Sin cable de datos entre U1 y U4", 11, "bold", anchor="middle", fill=SLATE)

# ------------------------------------------------------------------ leyenda
GX, GY = 1470, 440
add(f'<rect x="{GX}" y="{GY}" width="300" height="232" rx="6" fill="#ffffff" stroke="{SLATE}" stroke-width="1.6"/>')
text(GX + 14, GY + 24, "Leyenda", 13, "bold")
items = [
    (RED, "VBAT / +5 V"), (BLACK, "GND común"), (ORANGE, "Señal PWM de servo / IN1 A"),
    (TEAL, "Salida de potencia a motor"),
]
yy = GY + 46
for c, lab in items:
    wire([(GX + 14, yy), (GX + 56, yy)], c, 3.2)
    text(GX + 66, yy + 4, lab, 11.5)
    yy += 20
wire([(GX + 14, yy), (GX + 56, yy)], BLUE, 2, dash="7 5"); text(GX + 66, yy + 4, "Enlace inalámbrico (lógico)", 11.5); yy += 22
text(GX + 14, yy + 4, "Colores IN1–IN4 del driver A:", 11, fill=GRAY); yy += 16
for i, c in enumerate(A_col):
    add(f'<rect x="{GX + 14 + i * 32}" y="{yy - 8}" width="26" height="8" fill="{c}"/>')
text(GX + 152, yy, "naranja · amarillo · verde · azul", 9.5, fill=GRAY); yy += 22
text(GX + 14, yy, "Colores IN1–IN4 del driver B:", 11, fill=GRAY); yy += 14
for i, c in enumerate(B_col):
    add(f'<rect x="{GX + 14 + i * 32}" y="{yy - 8}" width="26" height="8" fill="{c}" stroke="{GRAY}" stroke-width="0.8"/>')
text(GX + 152, yy, "morado · gris · blanco · café", 9.5, fill=GRAY)

# ------------------------------------------------------------------ tabla de pines
TX, TY = 1180, 782
rows = [
    ("Señal", "GPIO", "Destino"),
    ("FL (delantera izq.)", "26 / 25", "U2 · IN1 / IN2"),
    ("FR (delantera der.)", "33 / 32", "U2 · IN3 / IN4"),
    ("RL (trasera izq.)", "13 / 12", "U3 · IN1 / IN2"),
    ("RR (trasera der.)", "14 / 27", "U3 · IN3 / IN4"),
    ("Servo garra", "21", "SV1 · S"),
    ("Servo base", "18", "SV2 · S"),
]
cw = [170, 130, 160]
add(f'<rect x="{TX}" y="{TY}" width="{sum(cw) + 20}" height="{len(rows) * 24 + 38}" rx="6" fill="#ffffff" stroke="{SLATE}" stroke-width="1.6"/>')
text(TX + 14, TY + 22, "Asignación de pines (firmware Robot4WD 1.0.0)", 13, "bold")
ry = TY + 32
for i, r in enumerate(rows):
    if i == 0:
        add(f'<rect x="{TX + 8}" y="{ry}" width="{sum(cw) + 4}" height="22" fill="#e2e8f0"/>')
    cx = TX + 14
    for c, val in zip(cw, r):
        text(cx, ry + 16, val, 12, "bold" if i == 0 else "normal")
        cx += c
    ry += 24
    add(f'<line x1="{TX + 8}" y1="{ry}" x2="{TX + sum(cw) + 12}" y2="{ry}" stroke="#e2e8f0" stroke-width="1"/>')

add("</svg>")

svg = "\n".join(out)
dest = sys.argv[1] if len(sys.argv) > 1 else "diagrama_conexion.svg"
with open(dest, "w", encoding="utf-8") as f:
    f.write(svg)
print("escrito", dest, len(svg), "bytes")
