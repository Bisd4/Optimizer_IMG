"""
main.py – Entry point for WebP Converter.
"""

import sys
from ui.app import WebPConverterApp


def main():
    app = WebPConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
