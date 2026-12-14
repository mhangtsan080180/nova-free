from pathlib import Path

from tools.mac_control_tools import run_applescript


def finder_get_current_folder():
    from pathlib import Path

    script = """
    tell application "Finder"
        activate

        if not (exists front window) then
            return "NO_FINDER_WINDOW"
        end if

        try
            return POSIX path of ((target of front window) as alias)
        on error
            return ""
        end try
    end tell
    """

    result = run_applescript(script).strip()

    if result and result != "AppleScript exécuté." and "ERREUR:" not in result:
        return result

    selection = finder_get_selection().strip()

    if selection and selection != "NO_FINDER_SELECTION" and "ERREUR:" not in selection:
        first_item = selection.splitlines()[0].strip()
        return str(Path(first_item).parent) + "/"

    return "FINDER_CURRENT_FOLDER_NOT_FOUND"


def finder_get_selection():
    script = '''
    tell application "Finder"
        activate

        set selectedItems to selection

        if selectedItems is {} then
            return "NO_FINDER_SELECTION"
        end if

        set output to ""

        repeat with itemRef in selectedItems
            set itemPath to POSIX path of (itemRef as alias)
            set output to output & itemPath & linefeed
        end repeat

        return output
    end tell
    '''

    return run_applescript(script)
