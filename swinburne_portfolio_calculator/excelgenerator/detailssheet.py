"""
Provides the DetailsSheet class. A subclass of BaseSheet to create a Worksheet that display detailed Portfolio results for a selected set of students
"""
# Import openpyxl Libraries
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill

# Import swinburne_portfolio_calculator classes
from ..configs import Grading
from ..calculator import MarkType, AssessmentResult, StudentResult
from .basesheet import BaseSheet


class DetailsSheet(BaseSheet):
    """
    Constructs a Worksheet within a Workbook to display detailed Portfolio completion and progress for a set of students
    """
    def __init__(self, workbook: Workbook, title_prefix: str, assessment_names: list[str], grading: Grading) -> None:
        """
        Create a worksheet within the provided workbook and initialise it with a header row and column alignment

        :param workbook: The ``Workbook`` in which to create the sheet
        :param title_prefix: String to prepend to "Results" as the name of the ``Worksheet``
        :param assessment_names: List of strings identifying the assessment names to display
        :param grading: The ``Grading`` object that will be used to calculate the total marks
        """
        self._assessment_names = assessment_names
        self._grading: Grading = grading

        super().__init__(workbook=workbook,
                         sheet_name=f'{title_prefix} Details'.strip(),
                         headers=['Student Name', 'Student ID', 'Base Marks', 'Bonus Marks', 'Total Marks'] + assessment_names,
                         # alignment=[Alignment(), Alignment(), Alignment(horizontal='center'), Alignment(horizontal='center'), Alignment(horizontal='center')] + [Alignment(horizontal='center') for _ in range(len(assessment_names))]
                         alignment_rules={Alignment(): [1, 2], Alignment(horizontal='center'): list(range(3, 6 + len(assessment_names)))}
                         )

    def append_results(self, gradebook: dict[str, StudentResult]) -> None:
        """
        Add student results from the provided ``gradebook`` as rows to the Worksheet

        :param gradebook: Dictionary of Student Results mapping student ID to an instance of ``StudentResult``
        """
        for row, sr in enumerate(gradebook.values(), start=2):
            # Extract the assessments from this StudentResult in the correct order
            assessments: list[AssessmentResult] = [next(a for a in sr.assessments if a.label == name) for name in self._assessment_names]

            # Create list of assessment results to append to student information to create row
            assessment_results = [a.result(MarkType.ACTUAL) for a in assessments]

            # Determine which columns should be coloured as 'success' or 'fail'
            fill_cell_rules: dict[PatternFill, list[int]] = {self._CELL_FILL[label]: columns
                                                             for label, expected in (('success', True), ('fail', False))
                                                             if (columns := [6 + i for i, a in enumerate(assessments) if a.passed == expected])
                                                             }

            self.append_row([sr.name, sr.student_id, sr.base[MarkType.ACTUAL], sr.bonus[MarkType.ACTUAL], f'=C{row}+D{row}'] + assessment_results, fill_cell_rules=fill_cell_rules)
