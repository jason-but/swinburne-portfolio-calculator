"""
Provides the BaseSheet class. A super class to create a Worksheet within an Excel Spreadsheet to add and display formatted student results
"""
# Import System Libraries
import logging
from typing import Any

# Import openpyxl Libraries
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from openpyxl.styles import PatternFill, Font, Alignment, Color
from openpyxl.utils import get_column_letter


class BaseSheet:
    """
    Provides a Base Class to create a Worksheet within a Workbook formatted to suit adding student results to a spreadsheet

    Intended to be overloaded to format the sheet contents and colours
    """
    _CELL_FILL: dict[Any, PatternFill] = {'none': PatternFill(),
                                          'header': PatternFill("solid", fgColor="d9d9d9"),
                                          'fail': PatternFill("solid", fgColor="f4b084"),
                                          'success': PatternFill("solid", fgColor="a9d08e"),
                                          'possible': PatternFill("solid", fgColor="92cddc")
                                          }
    """Internal dictionary mapping a string descriptor to a PatternFill object to define cell formatting"""

    _CELL_FONTS: dict[Any, Font] = {'header': Font(bold=True, size=12),
                                    'green': Font(bold=True, italic=True, color="548235"),
                                    'red': Font(bold=True, italic=True, color="c00000")
                                    }
    """Internal dictionary mapping a string descriptor to a Font object to define cell text formatting"""

    def __init__(self, workbook: Workbook, sheet_name: str, headers: list[str], alignment_rules: dict[Alignment, list[int]]):
        """
        Create a worksheet within the provided workbook and initialise it with a header row and column alignment

        :param workbook: The ``Workbook`` in which to create the sheet
        :param sheet_name: The name of the ``Worksheet``
        :param headers: List of strings containing the column headers to insert into the first row
        :param alignment_rules: Dictionary mapping an ``Alignment`` object to which columns that alignment should be applied to
        """
        self._log = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__class__.__name__}')
        self._log.info(f'Creating Excel Worksheet "{sheet_name}"')

        self.worksheet: Worksheet = workbook.create_sheet(title=sheet_name)

        # Initialise counters storing the number of rows and columns in this sheet
        self._num_rows = 0
        self._num_columns = len(headers)

        self._alignment_mapping = self._calc_property_mapping(alignment_rules)

        # Create the Header Row - header Font and PaternFill applied to all columns
        self.append_row(headers, font_cell_rules={self._CELL_FONTS['header']: list(range(1, len(headers) + 1))}, fill_cell_rules={self._CELL_FILL['header']: list(range(1, len(headers) + 1))})

    # ── Private Methods ───────────────────────────────────────────────────────
    @classmethod
    def _calc_property_mapping(cls, rules: dict[Any, list[int]]) -> dict[int, Any]:
        """
        Internal method to calculate a dictionary mapping column numbers to a property to apply to that cell, used to help ``append_row()`` in applying the
        selected properties to the correct columns

        :param rules: Dictionary mapping a cell property to a list of columns that property should be applied to
        :return:      Dictionary mapping column number to the allocated property
        """
        return {col: prop for prop, cols in rules.items() for col in cols}

    # ── Public Methods ────────────────────────────────────────────────────────
    def append_row(self, cell_contents: list[Any], font_cell_rules: dict[Font, list[int]] | None = None, fill_cell_rules: dict[Any, list[int]] | None = None) -> None:
        """
        Append one row of cells to the end of the worksheet and:
         - Increment the internal ``self._num_rows`` counter to track the number of rows populated with data
         - Calculate dictionary mapping column numbers to allocated ``Font``s and ``PatternFill``s
         - For each column, apply column alignment as stored in ``self._alignment_mapping`` as well as any allocated ``Font`` and ``PatternFill``

        :param cell_contents:   list of cell contents
        :param font_cell_rules: dictionary mapping a ``Font`` object to which columns that font should be applied to
        :param fill_cell_rules: dictionary mapping a ``PaternFill`` object to which columns that pattern fill should be applied to
        """
        self._log.debug(f'  Appending row ({self._num_rows}): {cell_contents}')

        # Append the cell contents to the end of the Worksheet and increment parameter counting the number of rows
        self.worksheet.append(cell_contents)
        self._num_rows += 1

        # Determine which Fonts and or PatternFill need to be applied to which columns - Alignments are determined in constructor
        font_mapping: dict[int, Font] = self._calc_property_mapping(font_cell_rules) if font_cell_rules else {}
        fill_mapping: dict[int, PatternFill] = self._calc_property_mapping(fill_cell_rules) if fill_cell_rules else {}

        for col in range(1, self._num_columns + 1):
            cell = self.worksheet.cell(row=self._num_rows, column=col)
            if col in self._alignment_mapping: cell.alignment = self._alignment_mapping[col]
            if col in fill_mapping: cell.fill = fill_mapping[col]
            if col in font_mapping: cell.font = font_mapping[col]

    def finalise_sheet(self, tab_colour: Color | None = None) -> None:
        """
        Finalise properties across the sheet including setting column widths AND applying an auto-filter to  all data in the sheet

        May not be perfect due to variable width fonts

        :param tab_colour: Optional OpenPyXL Color instance indicating colour to set for the Worksheet Tab
        """
        self._log.info('  Setting column widths on sheet')
        for col in self.worksheet.columns:
            # find the width of the header column (need to add padding for the filter dropdown)
            # Find the longest string in column. All columns will have contents, so this is a safe call
            header_width = len(str(col[0].value)) + 4
            column_width = max(len(str(cell.value)) if cell.value is not None else 0 for cell in col)
            self.worksheet.column_dimensions[col[0].column_letter].width = max(column_width, header_width) + 2

            self._log.debug(f'    Column {col[0].column_letter} - Setting width to {max(header_width, column_width) + 2}')

            # Could be better but only works with Excel. Suggests to Excel to re-size column when opening file
            self.worksheet.column_dimensions[col[0].column_letter].auto_size = True

        # Apply an auto-filter to all rows and columns that contain data
        self._log.info(f'  Applying auto-filter to {self._num_columns} columns and {self._num_rows} rows')
        self.worksheet.auto_filter.ref = f"A1:{get_column_letter(self._num_columns)}{self._num_rows}"

        # If specified, set the worksheet Tab Colour
        if tab_colour:
            self._log.info(f'  Setting sheet tab colour RGB(#{tab_colour.rgb})')
            self.worksheet.sheet_properties.tabColor = tab_colour.rgb
