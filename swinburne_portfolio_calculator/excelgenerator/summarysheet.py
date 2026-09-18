"""
Provides the SummarySheet class. A class to create a Worksheet that summarise total Portfolio Results for a quick overview
"""
# Import system Libraries
import logging
from datetime import datetime

# Import swinburne_portfolio_calculator classes
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

# Import swinburne_portfolio_calculator classes
from ..configs import Unit
from .portfoliolevelcolours import PortfolioLevelColours


class SummarySheet:
    """
    Constructs a Worksheet within a Workbook to display summarised overall Portfolio results
    """
    # Configuration for formatting the title block at top of Worksheet
    _TITLE_WIDTH: int = 5
    """Number of columns to merge to form the Worksheet Title Cell"""
    _TITLE_FONT: dict[str, Font] = {'title': Font(size=18, bold=True, color='FFFFFF'),
                                    'label': Font(bold=True),
                                    'value': Font()
                                    }
    """Internal dictionary mapping a string descriptor to a Font object to define cell formatting for the Worksheet Title and MetaData Cells"""
    _TITLE_FILL: dict[str, PatternFill] = {'title': PatternFill(patternType='solid', fgColor='1F4E78'),
                                           'label': PatternFill(patternType='solid', fgColor='D9E2F3'),
                                           'value': PatternFill()
                                           }
    """Internal dictionary mapping a string descriptor to a PatternFill object to define cell formatting for the Worksheet Title and MetaData Cells"""
    _TITLE_ALIGN: dict[str, Alignment] = {'title': Alignment(horizontal="center", vertical="center"),
                                          'label': Alignment(),
                                          'value': Alignment()
                                          }
    """Internal dictionary mapping a string descriptor to an Alignment object to define cell formatting for the Worksheet Title and MetaData Cells"""
    _TITLE_BORDER: dict[str, Border] = {'metadata': Border(top=Side(style="thin"), bottom=Side(style="thin"))}
    """Internal dictionary mapping a string descriptor to a Border object to define cell formatting for the Worksheet Title and MetaData Cells"""

    # Configuration for formatting the Grade Distribution Table within the Worksheet
    _GRADE_FONTS: dict[str, Font] = {'title': Font(size=14, bold=True, color="FFFFFF"),
                                     'headers': Font(bold=True, color="FFFFFF"),
                                     'total_row': Font(bold=True)
                                     }
    """Internal dictionary mapping a string descriptor to a Font object to define cell formatting for the Grade Distribution Table Cells"""
    _GRADE_FILL = {'title': PatternFill(patternType='solid', fgColor='1F4E78'),
                   'headers': PatternFill(patternType='solid', fgColor='4472C4'),
                   'HD': PatternFill("solid", fgColor=PortfolioLevelColours[4]),
                   'D':  PatternFill("solid", fgColor=PortfolioLevelColours[3]),
                   'C':  PatternFill("solid", fgColor=PortfolioLevelColours[2]),
                   'P':  PatternFill("solid", fgColor=PortfolioLevelColours[1]),
                   'N':  PatternFill("solid", fgColor=PortfolioLevelColours[0]),
                   }
    """Internal dictionary mapping a string descriptor to a PatternFill object to define cell formatting for the Grade Distribution Table Cells"""
    _GRADE_ALIGN: dict[str, Alignment] = {'title': Alignment(horizontal="center"),
                                          'data': Alignment(horizontal="center")
                                          }
    """Internal dictionary mapping a string descriptor to an Alignment object to define cell formatting for the Grade Distribution Table Cells"""

    # Configuration for overall Worksheet formatting
    _COLUMN_WIDTHS: dict[str, int] = {'A': 16, 'B': 20, 'C': 20, 'D': 20, 'E': 16}
    """Internal dictionary mapping a Worksheet Column to the width to apply to that column"""

    def __init__(self, workbook: Workbook, unit: Unit, course_name: str):
        """
        Modify the default worksheet within the provided workbook and initialise it with a title

        :param workbook: The ``Workbook`` in which to create the sheet
        :param unit: Instance of ``Unit`` containing Unit information (Unit Code and Unit Name)
        :param course_name: Canvas Course Name to insert into the MetaData block of the Worksheet
        """
        self._log = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__class__.__name__}')
        self._log.info(f'Creating Excel Summary Worksheet')

        self._worksheet = workbook.active
        self._worksheet.title = "Summary"

        self._unit = unit
        self._course_name = course_name

    # ── Private Methods ───────────────────────────────────────────────────────
    def _add_title(self, start_row: int, start_column: int) -> int:
        """
        Add a title to the sheet

        :param start_row: The row number in the worksheet at which to insert the title
        :param start_column: The column number in the worksheet at which to insert the title
        :return: row number where it is safe to insert the next row
        """
        self._log.debug(f'  Adding title at Row({start_row}) Column({start_column})')
        self._worksheet.merge_cells(start_row=start_row, start_column=start_column, end_row=start_row, end_column=start_column + self._TITLE_WIDTH - 1)

        title_cell = self._worksheet.cell(row=start_row, column=start_column)
        title_cell.value = 'Portfolio Results Summary'
        title_cell.font = self._TITLE_FONT['title']
        title_cell.fill = self._TITLE_FILL['title']
        title_cell.alignment = self._TITLE_ALIGN['title']

        self._worksheet.row_dimensions[start_row].height = 28

        return start_row + 2

    def _add_metadata_group(self, metadata: list[tuple[str, str]], start_row: int, label_columns: tuple[int, int], value_columns: tuple[int, int]) -> int:
        """
        Add a MetaData Group to the sheet

        :param metadata: List of tuples mapping to metadata (label, value) to insert into the Worksheet
        :param start_row: The row number in the worksheet at which to insert the MetaData
        :param label_columns: Tuple containing first and last column number to merge to create the Label field in the Worksheet
        :param value_columns: Tuple containing first and last column number to merge to create the Value field in the Worksheet
        :return: row number where it is safe to insert the next row
        """
        border = self._TITLE_BORDER['metadata']

        self._log.debug(f'    Adding MetaData Group ({metadata}) at Row({start_row}) Column({label_columns[0]})')
        for row, (label, value) in enumerate(metadata, start=start_row):
            self._worksheet.merge_cells(start_row=row, start_column=label_columns[0], end_row=row, end_column=label_columns[1])
            label_cell = self._worksheet.cell(row=row, column=label_columns[0], value=label)
            label_cell.font = self._TITLE_FONT['label']
            label_cell.fill = self._TITLE_FILL['label']
            label_cell.alignment = self._TITLE_ALIGN['label']

            self._worksheet.merge_cells(start_row=row, start_column=value_columns[0], end_row=row, end_column=value_columns[1])
            value_cell = self._worksheet.cell(row=row, column=value_columns[0], value=value)
            value_cell.font = self._TITLE_FONT['value']
            value_cell.fill = self._TITLE_FILL['value']
            value_cell.alignment = self._TITLE_ALIGN['value']

            for column in range(label_columns[0], value_columns[1] + 1): self._worksheet.cell(row=row, column=column).border = border

        return start_row + len(metadata) + 1

    def _add_metadata(self, start_row: int, start_column: int) -> int:
        """
        Add the Portfolio MetaData to the sheet

        The MetaData label spans two cells, while the Value field spans three. This is to help ensure that long Unit names will fit in the spreadsheet

        :param start_row: The row number in the worksheet at which to insert the MetaData
        :param start_column: The column number in the worksheet at which to insert the MetaData
        :return: row number where it is safe to insert the next row
        """
        label_columns = (start_column, start_column)
        value_columns = (label_columns[1] + 1, label_columns[1] + 4)

        metadata: list[list[tuple[str, str]]] = [[('Unit Code', self._unit.code), ('Unit Name', self._unit.name)],
                                                 [('Canvas Course', self._course_name)],
                                                 [('Generated on', datetime.now().strftime('%d %b %Y %H:%M'))]
                                                 ]

        self._log.debug('  Adding MetaData')

        for group in metadata: start_row = self._add_metadata_group(group, start_row, label_columns, value_columns)

        return start_row + 1

    def _add_distribution_table(self, distribution: dict[str, int], start_row: int, start_column: int) -> None:
        """
        Add the Grade Distribution Table to the sheet

        :param distribution: Dictionary mapping string Grade descriptors to number of students achieving that grade
        :param start_row: The row number in the worksheet at which to insert the MetaData
        :param start_column: The column number in the worksheet at which to insert the MetaData
        """
        grade_table_header_row = start_row + 1
        grade_table_data_row = grade_table_header_row + 1
        total_row = grade_table_data_row + len(distribution)
        student_count_column = start_column + 1
        student_count_column_letter = get_column_letter(student_count_column)
        percentage_column = start_column + 2

        self._log.debug(f'  Adding distribution ({distribution}) to sheet at Row({start_row}) Column({start_column})')

        # Add Grade Distribution Table Title cell
        self._worksheet.merge_cells(start_row=start_row, start_column=start_column, end_row=start_row, end_column=start_column + 2)
        title_cell = self._worksheet.cell(row=start_row, column=start_column, value="Grade Distribution", )
        title_cell.font = self._GRADE_FONTS['title']
        title_cell.fill = self._GRADE_FILL['title']
        title_cell.alignment = self._GRADE_ALIGN['title']

        # Add Header row for Grade Distribution Table
        headers = ['Grade', 'Students', 'Percentage']
        for col, value in enumerate(headers, start=start_column):
            cell = self._worksheet.cell(row=grade_table_header_row, column=col, value=value)
            cell.font = self._GRADE_FONTS['headers']
            cell.fill = self._GRADE_FILL['headers']
            cell.alignment = self._GRADE_ALIGN['data']

        # Populate data in Grade Distribution Title
        for row, (grade, count) in enumerate(distribution.items(), start=grade_table_data_row):
            grade_cell = self._worksheet.cell(row=row, column=start_column, value=grade)
            grade_cell.alignment = self._GRADE_ALIGN['data']
            if grade in self._GRADE_FILL: grade_cell.fill = self._GRADE_FILL[grade]

            student_cell = self._worksheet.cell(row=row, column=student_count_column, value=distribution[grade])
            student_cell.alignment = self._GRADE_ALIGN['data']

            percentage_cell = self._worksheet.cell(row=row, column=percentage_column, value=f'=IF(${student_count_column_letter}${total_row}=0,0,{student_count_column_letter}{row}/${student_count_column_letter}${total_row})')
            percentage_cell.alignment = self._GRADE_ALIGN['data']
            percentage_cell.number_format = "0.0%"

        # Add the cells in the Grade Distribution Table Total row
        total_cell = self._worksheet.cell(row=total_row, column=start_column, value="Total")
        total_cell.font = self._GRADE_FONTS['total_row']
        total_cell.alignment = self._GRADE_ALIGN['data']

        student_cell = self._worksheet.cell(row=total_row, column=student_count_column, value=f"=SUM({student_count_column_letter}{start_row + 1}:{student_count_column_letter}{total_row - 1})")
        student_cell.font = self._GRADE_FONTS['total_row']
        student_cell.alignment = self._GRADE_ALIGN['data']

        # Make Excel Table from Grade Distribution Table
        first_column = get_column_letter(start_column)
        last_column = get_column_letter(percentage_column)

        table = Table(displayName='GradeDistribution', ref=f'{first_column}{grade_table_header_row}:{last_column}{total_row}')
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showFirstColumn=False, showLastColumn=False, showRowStripes=True, showColumnStripes=False)
        self._worksheet.add_table(table)

    # ── Public Methods ────────────────────────────────────────────────────────
    def populate(self, distribution: dict[str, int]) -> None:
        """
        Populate the default worksheet with the previously provided Unit Information and the Grade Distribution provided via ``distribution``

        :param distribution: Dictionary mapping string Grade descriptors to number of students achieving that grade
        """
        # Populate the Worksheet with the Title, MetaData, and Grade Distribution Table
        metadata_row = self._add_title(start_row=1, start_column=1)
        grade_table_row = self._add_metadata(start_row=metadata_row, start_column=1)
        self._add_distribution_table(distribution={grade: count for grade, count in distribution.items() if count > 0}, start_row=grade_table_row, start_column=2)

        # Set column Widths
        self._log.debug(f'  Setting Worksheet Columns Widths {self._COLUMN_WIDTHS}')
        for column, width in self._COLUMN_WIDTHS.items(): self._worksheet.column_dimensions[column].width = width
