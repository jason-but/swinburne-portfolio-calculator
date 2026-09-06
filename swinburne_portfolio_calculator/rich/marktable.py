"""
Provides the MarkTable class. A rich renderable that renders a table containing grading/mark information
"""
# Import System Libraries
from rich.table import Table
from rich import box


class MarkTable(Table):
    """
    Subclass of Table to auto-construct an empty table formatted to contain grading/mark information
    """
    COLUMN_HEADERS: list[str] = ['Assessment', 'Display Name', 'Assessment Result']
    """Column headers for the table. Extra columns are added to represent all the possible grades"""

    def __init__(self, *, title: str, grade_columns: list[str], **kwargs) -> None:
        """
        Create a Table object with semi-fixed structure from the provided Portfolio Configuration Pydantic models

        This only creates the table with layout, title, and columns. Rows are still required to be added

        The table is created with a fake header and two rows:
          - Row 1: ``Assessment | Display Name | Assessment Mark | <empty header>``
          - Row 2: ``           |              | <grade labels...>``

        :param title: Title to apply to the ``MarkTable`` instance
        :param grade_columns: A list of strings containing all possible grade labels which are then used as column labels
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   False)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=title, **kwargs)

        num_grade_cols = len(grade_columns)

        # ── Create Columns ────────────────────────────────────────────────────
        # Column headers not displayed, created for clarity
        for column_name in self.COLUMN_HEADERS[:-1]:  self.add_column(column_name, no_wrap=True)
        for label in grade_columns: self.add_column(label, justify='center')

        # ── First row of Table Header ─────────────────────────────────────────
        # Fixed column headers, populate all grade column headers as empty, this happens on row 2
        super().add_row(*self.COLUMN_HEADERS, *[''] * (num_grade_cols - 1), style=self.header_style)

        # ── Second row of Table Header ────────────────────────────────────────
        super().add_row(*[''] * (len(self.COLUMN_HEADERS) - 1), *[label for label in grade_columns], style=self.header_style, end_section=True)
