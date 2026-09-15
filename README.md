## Documentación ⚡ Optimizer IMG (Versión Web)

Servidor Web y Optimizador masivo de imágenes a formato **WebP**. Diseñado para ejecutarse en un servidor local **Ubuntu** o localmente en cualquier sistema operativo y ser accedido desde el navegador por cualquier usuario de la red local (LAN).

---

## 🌟 Características

- ⚡ **Compresión y Conversión en Lote**: Soporta PNG, JPG, JPEG, TIF, TIFF, BMP, GIF, HEIC/HEIF y RAW de cámaras profesionales (Canon `.cr2/.cr3`, Nikon `.nef`, Sony `.arw`, Fujifilm `.raf`, etc.) → WebP.
- ⚖️ **Slider de Calidad Inteligente (1–100)**: Con descripciones contextúales recomendadas.
- 🎯 **Compresión por Límite de Peso**: Búsqueda binaria de calidad + reescalado dinámico (Lanczos) para garantizar que los archivos pesados queden por debajo del límite seleccionado (`< 300 KB`, `< 500 KB`, `< 1 MB`, etc.).
- 📦 **Descarga Masiva en ZIP**: Descarga imágenes convertidas de forma individual o todo el paquete en un `.zip`.
- 📊 **Estadísticas de Ahorro en Tiempo Real**: Muestra el tamaño original, final y el porcentaje exacto ahorrado en megabytes.
- 🌙 **Interfaz Web Dark Mode Glassmorphic**: Interfaz intuitiva y moderna con zona Drag & Drop para arrastrar imágenes directamente desde el explorador.

---

## 💻 Instalación y Uso Local

```bash
# 1. Crear entorno virtual (opcional pero recomendado)
python -m venv venv

# En Windows:
venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Iniciar servidor web
python main.py
```

Abre tu navegador e ingresa a: **`http://localhost:8000`**

---

## 🐧 Despliegue en Servidor Local Ubuntu

### Opción A: Con Docker (Recomendado - 1 comando)

```bash
# Clonar el proyecto en el servidor Ubuntu y ejecutar:
docker compose up -d --build
```
La aplicación quedará disponible para toda tu red local en `http://<IP-DE-TU-SERVIDOR-UBUNTU>:8000`.

---

### Opción B: Nativo en Ubuntu Server (sin Docker)

```bash
# 1. Instalar paquetes de sistema requeridos en Ubuntu
sudo apt update
sudo apt install -y python3-pip python3-venv libraw-dev libheif-dev

# 2. Clonar / Copiar repositorio a /opt/Optimizer_IMG
cd /opt/Optimizer_IMG

# 3. Crear entorno virtual e instalar dependencias
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 4. Probar inicio del servidor
python3 main.py

# 5. (Opcional) Configurar como servicio de sistema systemd
sudo cp optimizer-img.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now optimizer-img
```

---

##  Guía de Calidad WebP

| Rango | Uso recomendado |
|-------|----------------|
| 1–30  | Miniaturas, íconos, páginas de alta carga |
| 31–55 | Blogs, e-commerce, redes sociales |
| 56–75 | Balance óptimo para la mayoría de sitios web ✅ |
| 76–90 | Fotografía profesional, portafolios |
| 91–100 | Archivos máster, sin pérdida perceptible |

---

## 📁 Estructura del Proyecto

```
├── main.py                 # Punto de entrada (Inicia Uvicorn)
├── server.py               # Servidor Web y API REST (FastAPI)
├── converter.py            # Motor de conversión inteligente (Pillow / rawpy)
├── requirements.txt        # Dependencias Python
├── static/                 # Frontend Web
│   ├── index.html          # Interfaz de usuario HTML5
│   ├── styles.css          # Estilos Dark Mode & Glassmorphism
│   └── app.js              # Lógica de cliente, Drag & Drop y llamadas API
├── Dockerfile              # Imagen para Ubuntu Server
├── docker-compose.yml      # Despliegue rápido Docker
└── optimizer-img.service   # Plantilla servicio systemd para Ubuntu
```
