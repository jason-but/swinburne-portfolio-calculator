"""
Text helpers shared by all NiceGUI applications
"""

EMOJI_PRESENTATION_SELECTOR = '\ufe0f'
"""Unicode variation selector requesting colour emoji presentation of the preceding character"""
TEXT_PRESENTATION_SELECTOR = '\ufe0e'
"""Unicode variation selector requesting monochrome text presentation of the preceding character"""


def text_presentation(value: object) -> str:
    """
    Convert a value to a string that forces text (not emoji) presentation of any symbols it contains

    Symbols such as ✖ ✔ ❌ are often rendered from a colour emoji font, which ignores the CSS text colour. Removing any emoji variation
    selector (U+FE0F) and appending the text variation selector (U+FE0E) after each non-ASCII character makes the browser use a
    monochrome glyph that follows the CSS text colour.

    :param value: Value to convert. Non-string values are converted with ``str()``
    :return: String with every non-ASCII character followed by the text variation selector
    """
    text = str(value).replace(EMOJI_PRESENTATION_SELECTOR, '')
    return ''.join(c if c.isascii() else c + TEXT_PRESENTATION_SELECTOR for c in text)
