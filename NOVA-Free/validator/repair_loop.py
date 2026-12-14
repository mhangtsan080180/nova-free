from pathlib import Path
import json
from validator.app_validator import validate_flask_app
from mentor.mentor_agent import ask_mentor

ROOT = Path(__file__).resolve().parents[1]
REPAIR_LOG = ROOT / "memory" / "repair_log.json"

def load_repair_log():

    if not REPAIR_LOG.exists():
        return []

    try:
        return json.loads(
            REPAIR_LOG.read_text(encoding="utf-8")
        )
    except Exception:
        return []

def save_repair_log(items):

    REPAIR_LOG.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    REPAIR_LOG.write_text(
        json.dumps(items, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

def diagnose_last_app():

    report = validate_flask_app()

    if report["ok"]:
        result = {
            "status": "ok",
            "message": "Application valide. Aucun correctif nécessaire.",
            "report": report
        }
    else:
        mentor_answer = ask_mentor(
            "L'application Flask ne passe pas la validation. "
            "Analyse le rapport suivant et propose un correctif ciblé, sans réécriture massive :\n\n"
            + json.dumps(report, indent=2, ensure_ascii=False)
        )

        result = {
            "status": "needs_repair",
            "mentor_answer": mentor_answer,
            "report": report
        }

    logs = load_repair_log()
    logs.append(result)
    save_repair_log(logs)

    if result["status"] == "ok":
        return result["message"]

    return result["mentor_answer"]

def auto_repair_last_app(max_attempts=3):

    history = []

    for attempt in range(1, max_attempts + 1):

        report = validate_flask_app()

        history.append({
            "attempt": attempt,
            "ok": report["ok"]
        })

        if report["ok"]:

            result = {
                "status": "success",
                "attempt": attempt,
                "history": history,
                "message": "Application valide."
            }

            logs = load_repair_log()
            logs.append(result)
            save_repair_log(logs)

            return (
                f"Auto-réparation terminée avec succès "
                f"en {attempt} tentative(s)."
            )

        mentor_answer = ask_mentor(
            "L'application Flask échoue encore. "
            "Analyse le rapport et propose uniquement "
            "un patch minimal ciblé :\n\n"
            + json.dumps(report, indent=2, ensure_ascii=False)
        )

        history.append({
            "mentor_answer": mentor_answer
        })

    result = {
        "status": "failed",
        "history": history,
        "message": "Limite de tentatives atteinte."
    }

    logs = load_repair_log()
    logs.append(result)
    save_repair_log(logs)

    return (
        "Auto-réparation incomplète. "
        "Limite atteinte."
    )
