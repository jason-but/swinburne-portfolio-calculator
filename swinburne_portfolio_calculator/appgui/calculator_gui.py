"""
Create and display GUI for the ``portfolio_calculator`` application after grades have been downloaded and calculated
"""
# Import System Libraries
from nicegui import ui

# Import submodule HTML formatting functions
from .common_widgets import quit_button, title_block
from .calculator_legend import CalculatorLegend
# from .explorer_models import LoadedData
from .calculator_database import LoadedData, CalculatorDB
from .calculator_resultspanel import ResultsPanel
from .calculator_studentselect import StudentSelector


class CalculatorGUI:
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
