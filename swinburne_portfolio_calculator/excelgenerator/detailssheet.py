"""
Provides the DetailsSheet class. A subclass of BaseSheet to create a Worksheet that display detailed Portfolio results for a selected set of students
"""
# Import openpyxl Libraries
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill, Font

# Import swinburne_portfolio_calculator classes
from ..configs import FreeSpin, Grading
from ..calculator import MarkType, AssessmentResult, StudentResult
from .basesheet import BaseSheet


class DetailsSheet(BaseSheet):
    """
    Constructs a Worksheet within a Workbook to display detailed Portfolio completion and progress for a set of students
    """
    def __init__(self, workbook: Workbook, freespin: FreeSpin, assessment_names: list[str], grading: Grading, *, sheet_name: str | None = None, title_prefix: str | None = None) -> None:
        """
        Create a worksheet within the provided workbook and initialise it with a header row and column alignment

        :param workbook: The ``Workbook`` in which to create the sheet
        :param freespin: The ``FreeSpin`` object will be used to determine if the Portfolio supports a Free Spin and to introduce an extra column with this result
        :param assessment_names: List of strings identifying the assessment names to display
        :param grading: The ``Grading`` object that will be used to calculate the total marks
        :param title_prefix: String to prepend to "Results" as the name of the ``Worksheet``
        """
        if (title_prefix is None) == (sheet_name is None): raise ValueError('Exactly one of title_prefix or sheet_name must be provided')

        sheet_name = sheet_name if sheet_name else f'{title_prefix} Details'

        self._assessment_names: list[str] = assessment_names
        self._freespin_enabled: bool = freespin.enabled
        self._grading: Grading = grading
        self._assessments_column = 7 if self._freespin_enabled else 6

        super().__init__(workbook=workbook,
                         sheet_name=sheet_name,
                         headers=['Student Name', 'Student ID', 'Base Marks', 'Bonus Marks', 'Total Marks'] + ([freespin.display_name] if self._freespin_enabled else []) + assessment_names,
                         alignment_rules={Alignment(): [1, 2], Alignment(horizontal='center'): list(range(3, self._assessments_column + len(assessment_names)))}
                         )

    @staticmethod
    def _assessment_fill(ar: AssessmentResult, mark_type: MarkType) -> str:
        if ar.passed: return 'success'
        return 'possible' if ar.adjusted_grade(mark_type) > 0 else 'fail'

    def append_results(self, gradebook: dict[str, StudentResult], mark_type: MarkType = MarkType.ACTUAL) -> None:
        """
        Add student results from the provided ``gradebook`` as rows to the Worksheet

        :param gradebook: Dictionary of Student Results mapping student ID to an instance of ``StudentResult``
        :param mark_type: Mark Type to use for this result
        """
        for row, sr in enumerate(gradebook.values(), start=2):
            # Create data for the free spin column, empty list (no column) if Portfolio does not support a Free Spin
            freespin_col = ['Free Spin Used' if sr.freespin_used else 'Free Spin Available'] if self._freespin_enabled else []

            # Determine whether the Free Spin column should be coloured 'red' or 'green'
            font_cell_rules: dict[Font, list[int]] | None = {self._CELL_FONTS['red' if sr.freespin_used else 'green']: [6]} if self._freespin_enabled else None

            # Extract the assessments from this StudentResult in the correct order
            assessments: list[AssessmentResult] = [next(a for a in sr.assessments if a.label == name) for name in self._assessment_names]

            # Create list of assessment results to append to student information to create row
            assessment_results = [a.result(mark_type) for a in assessments]

            # Determine which columns should be coloured as 'success' or 'fail'
            fill_cell_rules: dict[PatternFill, list[int]] = {self._CELL_FILL[label]: columns
                                                             for label in ('success', 'possible', 'fail')
                                                             if (columns := [self._assessments_column + i for i, a in enumerate(assessments) if self._assessment_fill(a, mark_type) == label])
                                                             }

            # Add student data to Worksheet
            self.append_row(cell_contents=[sr.name, sr.student_id, sr.base[mark_type], sr.bonus[mark_type], f'=C{row}+D{row}'] + freespin_col + assessment_results,
                            font_cell_rules=font_cell_rules, fill_cell_rules=fill_cell_rules)
