"""
Provides the FailResultsSheet class. A subclass of BaseSheet to create a Worksheet that display overall Portfolio results for a Failing students
"""
# Import openpyxl Libraries
from openpyxl import Workbook
from openpyxl.styles import Alignment

# Import swinburne_portfolio_calculator classes
from ..calculator import MarkType, StudentResult
from .basesheet import BaseSheet


class FailResultsSheet(BaseSheet):
    """
    Constructs a Worksheet within a Workbook to display overall Portfolio results for failing students
    """
    def __init__(self, workbook: Workbook, title_prefix: str) -> None:
        """
        Create a worksheet within the provided workbook and initialise it with a header row and column alignment

        :param workbook:     The ``Workbook`` in which to create the sheet
        :param title_prefix: String to prepend to "Results" as the name of the ``Worksheet``
        """
        # Call base class constructor with fixed column names and alignment
        super().__init__(workbook=workbook,
                         sheet_name=f'{title_prefix} Results'.strip(),
                         headers=['Student Name', 'Student ID', 'Base Marks', 'Bonus Marks', 'Total Marks', 'Missing Assessments', 'Assessment Summary'],
                         alignment_rules={Alignment(): [1, 2, 6, 7], Alignment(horizontal='center'): [3, 4, 5]}
                         )

    def append_results(self, gradebook: dict[str, StudentResult]) -> None:
        """
        Add student results from the provided ``gradebook`` as rows to the Worksheet

        :param gradebook: Dictionary of Student Results mapping student ID to an instance of ``StudentResult``
        """
        for row, sr in enumerate(gradebook.values(), start=2):
            # Add student data to Worksheet
            self.append_row([sr.name, sr.student_id, sr.base[MarkType.ACTUAL], sr.bonus[MarkType.ACTUAL], f'=C{row}+D{row}', sr.missing, sr.summary[MarkType.ACTUAL]])
