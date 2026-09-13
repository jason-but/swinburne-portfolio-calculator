"""
Provides the PortfolioGradesSummary class. A rich renderable that renders Portfolio Grade calculation information at a single Portfolio Grade Level of a
Portfolio Configuration file
"""
# Import System Libraries
from rich.console import Group
from rich.table import Table
from rich import box

# Import swinburne_portfolio_calculator sub-module classes
from swinburne_portfolio_calculator.configs import Grading, AssessmentRubric
from . import SectionRule, BulletList, MarkTable


class _PortfolioGradeRules(BulletList):
    """
    Subclass of BulletList to auto-construct a bullet-point list with the Portfolio configuration provided at the constructor
    """
    def __init__(self, grading: Grading, grade_band: int):
        """
        Create a BulletList object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param grade_band: Which Portfolio Grade Level to generate the bullet-point list for
        """
        super().__init__(label=f'📊 [bold yellow]Information about a {grading.portfolio_grade_labels[grade_band]} Portfolio', highlight=True)

        base_list = self.add('Portfolio [bold]Base[/] Grade')
        base_list.add(f'A {grading.portfolio_grade_labels[grade_band]} Portfolio grade will be scored, if [bold]ALL[/] the requirements as set out in the [bold]Minimum Requirements Table[/] below are met')
        base_list.add(f'A [bold]Portfolio Base Grade[/] of {grading.grade_bands[grade_band]} will be awarded')

        bonus_list = self.add('Portfolio [bold]Bonus[/] Marks')
        if grade_band in grading.bonus_thresholds:
            threshold = grading.bonus_thresholds[grade_band]
            grade_jump = grading.grade_jumps[grade_band]
            max_non_jump_bonus = grading.max_non_jump_bonus[grade_band]
            bonus_list.add('Points will be allocated as per the [bold]Bonus Points Table[/] below')
            bonus_list.add('These points will be summed to determine a [bold]raw points value[/]')
            bonus_list.add(f'[bold cyan]Bonus Threshold:[/] Bonus points must [bold]exceed {threshold}[/] to earn a grade jump of [bold green]+{grade_jump}[/] marks')
            scale_list = bonus_list.add('Mapping of [bold]Bonus Points[/] to [bold]Bonus Marks[/]')
            scale_list.add(f'[bold]Bonus Points[/] <= {threshold} will be scaled such that 0 [bold]Bonus Points[/] maps to 0 [bold]Bonus Marks[/] and {threshold} [bold]Bonus Points[/] maps to {max_non_jump_bonus} [bold]Bonus Marks[/]')
            scale_list.add(f'[bold]Bonus Points[/] > {threshold} will be scaled using the same linear scale for ([bold]Bonus Points[/] <= {threshold} where {threshold + 1} [bold]Bonus Points[/] maps to {grade_jump} [bold]Bonus Marks[/]')

        else:
            bonus_list.add('Marks will be allocated as per the [bold]Bonus Points Table[/] below')
            bonus_list.add('These marks will be summed to determine a [bold]raw Bonus mark[/]')

        bonus_list.add(f'Bonus Marks will be capped/restricted to the range [{grading.min_bonus_marks}, {grading.max_bonus_marks}]')


class _RequirementsTable(Table):
    """
    Subclass of Table to auto-construct and populate a table containing minimum requirements to achieve the requested Portfolio Base Grade. Calculated using
    the Grading and Assessment configuration provided at the constructor
    """
    COLUMN_HEADERS: list[str] = ['Assessment', 'Display Name', 'Assessment Result']
    """Column headers for the table. An extra column may be added if Free Spin is enabled for this Portfolio"""

    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric], grade_band: int, **kwargs):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        :param grade_band: Which Portfolio Grade Level to generate the bullet-point list for
        """
        kwargs.setdefault('title_style',   'bold blue')
        kwargs.setdefault('title_justify', 'left')
        kwargs.setdefault('show_header',   True)
        kwargs.setdefault('header_style',  'bold yellow')
        kwargs.setdefault('box',           box.HORIZONTALS)
        kwargs.setdefault('highlight',     True)

        super().__init__(title=f'✅ {grading.portfolio_grade_labels[grade_band]} Portfolio — Minimum Requirements Table', **kwargs)

        # ── Create Columns ────────────────────────────────────────────────────
        for column_name in self.COLUMN_HEADERS:  self.add_column(column_name, no_wrap=True)

        # ── Add data as rows to table ─────────────────────────────────────────
        # Only add rows where the assessment is required to achieve grade_band
        for name, rubric in assessments.items():
            min_result_for_band = min([grade for grade, band in rubric.base_eligibility.items() if band >= grade_band])
            if min_result_for_band > 0:
                self.add_row(name, rubric.display_name, grading.assessment_grade_labels[min_result_for_band])


class _BonusPointsTable(MarkTable):
    """
    Subclass of MarkTable to auto-construct and populate a Mark Table for Bonus Points earnt for each assessment and grade at the nominated grade_level using
    the Portfolio configuration provided at the constructor
    """
    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric], grade_band: int):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        :param grade_band: Which Portfolio Grade Level to generate the bullet-point list for
        """
        # Filter assessments parameter to include only assessments where at lease one result will lead to bonus points at the nominated grade_band
        # Caller responsibility to only create a table that will have bonus points - filtered results will contain at least one assessment
        has_bonus = {name: rubric for name, rubric in assessments.items() if any(v != 0 for v in rubric.bonus_weights.get(grade_band, {}).values())}

        all_assessment_results: list[int] = sorted({key for rubric in has_bonus.values() for key in rubric.bonus_weights.get(grade_band, {}).keys()})

        # ── Table and Columns created by MarkTable constructor ────────────────
        super().__init__(title=f'💰 Bonus Points Table ({grading.portfolio_grade_labels[grade_band]} Portfolio) — Points earnt per Assessment Result',
                         grade_columns=[grading.assessment_grade_labels[r] for r in all_assessment_results])

        # ── Add data as rows to table ─────────────────────────────────────────
        for name, rubric in has_bonus.items():
            self.add_row(name, rubric.display_name, *[self._format_points(rubric.bonus_weights[grade_band].get(r, 0)) for r in all_assessment_results])

    @classmethod
    def _format_points(cls, points: int) -> str:
        """Format an integer representing bonus points into text to insert into the table"""
        match points:
            case _ if points > 0: return f'[bold green]+{points}[/]'
            case _ if points < 0: return f'[bold red]{points}[/]'
            case _: return '—'


class PortfolioGradesSummary(Group):
    """
    Rich Renderable to display Portfolio Grade calculation information (at a single grade band) of a Portfolio Configuration file
    """
    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric], grade_band: int, **kwargs):
        """
        Create a Group object containing all renderables necessary to display a summary of the Portfolio Grade Calculation Information

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        :param grade_band: Which Portfolio Grade Level to generate the bullet-point list for
        """
        super().__init__(SectionRule(f'[bold green]{grading.portfolio_grade_labels[grade_band]}[/] (≥ {grading.grade_bands[grade_band]} marks) Portfolio Configuration'),
                         _PortfolioGradeRules(grading, grade_band),
                         '',
                         _RequirementsTable(grading, assessments, grade_band),
                         '',
                         _BonusPointsTable(grading, assessments, grade_band),
                         **kwargs)
