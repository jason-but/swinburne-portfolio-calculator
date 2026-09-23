"""
Provides the FailGradeSummary class. A rich renderable that renders Portfolio Fail Grade calculation information of a Portfolio Configuration file
"""
# Import System Libraries
from itertools import zip_longest
from rich.console import Group

# Import swinburne_portfolio_calculator sub-module classes
from ..configs import Grading, AssessmentRubric
from . import UnderlinedHeader, BulletList, MarkTable


class _FailBaseMarkRules(BulletList):
    """
    Subclass of BulletList to auto-construct a bullet-point list with the Portfolio configuration provided at the constructor
    """
    def __init__(self, fail_mark_bands: list[int]):
        """
        Create a BulletList object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param fail_mark_bands: List of integers representing the allowed Fail Portfolio Base Marks from the TOML configuration file
        """
        super().__init__(label='❌ [bold blue]Fail Portfolio Base Mark Calculation Rules', highlight=True)

        self.add('A Portfolio [bold red]FAIL[/] occurs when not [bold green]ALL[/] mandatory assessments are passed')

        rules_list = self.add('The [bold blue]Portfolio Base Mark[/] will be calculated as per the following rules')
        rules_list.add('Marks will be allocated as per the [bold red]Fail Portfolio Base Grade Table[/] below')
        rules_list.add('These marks will be summed to determine a [bold red]raw Fail mark[/]')
        bands_list = rules_list.add('The [bold blue]Portfolio Base Mark[/] will be set to the [bold blue]highest[/] value in the [bold blue]Fail Mark Bands[/] list that does [bold red]NOT exceed[/] the [bold red]raw Fail mark[/]')
        bands_list.add(f'Fail Mark Bands: {', '.join(f'{band}' for band in fail_mark_bands)}')


class _FailMarkTable(MarkTable):
    """
    Subclass of MarkTable to auto-construct and populate a Mark Table for Fail Grade Mark Calculation with the Portfolio configuration provided at the constructor
    """
    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric]):
        """
        Create a Table object with fixed structure from the provided Portfolio Configuration Pydantic models

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        """
        all_assessment_results: list[int] = sorted({key for rubric in assessments.values() for key in rubric.fail_points})

        column_labels: dict[int, str] = {r: a if a == b else (a or b) if not (a and b) else f'{a}/{b}'
                                         for r, (a, b) in enumerate(zip_longest(grading.assessment_grade_labels, grading.binary_assessment_labels))}

        # ── Table and Columns created by MarkTable constructor ────────────────
        super().__init__(title='❌ Fail Portfolio Base Grade Table — Marks earnt per Assessment Result',
                         grade_columns=[column_labels[r] for r in all_assessment_results])

        # ── Add data as rows to table ─────────────────────────────────────────
        for name, rubric in assessments.items():
            self.add_row(name, rubric.display_name, *[str(rubric.fail_points.get(r, '')) for r in all_assessment_results])


class FailGradeSummary(Group):
    """
    Rich Renderable to display Portfolio Fail Grade calculation information of a Portfolio Configuration file
    """
    def __init__(self, grading: Grading, assessments: dict[str, AssessmentRubric]):
        """
        Create a Group object containing all renderables necessary to display a summary of the Portfolio Fail Grade Calculation

        :param grading: Pydantic ``Grading`` Model containing ``[grading]`` configuration from the TOML configuration file
        :param assessments: Dictionary mapping the Canvas Assessment name to corresponding Pydantic ``AssessmentRubric`` Model containing an individual assessment
                            ``[grading]`` configuration from the TOML configuration file
        """
        super().__init__(UnderlinedHeader(header=f'Fail ({grading.portfolio_grade_labels[0]}) Portfolio Configuration', style='bold red'),
                         _FailBaseMarkRules(fail_mark_bands=grading.fail_mark_bands),
                         '',
                         _FailMarkTable(grading, assessments))
