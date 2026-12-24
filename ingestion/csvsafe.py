def safe_cell(value):
    """Stop spreadsheets from running a cell as a formula."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text
