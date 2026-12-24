"""
Create and display the ResultsPanel display for the currently selected student in the CalculatorDB instance for the ``portfolio_rubric`` application
"""
# Import System Libraries
from collections.abc import Callable
from typing import Self, NamedTuple

from nicegui import ui

# Import submodule defining Student and Assessment Results from the Portfolio Calculator
from .. import AssessmentResult, StudentResult, MarkType

# Import submodule HTML formatting functions
from .text import text_presentation
from .rubric_html import tip_highlight, tip_positive
from .calculator_database import CalculatorDB
from .calculator_styles import STYLE_SUBMITTED, STYLE_PROJECTED, EXPLORE_FAIL_CLASS, result_text_style


ExploreGradeHandler = Callable[[int, int], None]
"""Function signature of callback function when the grade selector is changed. (``func(assessment_index: int, selected_grade: int) -> None:)"""
ExploreFreespinHandler = Callable[[bool], None]
"""Function signature of callback function when the Free Spin selector is changed. (``func(freespin_used: bool) -> None:)"""


ASSESSMENT_TITLE = 'Assessment'
"""Title of the column hosting the assessment name titles"""
FIXED_COLUMNS: list[tuple[MarkType, str]] = [(MarkType.ACTUAL, 'Actual Result'),
                                             (MarkType.BARE_MINIMUM, 'Bare Minimum'),
                                             (MarkType.BEST_POSSIBLE, 'Highest Possible')
                                             ]
"""The three columns calculated directly by StudentResult as (mark type, column title)"""
EXPLORE_TITLE = 'Explore'
"""Title of the fourth column, calculated from a separate StudentResult using the Explore selections"""
GRID_COLUMNS = 'minmax(10rem, 2fr) repeat(4, minmax(6.5rem, 1fr))'
"""CSS grid template: a wide label column followed by the four result columns"""

FREESPIN_TIP_HTML = (f'If the {tip_highlight("Free Spin")} is {tip_positive("still available")}, then the {tip_highlight("lowest score")} in '
                     f'{tip_highlight("one")} {tip_positive("eligible")} {tip_highlight("assessment only")} (see the {tip_highlight("Portfolio Rubric")}) will '
                     f'be {tip_highlight("excluded")} when calculating the {tip_highlight("Portfolio Base")} mark')
"""Hover text of the (i) icon beside the Free Spin label (safe HTML, styled by ``.cfg-tip`` in ``assets/appgui.css``)"""


class ResultsPanel:
    """Refreshable panel of assessment results and Portfolio marks. Unsubmitted assessments have an Explore selector in the last column"""
    class MarkColumn(NamedTuple):
        """Source of the marks displayed in one result column"""
        title: str
        """Column title"""
        result: StudentResult
        """Student result the marks are taken from"""
        mark_type: MarkType
        """Mark type to display from ``result``"""

    def __init__(self, database: CalculatorDB) -> None:
        """
        Create the panel. Call :meth:`build` to add it to the current NiceGUI context

        :param database: Application database holding the selected student and Explore selections
        """
        self._database = database

    # ── HTML Building Methods ───────────────────────────────────────────────────────────
    # Callback functions to call when user selects an option in dropdown grade boxes
    # ────────────────────────────────────────────────────────────────────────────────────
    def _set_explore_grade(self, index: int, grade: int) -> None:
        """
        Handle a change of an Explore grade selector: store the selection and rebuild the panel

        The whole panel is rebuilt so the marks are recalculated and the selector colour tracks failing (0) selections.

        :param index: Index of the assessment within the student's ``assessments`` list
        :param grade: Selected grade
        """
        self._database.set_explore_grade(index, grade)
        self.refresh()

    def _set_explore_freespin(self, used: bool) -> None:
        """
        Handle a change of the Free Spin Explore selector: store the selection and rebuild the panel

        :param used: ``True`` if the Free Spin should be treated as used
        """
        self._database.set_explore_freespin(used)
        self.refresh()

    # ── Data Retrieval Methods ──────────────────────────────────────────────────────────
    # Return data based on the calculated results for the currently selected student
    # ────────────────────────────────────────────────────────────────────────────────────
    def mark_columns(self) -> list[ResultsPanel.MarkColumn]:
        """
        Return a list of MarkColumn types summarising result details for the currently selected student in the database

        :return: Column sources in display order
        """
        result = self._database.current_result()
        return [ResultsPanel.MarkColumn(title, result, mark_type) for mark_type, title in FIXED_COLUMNS] + [ResultsPanel.MarkColumn(EXPLORE_TITLE, self._database.explore_result(), MarkType.ACTUAL)]

    # ── HTML Building Methods ───────────────────────────────────────────────────────────
    # Methods to construct various parts of the HTML display containing student results
    # ────────────────────────────────────────────────────────────────────────────────────
    @staticmethod
    def column_header_row() -> None:
        """
        Add a row of column titles to the current result grid
        """
        ui.label(ASSESSMENT_TITLE).classes('font-bold text-grey-8')
        for title in [t for _, t in FIXED_COLUMNS] + [EXPLORE_TITLE]:
            ui.label(title).classes('font-bold text-grey-8 text-center')

    @staticmethod
    def result_cell(text: str, style: str) -> None:
        """
        Add a centred result cell to the current result grid

        :param text: Cell text. Symbols are forced to text presentation so they follow the text colour
        :param style: CSS classes applied to the text (see :mod:`.explorer_styles`)
        """
        ui.label(text_presentation(text)).classes(f'text-center {style}')

    def build_assessment_rows(self, on_explore_grade: ExploreGradeHandler, on_explore_freespin: ExploreFreespinHandler) -> None:
        """
        Add all assessment results and the Free Spin (if enabled) to the current display

        :param on_explore_grade: Callback function to set when an Explore grade selector changes: ``on_explore_grade(assessment_index: int, grade: int) -> None:``
        :param on_explore_freespin: Callback function to set when the Free Spin Explore selector changes: ``on_explore_freespin(used: bool) -> None:``
        """

        def build_freespin_row(result: StudentResult) -> None:
            """
            Add the Free Spin row to the current display. This value in the Explore column is a selector only when the Free Spin has not been used

            :param result: Result of the currently selected student
            """
            assert self._database.portfolio.freespin.display_name is not None
            assert self._database.portfolio.freespin.display_name is not None
            # Free Spin label with a hover (i) icon explaining how the Free Spin is applied. The row keeps both in the first grid cell
            with ui.row().classes('items-center gap-1 no-wrap'):
                ui.label(self._database.portfolio.freespin.display_name)
                with ui.icon('info', size='xs').classes('text-grey-6 cursor-help'):
                    with ui.tooltip().classes('cfg-tip').props('max-width="24rem"'):
                        ui.html(FREESPIN_TIP_HTML, sanitize=False)
            used_text = 'Used' if result.freespin_used else 'Available'

            # Set fixed value of all fixed columns
            for _ in FIXED_COLUMNS: self.result_cell(used_text, STYLE_SUBMITTED if result.freespin_used else STYLE_PROJECTED)

            # Set value in Explore column
            if result.freespin_used:
                self.result_cell(used_text, STYLE_SUBMITTED)
            else:
                ui.select(options={False: 'Available', True: 'Used'}, value=self._database.explore_freespin_used(),
                          on_change=lambda e: on_explore_freespin(bool(e.value))).props('dense outlined options-dense').classes('w-full')

        def build_assessment_row(index: int, assessment: AssessmentResult, explore_grade: int | None) -> None:
            """
            Add a row for one assessment to the current display. The value in the Explore column is a selector if the assessment has not be submitted

            :param index: Index of the assessment within the student's ``assessments`` list
            :param assessment: Assessment result to display
            :param explore_grade: Selected Explore grade if the assessment is unsubmitted, otherwise ``None``
            """
            ui.label(assessment.label)

            # Set fixed value of all fixed columns
            for mark_type, _ in FIXED_COLUMNS:
                # Using mark_type ensures that the bare minimum and best possible columns get appropriate grades for unsubmitted assessments
                self.result_cell(assessment.result(mark_type), result_text_style(assessment, mark_type))

            # Set value in Explore column
            if assessment.grade is not None or explore_grade is None:
                # Grade is fixed and not a selectable field
                self.result_cell(assessment.result(MarkType.ACTUAL), result_text_style(assessment, MarkType.ACTUAL))
                return

            # Create dropdown selection box of available grades with matching styles
            failing = explore_grade == 0
            options = {grade: text_presentation(assessment.labels[grade]) for grade in sorted(assessment.rubric.base_eligibility)}
            ui.select(options=options, value=explore_grade, on_change=lambda e: on_explore_grade(index, e.value)) \
                .props('dense outlined options-dense' + (' color=negative' if failing else '')) \
                .classes('w-full' + (f' {EXPLORE_FAIL_CLASS}' if failing else ''))

        # Extract Portfolio results for the currently selected student
        result: StudentResult = self._database.current_result()
        # Extract all currently selected grades in the Explore column for the currently selected student
        explore_grades: dict[int, int] = self._database.explore_grades()

        # Optionally add the Free Spin row of results
        if self._database.freespin_enabled: build_freespin_row(result)

        # Add all assessment rows
        for index, assessment in enumerate(result.assessments): build_assessment_row(index, assessment, explore_grades.get(index))

    def build_mark_rows(self, columns: list[ResultsPanel.MarkColumn]) -> None:
        """
        Add rows containing the selected students calculated Portfolio Base, Bonus and Total marks for each marking column

        :param columns: Sources of the marks for each result column
        """
        grading = self._database.grading
        ui.label('Portfolio Base Marks').classes('font-bold')
        for column in columns:
            with ui.row().classes('justify-center items-center gap-1 no-wrap'):
                ui.label(str(column.result.base[column.mark_type])).classes('font-bold')
                with ui.icon('info', size='xs').classes('text-grey-6 cursor-help'):
                    ui.tooltip(f'Reason: {column.result.reason[column.mark_type]}').classes('text-body2 max-w-xs')

        ui.label('Portfolio Bonus Marks').classes('font-bold')
        for column in columns:
            ui.label(str(column.result.bonus[column.mark_type])).classes('text-center font-bold')

        ui.label('Portfolio Total').classes('font-bold')
        for column in columns:
            total = column.result.total[column.mark_type]
            failed = column.result.base[column.mark_type] < grading.grade_bands[1]
            ui.badge(f'{total} ({self._database.portfolio_grade_label(total)})',
                     color='negative' if failed else 'primary').classes('justify-self-center text-sm')

    def build_base_mark_reasons(self, columns: list[ResultsPanel.MarkColumn]) -> None:
        """
        Add a collapsible section showing, for each result column, the assessments that resulted in these Base Mark as a card of chips

        The expanded/collapsed state is kept in the Explorer state so it survives panel rebuilds.

        :param columns: Sources of the marks for each result column
        """
        # Find the maximum possible Base Mark for this Portfolio
        max_base_mark: int = max(self._database.grading.grade_bands)

        with ui.expansion('Expand to see what assessments have resulted in these Base Marks being allocated', icon='help_outline',
                          value=self._database.reasons_expanded,
                          on_value_change=lambda e: setattr(self._database, 'reasons_expanded', e.value)).classes('w-full'):
            with ui.grid(columns=2).classes('w-full gap-3'):
                for column in columns:
                    # Get the actual Base Mark for this column
                    base_mark: int = column.result.base[column.mark_type]

                    # Set colours for reason text based on achieved base mark
                    chip_colour, chip_text_colour = ('green-1', 'green-10') if base_mark >= max_base_mark else ('red-1', 'red-10')

                    with ui.card().tight().classes('p-3 gap-1'):
                        ui.label(f'{column.title}: {base_mark}').classes('font-bold')
                        reasons = [reason.strip() for reason in column.result.reason[column.mark_type].split(',')]
                        # Label followed by comma separated chips - the row wraps, so chips continue on the next line when the card is full
                        with ui.row().classes('gap-1 items-center'):
                            ui.label('Assessments causing this result:').classes('font-bold')
                            for reason in reasons:
                                with ui.row().classes('reason-item gap-0 items-center no-wrap'):
                                    ui.chip(reason, color=chip_colour, text_color=chip_text_colour).props('dense square').classes('m-0')

    # ── NiceGUI Building Methods ────────────────────────────────────────────────────────
    # Methods to build the NiceGUI display and handle refreshing the display
    # ────────────────────────────────────────────────────────────────────────────────────
    @ui.refreshable_method
    def build(self: Self) -> None:
        """
        Add (or rebuild) the results panel for the currently selected student
        """
        columns: list[ResultsPanel.MarkColumn] = self.mark_columns()

        with ui.grid(columns=GRID_COLUMNS).classes('w-full items-center gap-x-4 gap-y-2'):
            self.column_header_row()
            self.build_assessment_rows(on_explore_grade=self._set_explore_grade, on_explore_freespin=self._set_explore_freespin)
            ui.separator().classes('col-span-full my-2')
            self.build_mark_rows(columns=columns)
        self.build_base_mark_reasons(columns=columns)

    def refresh(self) -> None:
        """
        Rebuild the panel, for example after the selected student or Explore selections have changed
        """
        self.build.refresh()
