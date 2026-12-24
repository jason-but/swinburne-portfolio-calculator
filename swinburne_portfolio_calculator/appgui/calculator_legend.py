"""
Create and display the Legend ``portfolio_calculator`` application showing information about how to parse/read the GUI
"""
# Import System Libraries
from nicegui import ui

# Import submodule HTML formatting functions
from .calculator_styles import STYLE_MISSING, STYLE_PROJECTED, STYLE_SUBMITTED


class CalculatorLegend:
    """User Interface showing all student details with a searchable name selector when more than one student is available"""

    def __init__(self) -> None:
        """
        Add legend to the bottom of the application window
        """
        with ui.card().classes('w-full gap-1'):
            with ui.column().classes('gap-0 text-caption'):
                ui.label('Bold: recorded in Canvas').classes(STYLE_SUBMITTED)
                ui.label('Italic: projected for unsubmitted assessments').classes(STYLE_PROJECTED)
                ui.label('Red: failed or not submitted').classes(STYLE_MISSING)
                ui.html('<span class="font-bold">Explore Column:</span> Results for unsubmitted assessments are initialised to the lowest '
                        'grade and can be changed to see potential outcomes', sanitize=False).classes('text-black')
