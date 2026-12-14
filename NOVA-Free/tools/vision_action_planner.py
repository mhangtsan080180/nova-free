from difflib import SequenceMatcher
import pytesseract
from PIL import Image

from tools.vision_tools import take_desktop_screenshot
from tools.mouse_tools import move_mouse, left_click


def normalize_text(text):
    return text.lower().strip()


def similarity(a, b):
    return SequenceMatcher(None, a, b).ratio()


def find_text_on_screen(target_text, threshold=0.55):
    screenshot_path = take_desktop_screenshot()

    image = Image.open(screenshot_path)

    data = pytesseract.image_to_data(
        image,
        lang="eng+fra",
        output_type=pytesseract.Output.DICT
    )

    target = normalize_text(target_text)

    best = None
    best_score = 0

    for i in range(len(data["text"])):
        text = normalize_text(data["text"][i])

        if not text:
            continue

        score = similarity(text, target)

        if target in text:
            score += 0.3

        if score > best_score:
            best_score = score

            x = data["left"][i]
            y = data["top"][i]
            w = data["width"][i]
            h = data["height"][i]

            best = {
                "text": data["text"][i],
                "score": round(score, 3),
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "center_x": int(x + w / 2),
                "center_y": int(y + h / 2),
                "screenshot": screenshot_path
            }

    if not best or best_score < threshold:
        return {
            "found": False,
            "target": target_text,
            "best_score": round(best_score, 3),
            "screenshot": screenshot_path
        }

    best["found"] = True

    return best


def click_text_on_screen(target_text):
    result = find_text_on_screen(target_text)

    if not result.get("found"):
        return result

    move_mouse(result["center_x"], result["center_y"])
    left_click(result["center_x"], result["center_y"])

    result["clicked"] = True

    return result
