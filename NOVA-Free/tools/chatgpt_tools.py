from tools.mouse_tools import left_click


def click_chatgpt_input():
    """
    Clique approximativement dans la zone de saisie ChatGPT.
    Valeurs adaptées à un écran large avec ChatGPT ouvert.
    """
    x = 1250
    y = 1580

    return left_click(x, y)
