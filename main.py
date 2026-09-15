"""
main.py – Entry point for Optimizer IMG Web Server.
Runs the FastAPI web server on host 0.0.0.0:8000 by default.
Pass --gui flag to run legacy desktop interface if needed.
"""

import sys


def main():
    if "--gui" in sys.argv:
        try:
            from ui.app import WebPConverterApp
            app = WebPConverterApp()
            app.mainloop()
        except ImportError as err:
            print(f"Error al iniciar interfaz de escritorio: {err}")
            sys.exit(1)
    else:
        import uvicorn
        print("\n" + "=" * 60)
        print("  Optimizer IMG Web Server - NolbertoCS")
        print("  Servidor iniciado exitosamente")
        print("  Acceso Local:        http://localhost:8000")
        print("  Acceso Red Local:    http://0.0.0.0:8000")
        print("=" * 60 + "\n")
        uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
