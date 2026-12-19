"""
Application plumbing shared by all NiceGUI applications: asset locations, stylesheet loading, the application icon, starting the native
window and resizing the native window to fit its content
"""
# Import System Libraries
import logging
import pathlib
import sys
from collections.abc import Awaitable, Callable
from typing import Final
from nicegui import app, ui

ASSETS_DIR: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parent.parent / 'assets'
"""Directory containing the assets, located in the top level of the ``swinburne_portfolio_calculator`` package (required)"""
STYLESHEET: Final[pathlib.Path] = ASSETS_DIR / 'appgui.css'
"""CSS used by all NiceGUI applications (required)"""
LOGO_PATH: Final[pathlib.Path] = ASSETS_DIR / 'logo.png'
"""Logo displayed to the left of the title (optional - the title block is displayed without a logo if this file does not exist)"""
ICON_PNG: Final[pathlib.Path] = ASSETS_DIR / 'icon.png'
"""Square application icon for the title bar and taskbar, preferred on Linux/macOS (optional)"""
ICON_ICO: Final[pathlib.Path] = ASSETS_DIR / 'icon.ico'
"""Square application icon for the title bar and taskbar, preferred on Windows (optional)"""

REQUIRED_ASSETS: Final[tuple[pathlib.Path, ...]] = (STYLESHEET, LOGO_PATH, ICON_PNG, ICON_ICO)
"""List of assets to search and confirm existence"""


def validate_assets() -> None:
    """
    Check that the assets directory and all required asset files exist

    Should be called prior to running the application to print an immediate error message

    :raises FileNotFoundError: If the assets directory or any required asset file does not exist. The message lists every missing path
    """
    if not ASSETS_DIR.is_dir(): raise FileNotFoundError(f'Assets directory not found: {ASSETS_DIR}')

    missing = [path for path in REQUIRED_ASSETS if not path.is_file()]
    if missing: raise FileNotFoundError(f'Required asset file(s) not found: {", ".join(str(path) for path in missing)}')


def load_stylesheet() -> None:
    """
    Add the application stylesheet to the current page.

    Should be called when constructing the page. Stylesheet is checked by ``validate_assets()``

    :raises FileNotFoundError: If the stylesheet has been removed since start-up
    """
    ui.add_css(STYLESHEET)


def find_application_icon() -> pathlib.Path | None:
    """
    Locate the application icon file, preferring the format best suited to the current platform, Windows should use ICON_ICO while other platforms should use
    ICON_PNG

    :return: Path to the icon file, or ``None`` if neither icon file exists
    """
    candidates = (ICON_ICO, ICON_PNG) if sys.platform == 'win32' else (ICON_PNG, ICON_ICO)
    return next((icon for icon in candidates if icon.is_file()), None)


def run_native_app(root: Callable[[], None] | Callable[[], Awaitable[None]], title: str, window_size: tuple[int, int]) -> None:
    """
    Validate the assets, then start the NiceGUI application in a native desktop window using the application icon for the title bar and taskbar

    This call blocks until the application is shut down.

    :param root: Root page function building the page for each client. May be async
    :param title: Window title
    :param window_size: Initial window size as ``(width, height)`` in pixels
    :raises FileNotFoundError: If the assets directory or a required asset file does not exist (see :func:`validate_assets`)
    """
    validate_assets()

    icon = find_application_icon()
    if icon is not None: app.native.start_args['icon'] = str(icon)

    # Run the application, setting the page as root with the provided title, icon and window size. Application is run in native mode
    ui.run(root, title=title, favicon=icon, native=True, window_size=window_size, reload=False, show_welcome_message=False)


async def fit_window_to_content(width: int, logger: logging.Logger | None = None) -> None:
    """
    Resize the native window height to fit the page content so no scroll bar is shown initially

    If the content is taller than the available screen height, the window is limited to the screen height and the page scrolls as normal.
    Does nothing when not running in native mode. Must be awaited from within a NiceGUI page context after the client has connected.

    Any failure to measure or resize the window is caught and logged at debug level - a window that is not resized is not an error.

    :param width: Window width in pixels to keep while resizing
    :param logger: Optional logger used to report a failed resize at debug level
    """
    window = app.native.main_window
    if window is None: return

    try:
        # Measure after the browser has laid out the page:
        #  - content: full height of the rendered page
        #  - frame: height of the window title bar/borders (outer - inner)
        #  - screen: usable screen height (excluding taskbar/dock)
        sizes = await ui.run_javascript(code='''
            await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            return {content: document.documentElement.scrollHeight,
                    frame: Math.max(0, window.outerHeight - window.innerHeight),
                    screen: window.screen.availHeight};
        ''',
                                        timeout=3.0)
        height = min(int(sizes['content']) + int(sizes['frame']), int(sizes['screen']))
        window.resize(width, height)
    except Exception as e:
        if logger is not None:
            logger.debug(f'Unable to resize window to fit content: {e}')
