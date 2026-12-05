ROBOT INTELIGENTE 4WD
Proyecto de la materia de Inteligencia Artificial
=================================================

1. QUÉ ES EL PROYECTO
---------------------
Construimos un robot con cuatro ruedas Mecanum, una cámara (ESP32-CAM) y un brazo con
garra. El robot busca figuras (cubo, cilindro y prisma triangular), las reconoce, se
acerca, las agarra y las lleva a su estación, marcada con un cartel ArUco.

Todo el «cerebro» es UNA sola aplicación en Python que corre en la laptop. La placa ESP32
del robot solo mueve motores y servos y vigila la seguridad. La aplicación junta los
cuatro temas de la materia:

  - Heurística: reglas que deciden en qué etapa está el robot y qué hacer
    (buscar, acercarse, agarrar...).
  - Procesamiento de imágenes: encuentra las figuras por color (HSV), las sigue
    entre fotos y lee los carteles ArUco.
  - Redes neuronales: una CNN propia reconoce la FORMA de la figura.
  - Lógica difusa: decide hacia dónde moverse y cuánto dura cada pulso de motor.

Cada tema tiene un LEEME corto en 03_Codigos_Fuente\01... a 04... que señala su código.

2. REQUISITOS
-------------
  - Windows 10 u 11 de 64 bits.
  - Python 3.12 de 64 bits (de python.org, con Tcl/Tk y el lanzador «py»).
  - Conexión a internet solo para instalar.
  - El robot: ESP32 principal con su firmware, ESP32-CAM, batería cargada y la misma
    red Wi-Fi que la laptop.

3. INSTALACIÓN
--------------
  1. Copie o clone esta carpeta completa (por ejemplo en C:\Prototipo_RobotInteligente).
     No mueva los archivos .bat de la carpeta raíz.
  2. Haga doble clic en INSTALAR.bat (o cree un entorno virtual y ejecute
     pip install -r requirements.txt).
  3. Espere el mensaje «Instalación terminada». Se crea la carpeta .venv en la raíz.

Las dependencias están en 03_Codigos_Fuente\05_Integracion_del_Sistema\requirements.txt:
OpenCV (con ArUco), NumPy, Pillow y Requests, con versiones fijas. No hace falta
TensorFlow para usar la aplicación.

4. CONFIGURACIÓN PRIVADA (CLON NUEVO)
-------------------------------------
Los archivos *.local*.json son privados y nunca se suben a Git. Si ya tenían la
aplicación configurada en otra carpeta:
  1. Copie config.local.json y autonomy.local*.json desde la carpeta donde tenían la app
     a 03_Codigos_Fuente\05_Integracion_del_Sistema\.
  2. Revise que classifier.model_dir apunte a 04_Dataset_y_Modelo_Entrenado/modelo_en_uso
     y que dataset_dir apunte a ../../04_Dataset_y_Modelo_Entrenado/dataset.
  3. Importante: la app necesita su configuración local para que la CNN confirme figuras
     (los umbrales por defecto en modelo_en_uso/metadata.json están en 1,0).

Si es una instalación desde cero:
  1. Entre a 03_Codigos_Fuente\05_Integracion_del_Sistema.
  2. Copie config.example.json (o calibration\config.compartida.json para nuestro robot)
     y nombre la copia config.local.json.
  3. Llene robot_url, camera_url y api_key con los datos de SU robot (o escríbalos en
     Configuración > Conectividad dentro de la aplicación).

5. EJECUCIÓN Y ENCENDIDO SEGURO (P0)
------------------------------------
Una rueda gira sola al encender el robot (problema «P0», aún sin resolver). Por eso:
  1. Ponga el robot con las ruedas en el aire, sobre un soporte.
  2. Enciéndalo y espere a que la rueda se detenga sola.
  3. Apóyelo en el suelo.
  4. Haga doble clic en INICIAR_APLICACION.bat.
  5. Tenga siempre a mano el STOP GLOBAL (botón rojo o tecla Esc) y el interruptor del robot.

La aplicación abre desarmada: nada se mueve hasta que usted lo pide.

6. MODOS DE USO
---------------
  - Control manual: usted mueve el robot y el brazo con pulsos cortos.
  - «Paso a paso»: el robot propone cada acción con su motivo. Usted la aprueba o la
    rechaza; si la rechaza, el robot propone otra.
  - «Automático»: las mismas reglas sin pedir aprobación. Solo se habilita con todas las
    calibraciones hechas.
  - «Solo agarre»: reconoce una figura, se acerca, cierra la garra y retrocede para
    comprobar si la sujetó. Se activa en autonomy.local.json con
    "comportamiento": {"solo_agarre": true}.

7. CALIBRACIONES
----------------
Sin estas mediciones el robot espera y muestra «Falta calibrar»; no inventa valores.
  1. Tabla de pulsos: cuánto avanza o gira el robot por cada pulso (medido con regla).
  2. Colores HSV: en la aplicación, pestaña de calibración de color, con la luz real.
  3. Asistente de calibración (latencia de cámara, reposo, campo de visión, agarre,
     tamaños del ArUco y asentamiento). Desde la carpeta de la app:
       ..\..\.venv\Scripts\python.exe tools\asistente_calibracion\asistente.py --modo cli
  4. Orientación de la cámara: «rotation» y «flip_horizontal» en config.local.json.
Guía completa: 01_Documentacion\docs_tecnicos\GUIA_CALIBRACION_FISICA.md

8. LIMITACIONES (LO QUE TODAVÍA NO FUNCIONA BIEN)
-------------------------------------------------
  - La CNN acierta 74,5 % en validación y 78,6 % con una sesión nueva, pero con fotos
    de días distintos baja a 55-62 %. Confunde sobre todo el cilindro con el cubo.
  - Las funciones de la lógica difusa usan valores de diseño; aún no están calibradas
    con el robot real.
  - Todavía no logramos un agarre autónomo completo con el robot real.
  - El problema P0 (la rueda que gira al encender) sigue abierto.
  - La cámara entrega la imagen en espejo; la aplicación la corrige con flip_horizontal.
  - El asistente de calibración todavía no aplica la rotación ni el espejo de la
    aplicación; téngalo en cuenta al medir.

9. MAPA DE CARPETAS
-------------------
  01_Documentacion\              Reporte entregado y documentos técnicos.
  02_Diagramas_y_Esquematicos\   Diagramas eléctricos, de conexión y del sistema.
  03_Codigos_Fuente\
     01_Heuristica\              LEEME: dónde está y cómo funciona la heurística.
     02_Procesamiento_de_Imagenes\  LEEME del procesamiento de imágenes.
     03_Redes_Neuronales\        LEEME de la CNN.
     04_Logica_Difusa\           LEEME de la lógica difusa.
     05_Integracion_del_Sistema\ LA APLICACIÓN COMPLETA (main.py, pruebas, firmware).
  04_Dataset_y_Modelo_Entrenado\ Fotos, recortes, modelos de la CNN y gráficas.
  05_Evidencias\                 Capturas de la app, evidencias físicas y de software.
  06_Presentacion\               Presentación del proyecto.
  INSTALAR.bat                   Instala el entorno .venv.
  INICIAR_APLICACION.bat         Abre la aplicación.
