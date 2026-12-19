"""
Widgets shared by all NiceGUI applications
"""
# Import System Libraries
from nicegui import app, ui

# Import GUI native functions
from .native import LOGO_PATH


def title_block(title: str, subtitle: str) -> None:
    """
    Add the application title block to the current NiceGUI context

    The block contains the logo (if the file exists) to the left of the title, with the subtitle displayed underneath the title. The logo is displayed twice as
    wide as it is high.

    :param title: Main title text (normally the application title)
    :param subtitle: Application subtitle text
    """
    with ui.row().classes('items-center gap-4 no-wrap'):
        if LOGO_PATH.is_file():
            ui.image(LOGO_PATH).props('fit=contain no-spinner').classes('h-16 w-32 shrink-0')
        with ui.column().classes('gap-0'):
            ui.label(title).classes('text-h5 leading-tight')
            ui.label(subtitle).classes('text-grey-7')


def quit_button(*, props: str = 'flat color=negative') -> None:
    """
    Add a button to the current NiceGUI context that shuts down the application when clicked

    :param props: Quasar properties applied to the button (controls the button appearance)
    """
    ui.button('Quit', icon='close', on_click=app.shutdown).props(props)
