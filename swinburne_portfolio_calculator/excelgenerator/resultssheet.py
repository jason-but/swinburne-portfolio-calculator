"""
Provides the ResultsSheet class. A subclass of BaseSheet to create a Worksheet that display overall Portfolio results for a selected set of students
"""
# Import openpyxl Libraries
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill

# Import swinburne_portfolio_calculator classes
from ..calculator import MarkType, StudentResult
from .basesheet import BaseSheet


class ResultsSheet(BaseSheet):
    """
    Constructs a Worksheet within a Workbook to display overall Portfolio results for a set of students
    """
    def __init__(self, workbook: Workbook, title_prefix: str, min_pass_base_grade: int, max_pass_base_grade: int) -> None:
        """
        Create a worksheet within the provided workbook and initialise it with a header row and column alignment

        :param workbook: The ``Workbook`` in which to create the sheet
        :param title_prefix: String to prepend to "Results" as the name of the ``Worksheet``
        :param min_pass_base_grade: Total scores below this value result in a FAILED Portfolio - may result in applying a ``PatternFill`` of "fail" to that student row
        :param max_pass_base_grade: Total scores above this value result in a MAX-GRADE Portfolio - may result in applying a ``PatternFill`` of "fail" to that student row
        """
        self._min_pass_base_grade = min_pass_base_grade
        self._max_pass_base_grade = max_pass_base_grade

        # Call base class constructor with fixed column names and alignment
        super().__init__(workbook=workbook,
                         sheet_name=f'{title_prefix} Results'.strip(),
                         headers=['Student Name', 'Student ID', 'Base Marks', 'Bonus Marks', 'Total Marks', 'Reason for calculated Base Grade'],
                         alignment_rules={Alignment(): [1, 2, 6], Alignment(horizontal='center'): [3, 4, 5]}
                         )

    def append_results(self, gradebook: dict[str, StudentResult], colour_rows: bool) -> None:
        """
        Add student results from the provided ``gradebook`` as rows to the Worksheet

        :param gradebook: Dictionary of Student Results mapping student ID to an instance of ``StudentResult``
        :param colour_rows: If ``True``, colour all rows of failing students and those whose total mark is at least the maximum Base Mark
        """
        for row, sr in enumerate(gradebook.values(), start=2):
            # Calculate student total grade
            total = sr.base[MarkType.ACTUAL] + sr.bonus[MarkType.ACTUAL]

            # Determine which band the total grade is (0: FAIL(< self._min_pass_base_grade), 1: PASS, 2: MAX (>= self._max_pass_base_grade)
            band = (total >= self._min_pass_base_grade) + (total >= self._max_pass_base_grade)

            # If row should be coloured (colour_rows is True and (grade is max or fail)), set all columns to the appropriate PatternFill, otherwise dictionary will be {}
            fill_cell_rules: dict[PatternFill, list[int]] = {[self._CELL_FILL['fail'], self._CELL_FILL['none'], self._CELL_FILL['success']][band]: list(range(1, self._num_columns + 1))
                                                             for _ in [1] if colour_rows and band != 1
                                                             }

            # Add student data to Worksheet
            self.append_row([sr.name, sr.student_id, sr.base[MarkType.ACTUAL], sr.bonus[MarkType.ACTUAL], f'=C{row}+D{row}', sr.reason[MarkType.ACTUAL]], fill_cell_rules=fill_cell_rules)
