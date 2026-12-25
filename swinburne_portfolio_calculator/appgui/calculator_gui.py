"""
Create and display GUI for the ``portfolio_calculator`` application after grades have been downloaded and calculated
"""
# Import System Libraries
from collections.abc import Callable

from nicegui import run, ui

# Import submodule HTML formatting functions
from .native import load_stylesheet, fit_window_to_content
from .common_widgets import quit_button, title_block
from .calculator_legend import CalculatorLegend
from .calculator_database import LoadedData, LoadStatus, CalculatorDB
from .calculator_resultspanel import ResultsPanel
from .calculator_studentselect import StudentSelector
from .calculator_loading import LoadingDialog


LoadFunction = Callable[[LoadStatus], LoadedData]
"""Blocking function that loads all data, reporting progress by updating the supplied ``LoadStatus``"""


class CalculatorGUI:
    """
    Interactive User Interface for the ``portfolio_calculator`` application, allowing users to explore calculated results
    """
    def __init__(self, data: LoadedData, title: str) -> None:
        """
        Build the primary user interface AFTER assessments have been downloaded from Canvas and calculated by the Portfolio Calculator

        :param data: Loaded Portfolio configuration, course name and student results
        :param title: Application title displayed in the title block
        :raises ValueError: If ``data`` contains no student results
        """
        # Store the application database
        self._database: CalculatorDB = CalculatorDB(data=data)

        # Create the instance managing the ResultsPanel
        self._results_panel: ResultsPanel = ResultsPanel(database=self._database)

        with ui.column().classes('w-full max-w-5xl mx-auto p-4 gap-4'):
            with ui.row().classes('w-full items-center no-wrap'):
                # Title block with logo, title, and quit button
                title_block(title=title, subtitle=self._database.course_name)
                ui.space()
                quit_button(props='color=negative unelevated')

            # Student information block, with callback when selected student is changed or the the reset button is pressed
            StudentSelector(database=self._database, on_student_change=self._results_panel.refresh, on_reset_explore=self._reset_explore)

            # ResultsPanel for currently selected student
            with ui.card().classes('w-full'):
                self._results_panel.build()

            # Legend Panel at bottom of GUI
            _ = CalculatorLegend()

    def _reset_explore(self) -> None:
        """
        Reset Explore Button callback

        Reset the grades for the Explore column in the database and rebuild the ResultsPanel to reflect the change
        """
        self._database.reset_explore()
        self._results_panel.refresh()


class CalculatorErrorGUI:
    """
    Error Message User Interface for the ``portfolio_calculator`` application, displayed when the results could not be loaded
    """
    def __init__(self, title: str, error: Exception, completed_steps: list[str]) -> None:
        """
        Build the user interface displaying an error raised while loading the configuration or downloading results from Canvas

        :param title: Application title displayed in the title block
        :param error: Exception raised while setting up
        :param completed_steps: Loading steps completed before the error, displayed to show where loading failed
        """
        with ui.column().classes('w-full max-w-5xl mx-auto p-4 gap-4'):
            with ui.row().classes('w-full items-center no-wrap'):
                title_block(title=title, subtitle='Unable to load Portfolio results')
                ui.space()
                quit_button(props='color=negative unelevated')

            with ui.card().classes('w-full gap-3'):
                # Display any successfully completed steps
                if completed_steps:
                    with ui.row().classes('items-center gap-3'):
                        ui.icon('info', size='2.5rem', color='primary')
                        ui.label('Completed before the error:').classes('text-h6 text-primary')
                    with ui.column().classes('gap-0 text-caption text-grey-8'):
                        for step in completed_steps:
                            ui.label(step)

                # Display the error message
                with ui.row().classes('items-center gap-3'):
                    ui.icon('error', size='2.5rem', color='negative')
                    ui.label('Portfolio results could not be loaded').classes('text-h6 text-negative')

                # Include the exception type, as some exceptions (eg. KeyError) have a message that is meaningless on its own
                ui.code(f'{type(error).__name__}: {error}', language='text').classes('w-full')


class CalculatorApp:
    """
    Main Application Interface for the ``portfolio_calculator`` application.

    First builds and displays a ``LoadingDialog`` UI while Canvas results are downloaded, prior to building and displaying a ``CalculatorGUI`` instance to
    manage the primary interface.

    After construction, pass the ``build_page()`` to ``run_native_app()`` as the root page to execute the application

    The loaded data is kept by this instance, so a page reload displays the results again without downloading from Canvas.
    """

    def __init__(self, title: str, window_width: int, load_data: LoadFunction) -> None:
        """
        Create the application. No user interface is built until NiceGUI calls :meth:`build_page`

        :param title: Application title displayed in the title block of every stage
        :param window_width: Window width in pixels, kept when the window height is fitted to the content
        :param load_data: Blocking function that loads all data, reporting progress by updating the supplied ``LoadStatus``. Runs in a worker
                          thread via ``run.io_bound()``. Any exception it raises is displayed by :class:`CalculatorErrorGUI`
        """
        self._title = title
        self._window_width = window_width
        self._load_data = load_data
        self._data: LoadedData | None = None

    async def build_page(self) -> None:
        """
        Root page: display the loaded results, or load them first while showing the loading dialog

        The page is delivered to the browser at ``await client.connected()``, so the loading dialog is visible during the download and the
        download is not limited by the page response timeout. If loading fails the error is displayed in the window instead of the results.
        """
        load_stylesheet()
        content = ui.column().classes('w-full')
        await ui.context.client.connected()

        if self._data is None:
            # Create an empty LoadStatus instance and Dialog Instance to display progress
            status = LoadStatus()
            dialog = LoadingDialog(title=self._title, subtitle='Downloading Portfolio Assessments...', status=status)

            try:
                # Execute the provided ``_load_data()`` function which will populate ``status`` as it runs and eventually return the loaded data as type ``LoadedData``
                self._data = await run.io_bound(self._load_data, status)
            except Exception as error:
                # Error downloading and calculating the Portfolio Results, display the CalculatorErrorGUI interface in the current context and then close the application
                dialog.close()
                with content:
                    CalculatorErrorGUI(title=self._title, error=error, completed_steps=status.log)
                return
            dialog.close()

        # Portfolio results successfully downloaded and calculated - construct the ``CalculatorGUI`` interactive application interface
        with content:
            CalculatorGUI(data=self._data, title=self._title)

        # Show any warnings while loading before resizing the window
        self._show_warnings(self._data.warnings)
        await fit_window_to_content(self._window_width)

    @staticmethod
    def _show_warnings(warnings: list[str]) -> None:
        """
        Display non-fatal loading problems as a notification that stays open until dismissed

        :param warnings: Warning messages to display. Nothing is displayed if empty
        """
        if warnings:
            ui.notify('\n'.join(warnings), type='warning', multi_line=True, timeout=0, close_button='OK')
