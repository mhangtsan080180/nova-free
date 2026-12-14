from pathlib import Path
from datetime import datetime
import subprocess
import pytesseract
from PIL import Image
import mss


ROOT = Path(__file__).resolve().parents[1]
SCREENSHOT_DIR = ROOT / "workspace" / "screenshots"


def take_desktop_screenshot(path=None):
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    if path is None:
        name = datetime.now().strftime("desktop_%Y%m%d_%H%M%S.png")
        target = SCREENSHOT_DIR / name
    else:
        target = SCREENSHOT_DIR / path

    with mss.mss() as sct:
        monitor = sct.monitors[0]
        image = sct.grab(monitor)
        mss.tools.to_png(image.rgb, image.size, output=str(target))

    return str(target)


def ocr_image(path):
    image = Image.open(path)
    text = pytesseract.image_to_string(image, lang="eng+fra")
    return text.strip()


def screenshot_and_ocr():
    path = take_desktop_screenshot()
    text = ocr_image(path)

    return {
        "screenshot": path,
        "text": text
    }


def open_image(path):
    subprocess.run(["open", path], check=False)
    return f"Image ouverte : {path}"
