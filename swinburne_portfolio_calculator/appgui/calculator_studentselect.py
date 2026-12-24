"""
Create and display the Student Selection display for the ``portfolio_rubric`` application allowing changing the results panel between different students.
"""
# Import System Libraries
from collections.abc import Callable

from nicegui import events, ui

# Import submodule HTML formatting functions
from .calculator_database import CalculatorDB


class StudentSelector:
    """User Interface showing all student details with a searchable name selector when more than one student is available"""

    def __init__(self, database: CalculatorDB, on_student_change: Callable[[], None], on_reset_explore: Callable[[], None]) -> None:
        """
        Add the student selection panel to the current NiceGUI context

        :param database: Application database holding the selected student and Explore selections
        :param on_student_change: Called after a different student has been selected in ``state`` (``func() -> None:``)
        :param on_reset_explore: Called when the Reset Explore button is clicked (``func() -> None:``)
        """
        self._database = database
        self._on_student_change = on_student_change

        with ui.card().classes('w-full'):
            with ui.row().classes('w-full items-center gap-6'):
                # Add the student ID field
                with ui.column().classes('gap-0 w-40'):
                    ui.label('Student ID').classes('text-caption text-grey-7')
                    self._id_label = ui.label(database.student_id).classes('text-h6')

                # Add the student name field
                if len(database.student_options) > 1:
                    # Searchable by name - the select displays the name while its value is the Student ID
                    ui.select(options=database.student_options, value=database.student_id, label='Student Name', with_input=True,
                              on_change=self._handle_student_change).props('outlined dense').classes('w-80')
                else:
                    # Only one student (student running the program, or filters selected a single student) - no dropdown required
                    with ui.column().classes('gap-0'):
                        ui.label('Student Name').classes('text-caption text-grey-7')
                        ui.label(database.current_result().name).classes('text-h6')

                ui.space()

                # Add the button to reset the Explore column drop down boxes
                ui.button('Reset Explore', icon='restart_alt', on_click=on_reset_explore).props('flat')

    def _handle_student_change(self, event: events.ValueChangeEventArguments) -> None:
        """
        Handle a change of the student selector

        :param event: Change event. ``event.value`` is the chosen Student ID. Unknown IDs (eg. cleared input) are ignored
        """
        if self._database.select_student(event.value):
            # When a new student is selected, update the student ID text and call the registered callback to update the application ``ResultsPanel``
            self._id_label.set_text(event.value)
            self._on_student_change()
