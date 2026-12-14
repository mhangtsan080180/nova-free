import subprocess
import re


def _run_cliclick(args):
    process = subprocess.run(
        ["cliclick"] + args,
        capture_output=True,
        text=True,
        timeout=10
    )

    stdout = process.stdout.strip()
    stderr = process.stderr.strip()

    if process.returncode != 0:
        return f"Erreur cliclick : {stderr or stdout}"

    return stdout or "Action souris exécutée."


def get_mouse_position():
    output = _run_cliclick(["p"])

    match = re.match(r"^(\d+),(\d+)$", output)

    if not match:
        return output

    return {
        "x": int(match.group(1)),
        "y": int(match.group(2))
    }


def move_mouse(x, y):
    return _run_cliclick([f"m:{int(x)},{int(y)}"])


def left_click(x=None, y=None):
    if x is not None and y is not None:
        return _run_cliclick([f"c:{int(x)},{int(y)}"])

    return _run_cliclick(["c:."])


def double_click(x=None, y=None):
    if x is not None and y is not None:
        return _run_cliclick([f"dc:{int(x)},{int(y)}"])

    return _run_cliclick(["dc:."])


def drag_mouse(x1, y1, x2, y2):
    return _run_cliclick([
        f"m:{int(x1)},{int(y1)}",
        "dd:.",
        f"m:{int(x2)},{int(y2)}",
        "du:."
    ])
