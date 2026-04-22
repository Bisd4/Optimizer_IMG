## Documentación →⚡

---

## Características

- ✅ Conversión en lote de múltiples imágenes
- 📁 Selección de carpeta de salida personalizada
- ⚖️ Slider de calidad (1–100) con descripciones inteligentes
- 📊 Estadísticas en tiempo real: tamaño original, final y % de ahorro
- 🎴 Previsualización de miniaturas de cada imagen cargada
- ⚡ Barra de progreso animada con cancelación de conversión
- 🌙 Interfaz dark-mode con glassmorphism profesional

---

## Instalación

```bash
# 1. Crear entorno virtual (recomendado)
python -m venv venv
venv\Scripts\activate

# 2. Instalar dependencias
pip install -r requirements.txt
```

## Uso

```bash
python main.py
```

---

## Guía de calidad WebP

| Rango | Uso recomendado |
|-------|----------------|
| 1–30  | Miniaturas, íconos, páginas de alta carga |
| 31–55 | Blogs, e-commerce, redes sociales |
| 56–75 | Balance óptimo para la mayoría de sitios web ✅ |
| 76–90 | Fotografía profesional, portafolios |
| 91–100 | Archivos máster, sin pérdida perceptible |

---

## Estructura del proyecto

```
├── main.py          # Punto de entrada
├── converter.py     # Lógica de conversión (Pillow)
├── requirements.txt
└── ui/
    ├── app.py       # Ventana principal
    ├── widgets.py   # Widgets personalizados
    └── theme.py     # Sistema de diseño (colores, tipografía)
```
