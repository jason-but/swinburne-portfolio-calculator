"""
Provides the SpecialCasesSummary class. A rich renderable that renders Special Cases configuration of a Portfolio Configuration file
"""
# Import System Libraries
from rich.console import Group
from rich.table import Table
from rich.tree import Tree
from rich import box

# Import swinburne_portfolio_calculator sub-module classes
from ..configs import Grading, AssessmentRubric
from . import UnderlinedHeader


class _SpecialCaseAssessmentTable(Table):
    """
    Subclass of Table to auto-construct and populate a table displaying the required assessment grades to qualify for a given special case
    """
    COLUMN_HEADERS: list[str] = ['Assessment Name', 'Display Name', 'Required Grade']
    """Column headers for the table"""

    def __init__(self, case_name: str, grading: Grading, assessments: dict[str, AssessmentRubric], **kwargs):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param case_name:   The name of the special case to build the table for
        :param grading:     Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   True)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=f'✅ Required Assessment Grades to achieve this Special Case', **kwargs)

        # ── Create Columns ────────────────────────────────────────────────────
        for column_name in self.COLUMN_HEADERS: self.add_column(column_name, no_wrap=True, justify='center' if column_name == 'Required Grade' else 'left')

        # ── Add data as rows to table ─────────────────────────────────────────
        for canvas_name, rubric in assessments.items():
            grade = rubric.special_cases[case_name]

            # Use binary labels for binary assessments (exactly 2 eligibility entries), otherwise use standard labels
            label = grading.binary_assessment_labels[grade] if len(rubric.base_eligibility) == 2 else grading.assessment_grade_labels[grade]

            self.add_row(canvas_name, rubric.display_name, f'[bold {'red' if grade == 0 else 'green'}]{label}[/]')


class _SpecialCaseMarkTable(Table):
    """
    Subclass of Table to auto-construct and populate a table displaying the required assessment grades to qualify for a given special case
    """
    COLUMN_HEADERS: list[str] = ['', 'Portfolio Assessment', 'Allocated Marks']
    """Column headers for the table"""

    def __init__(self, base_marks: int, bonus_marks: int, **kwargs):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param case_name:   The name of the special case to build the table for
        :param grading:     Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   True)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=f'💯 Allocated Portfolio Grades', **kwargs)

        # ── Create Columns ────────────────────────────────────────────────────
        for column_name in self.COLUMN_HEADERS: self.add_column(column_name, no_wrap=True, justify='center' if column_name == 'Allocated Marks' else 'left')

        # ── Add data as rows to table ─────────────────────────────────────────
        self.add_row('📊', 'Portfolio Base Mark', str(base_marks))
        self.add_row('💰', 'Portfolio Bonus Marks', str(bonus_marks))


class _SpecialCaseTree(Tree):
    """
    Subclass of Tree to auto-construct a Rich Tree rendering a single Special Case configuration
    """
    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric], **kwargs):
        """
        Create a Tree object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param grading:     Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model
        """
        super().__init__('🦄 [bold blue]Special Cases for this Portfolio[/]', **kwargs)

        for case_name, case_values in grading.special_cases.items():
            # Resolve the base mark back to its portfolio grade label
            base_grade_index = grading.grade_bands.index(case_values['base'])
            base_grade_label = grading.portfolio_grade_labels[base_grade_index]

            case_branch = self.add(f'🏷 [bold blue]Special Case:[/] {case_name}')
            case_branch.add(_SpecialCaseAssessmentTable(case_name=case_name, grading=grading, assessments=assessments))
            case_branch.add(_SpecialCaseMarkTable(base_marks=case_values['base'], bonus_marks=case_values['bonus']))


class SpecialCasesSummary(Group):
    """
    Rich Renderable to display Special Cases configuration of a Portfolio Configuration file
    """
    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric]):
        """
        Create a Group object containing all renderables necessary to display a summary of the Special Cases configuration

        :param grading:     Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model
                            ``[assessments]`` configuration from the TOML configuration file
        """
        super().__init__(
            UnderlinedHeader(header='Special Cases Configuration', style='bold cyan'),
            '',
            _SpecialCaseTree(grading=grading, assessments=assessments),
        )
