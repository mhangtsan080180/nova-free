from pathlib import Path
import json
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / "memory" / "tasks.json"

def load_tasks():

    if not STATE_FILE.exists():
        return []

    try:
        return json.loads(
            STATE_FILE.read_text(encoding="utf-8")
        )
    except Exception:
        return []

def save_tasks(tasks):

    STATE_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    STATE_FILE.write_text(
        json.dumps(tasks, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

def add_task(goal, plan):

    tasks = load_tasks()

    task = {
        "created_at": datetime.now().isoformat(),
        "goal": goal,
        "plan": plan,
        "status": "created"
    }

    tasks.append(task)

    save_tasks(tasks)

    return task