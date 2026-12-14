import subprocess

def open_terminal():
    script = '''
    tell application "Terminal"
        activate
        do script ""
    end tell
    '''
    subprocess.run(["osascript", "-e", script], check=False)
    return "Nouvelle fenêtre Terminal ouverte."
