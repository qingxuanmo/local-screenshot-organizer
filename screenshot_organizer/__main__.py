import argparse
import sys

from .ocr_engine import OCREngine


def main():
    parser = argparse.ArgumentParser(description="本地截图归档工具")
    parser.add_argument("--download-models", action="store_true", help="安装所需 OCR 模型后退出")
    args = parser.parse_args()

    try:
        ocr = OCREngine(download_enabled=args.download_models)
    except ImportError as error:
        parser.exit(1, f"OCR 依赖加载失败，请按照 README 安装依赖。\n{error}\n")
    except FileNotFoundError:
        parser.exit(1, "找不到可用的 OCR 模型。请先运行 python -m screenshot_organizer --download-models。\n")

    if args.download_models:
        print("OCR 模型已就绪。")
        return 0

    from PyQt5.QtWidgets import QApplication

    from .gui import MainWindow

    app = QApplication([sys.argv[0]])
    app.setStyle("Fusion")
    window = MainWindow(ocr)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
