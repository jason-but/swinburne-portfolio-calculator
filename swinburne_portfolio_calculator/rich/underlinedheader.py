"""
Provides the UnderlinedHeader class. A rich renderable that renders a Header with a line underneath it
"""
# Import System Libraries
from rich.text import Text


class UnderlinedHeader(Text):
    """
    Rich Renderable to render a Header string with a line underneath it
    """
    def __init__(self, header: str, line_char: str = '─', style: str = 'default') -> None:
        """
        Create a Text object containing the provided text followed by a line of the same width, all formatted using the provided style

        :param header: The string to display as the header
        :param line_char: The string to use as the line character, default uses a solid line
        :param style: The style to use, default uses the default style
        """
        super().__init__(text=f'{header}\n', style=style)

        self.append(text=f'{f'{line_char}' * len(header)}\n', style=style)
