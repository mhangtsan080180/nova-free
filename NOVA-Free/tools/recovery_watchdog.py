import time
from state.task_state import load_tasks

LAST_ACTIVITY = time.time()

def mark_activity():
    global LAST_ACTIVITY
    LAST_ACTIVITY = time.time()

def is_stuck(timeout=20):
    return (time.time() - LAST_ACTIVITY) > timeout

def recover_context():
    tasks = load_tasks()

    if not tasks:
        return None

    last = tasks[-1]

    return {
        "goal": last.get("goal"),
        "plan": last.get("plan"),
        "status": last.get("status")
    }
