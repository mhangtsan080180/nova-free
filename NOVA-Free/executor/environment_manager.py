from pathlib import Path
import subprocess

def ensure_project_venv(project_path):

    venv_path = project_path / "venv"
    python_bin = venv_path / "bin" / "python"

    if not venv_path.exists():

        process = subprocess.run(
            ["python3", "-m", "venv", str(venv_path)],
            capture_output=True,
            text=True
        )

        if process.returncode != 0:
            raise RuntimeError(
                process.stderr
            )

    return {
        "venv_path": venv_path,
        "python_bin": python_bin
    }

def install_requirements(project_path, python_bin):

    requirements = project_path / "requirements.txt"

    if not requirements.exists():
        return

    process = subprocess.run(
        [
            str(python_bin),
            "-m",
            "pip",
            "install",
            "-r",
            str(requirements)
        ],
        capture_output=True,
        text=True
    )

    if process.returncode != 0:
        raise RuntimeError(
            process.stderr
        )

def ensure_dependency(
    python_bin,
    module,
    package=None
):

    if package is None:
        package = module

    check = subprocess.run(
        [
            str(python_bin),
            "-c",
            f"import {module}"
        ],
        capture_output=True,
        text=True
    )

    if check.returncode == 0:
        return False

    install = subprocess.run(
        [
            str(python_bin),
            "-m",
            "pip",
            "install",
            package
        ],
        capture_output=True,
        text=True
    )

    if install.returncode != 0:
        raise RuntimeError(
            install.stderr
        )

    return True

def patch_flask_dev_server(app_file):

    if not app_file.exists():
        return

    content = app_file.read_text(
        encoding="utf-8"
    )

    content = content.replace(
        "app.run(debug=True)",
        "app.run(debug=False, use_reloader=False)"
    )

    content = content.replace(
        "app.run(debug=True, use_reloader=False)",
        "app.run(debug=False, use_reloader=False)"
    )

    app_file.write_text(
        content,
        encoding="utf-8"
    )