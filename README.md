# Robot Inteligente 4WD

Prototipo de robot móvil Mecanum 4WD (ESP32 + ESP32-CAM + brazo de 2 GDL con garra) para la materia de Inteligencia Artificial. Busca figuras geométricas (cubo, cilindro y prisma triangular), las reconoce, se aproxima, las agarra y las lleva a su estación marcada con un cartel ArUco, todo desde una sola aplicación Python.

- **Heurística:** decide en qué etapa está el robot y qué acción sigue en cada ciclo.
- **Procesamiento de imágenes:** segmenta figuras por color (HSV), las sigue entre cuadros y lee los marcadores ArUco.
- **Redes neuronales (CNN):** clasifica la forma de la figura (`cubo`, `cilindro`, `prisma_triangular`, `no_objetivo`).
- **Lógica difusa:** calcula la dirección y la duración continua de cada pulso de motor (Mamdani + centroide).

| Carpeta | Contenido |
|---|---|
| `01_Documentacion/` | Reporte final (`.docx` y `.pdf`), documento técnico de los 4 temas y guías. |
| `02_Diagramas_y_Esquematicos/` | Diagramas de conexión eléctrica y general, curvas difusas y ciclo de control. |
| `03_Codigos_Fuente/` | Explicación por tema (`01`–`04`) y la aplicación completa + firmware (`05`). |
| `04_Dataset_y_Modelo_Entrenado/` | Dataset real, recortes de entrenamiento, modelo ONNX/Keras en uso y gráficas. |
| `05_Evidencias/` | Capturas de la aplicación, mediciones físicas de pulsos y registros de pruebas. |
| `06_Presentacion/` | Presentación del proyecto en PDF. |

Las instrucciones completas de instalación, configuración y encendido seguro están en `README.txt`.
