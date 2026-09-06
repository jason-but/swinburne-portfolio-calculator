"""
Provides the SwinburnePanel class. A rich renderable that renders a Panel with the Swinburne Logo to the left
"""
# Import System Libraries
from rich.console import RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


class _BlackLogo(Text):
    """
    Subclass of Text to generate a Text object that when printed will display the black half of the Swinburne Logo
    """
    LOGO_BACKGROUND = '#1A1A1A'
    """Black Colour for Swinburne Logo"""

    LOGO_BRAILLE: tuple[str] = ("⠀⢀⡤⠤⢠⠀⢠⡀⢀⡄⢠⡀⠀⢀⡀⠀",
                                "⠀⠈⠓⢦⡈⢧⡜⢧⡜⢸⢸⠈⠲⣘⡇⠀",
                                "⠀⠀⠒⢫⢤⡈⢡⠈⠁⡌⣨⢤⡀⠈⠁⠀",
                                "⠀⠀⠀⢸⠒⣇⢸⠀⠀⡇⣿⢶⡁⠀⠀⠀",
                                "⠀⠀⠀⠈⠈⣅⠈⠑⡋⢡⠭⠀⠙⠀⠀⠀",
                                "⠀⠀⠲⠂⠀⡏⠳⣄⡇⢸⠒⠀⠀⠶⠀⠀",
                                "⠀⠀⠀⠀⠀⠁⠀⠈⠁⠘⠒⠂⠀⠀⠀⠀"
                                )
    """The black part of the Swinburne Logo formatted using braille dots"""

    HEIGHT: int = len(LOGO_BRAILLE)
    """The height of the Swinburne Logo - Equal to the number of lines in the ``LOGO_BRAILLE`` tuple"""
    WIDTH: int = len(LOGO_BRAILLE[0])
    """The width of the Swinburne Logo - all lines in the `LOGO_BRAILLE`` tuple are the same width, return length of first line"""

    def __init__(self):
        """
        Create a Text object containing the Black part of the Swinburne Logo as Braille dots on a Black Background
        """
        super().__init__('\n'.join(self.LOGO_BRAILLE), style=f'bold white on {self.LOGO_BACKGROUND}', no_wrap=True)


class _CentredText(Text):
    """
    Subclass of Text to generate a centred Text object of the specified width and style
    """
    LOGO_BACKGROUND = "#DC2D27"
    """Red Colour Swinburne Logo"""

    def __init__(self, text: str, width: int = _BlackLogo.WIDTH, style: str = 'white on black'):
        """
        Create a Text object containing centred text with the specified width and style

        :param text: The text to be rendered
        :param width: The width of the space to centre the text in, defaults to match the width of the Black Logo
        :param style: The style of the text (colour and background), defaults to 'white on black'
        """
        super().__init__(f'{text:^{width}}', style=f'white on {style}', no_wrap=True)


class _RedLogo(Table):
    """
    Subclass of Table to generate a fully blocked coloured object with LOGO_TEXT centred both horizontally and vertically in the table
    """
    LOGO_BACKGROUND = "#DC2D27"
    """Red Colour Swinburne Logo"""

    LOGO_TEXT = ['SWINBURNE', 'UNIVERSITY', 'OF TECHNOLOGY']

    def __init__(self, height: int = _BlackLogo.HEIGHT, width: int = _BlackLogo.WIDTH):
        """
        Create a Table object containing one column and ``height`` rows containing the text in ``LOGO_TEXT`` centred both horizontally and vertically

        :param height: The height of the logo - Default to match the height of the Black Logo
        :param width: The width of the logo - Default to match the width of the Black Logo
        """
        # Create table with no padding and no borders
        super().__init__(padding=0, expand=False, box=None, show_header=False, show_edge=False, pad_edge=False)

        # Add single column to table
        self.add_column(no_wrap=True, width=width)

        # Calculate number of padding lines above and below the logo text (vertical centre)
        pad_top = (height - len(self.LOGO_TEXT)) // 2
        pad_bottom = height - pad_top - len(self.LOGO_TEXT)

        # Create list of each row in the table/logo, including padding to vertically centre text
        logo_text = [''] * pad_top + self.LOGO_TEXT + [''] * pad_bottom

        # Add each row to the table as a _CentredText instance
        for row in [_CentredText(t, width=width, style=f'white on {self.LOGO_BACKGROUND}') for t in logo_text]:
            self.add_row(row)


class _SwinburneLogo(Table):
    """
    Subclass of Table to generate the full Swinburne logo by placing the black braille logo and red wordmark logo side by side
    """
    def __init__(self) -> None:
        """
        Create a Table object containing two columns and one row. Each cell contains an instance of ``_BlackLogo`` and ``_RedLogo`` respectively
        """
        # Create table with no padding and no borders
        super().__init__(padding=0, expand=False, box=None, show_header=False, show_edge=False, pad_edge=False)

        # Add both columns and the row with the two renderables
        self.add_column(no_wrap=True)
        self.add_column(no_wrap=True)
        self.add_row(_BlackLogo(), _RedLogo())


class _SwinburnePanelBody(Table):
    """
    Subclass of Table to arrange the Swinburne logo and panel text/renderable content side by side.
    """
    def __init__(self, renderable: RenderableType) -> None:
        """
        Create a Table object containing two columns and one row to form the main body of the SwinburnePanel panel

        The Table consists of the logo - as ``_SwinburneLogo`` in the left column, and the provided Renderable in the right column.

        :param renderable: The renderable to embed to the right of the Swinburne Logo
        """
        # Create table with no borders and cell padding set to nothing at top/bottom, and two at left/right
        super().__init__(padding=(0, 2), expand=False, box=None, show_header=False, show_edge=False, pad_edge=False)

        # Add both columns and the row with the two renderables
        self.add_column(no_wrap=True, vertical="middle")
        self.add_column(vertical="middle", justify="left")
        self.add_row(_SwinburneLogo(), renderable)


class SwinburnePanel(Panel):
    """
    Subclass of Panel with the Swinburne University logo embedded on the left.
    """
    def __init__(self, renderable: RenderableType, **kwargs) -> None:
        """
        Create a Panel object with the provided text set to the right of the Swinburne Logo

        An instance of ``_SwinburnePanelBody`` is created as a renderable to form the body of the panel, the panel border is set to Swinburne Red to match the
        logo and there is no space between the logo and the Panel border

        :param renderable: The renderable to embed to the right of the Swinburne Logo
        """
        # Set default border colour to Red AND default border padding to 0, 0
        kwargs.setdefault("border_style", _RedLogo.LOGO_BACKGROUND)
        kwargs.setdefault("padding", (0, 0))

        # Create the Panel with the contents being the Table we just created
        super().__init__(_SwinburnePanelBody(renderable), **kwargs)
