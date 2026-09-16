"""
Portfolio Calculator - description placeholder
"""
import logging
import pathlib
import sys

import argparse

from pydantic import ValidationError

import canvasapi
import canvasapi.course
from rich.console import Console
from rich.progress import Progress
from rich.prompt import PromptType, InvalidResponse

from swinburne_portfolio_calculator import PortfolioConfig, AssessmentRubric, AssessmentResult, StudentResult
from swinburne_portfolio_calculator.configs import CanvasAPIConfig

import rich.console, rich.logging, rich.panel, rich.status, rich.spinner, rich.live
import rich.prompt

from swinburne_portfolio_calculator.portfoliolog import PortfolioLog
from swinburne_portfolio_calculator.canvasmanager import CanvasManager
from swinburne_portfolio_calculator.calculator.studentresult import MarkType
from swinburne_portfolio_calculator.rich import SwinburnePanel, SectionRule, UnderlinedHeader
from .portfoliocalcargparser import PortfolioCalcArgParser
from swinburne_portfolio_calculator.excelgenerator import ExcelGenerator


class ListPrompt(rich.prompt.IntPrompt):
    response_type = int

    def __init__(self, prompt: str = '', *, choices: list[canvasapi.course.Course], **kwargs):
        self._course_list: list[canvasapi.course.Course] = choices

        super().__init__(prompt=prompt, choices=[str(i + 1) for i in range(len(self._course_list))], **kwargs)

    def pre_prompt(self) -> None:
        self.console.print(UnderlinedHeader(header='Select Canvas Shell', style='bold blue'))

        for i, item in enumerate(self._course_list, start=1):
            self.console.print(f'[bold cyan]{i:>2}[/] {item.name}')

    def process_response(self, value: str) -> canvasapi.course.Course:
        index = super().process_response(value) - 1

        return self._course_list[index]




class AppStatus(rich.status.Status):
    def __init__(self, text: str, *, spinner: str = 'aesthetic', spinner_style='bold green', text_style='bold white', console: rich.console.Console | None = None):
        self._text_style = text_style

        super().__init__(f'[{text_style}]{text}[/]', spinner=spinner, spinner_style=spinner_style, console=console)

    def update(self, status) -> None:
        super().update(status=f'[{self._text_style}]{status}[/]')


def main():
    # Create rich console and application logger
    console = rich.console.Console(stderr=True)
    logger = PortfolioLog(console=console, app_log=logging.getLogger('portfolio_chkconfig'))

    try:
        # Parse command line arguments
        args = PortfolioCalcArgParser(description=__doc__, arglist=['Portfolio configuration:portfolio_config', 'Portfolio configuration:canvasapi_config',
                                                                    'Canvas:filter_students', 'Canvas:filter_classes', 'Canvas:select_offering',
                                                                    'Output:excel_path', 'Output:upload_canvas',
                                                                    'Extra functionality:help', 'Extra functionality:verbose', 'Extra functionality:version']).parse_args()

        # Configure logging level
        logger.set_level(args.log_level)

        console.print(SwinburnePanel('[bold]Swinburne Portfolio Calculator[/]\n\nAnd here is some more text...'))

        # ── Step 1: Load configuration files ────────────────────────────────────────────────
        console.print(SectionRule(f'⚙️ Loading Portfolio Configuration Files ⚙️'))
        # status.update(status='Loading and validating Portfolio Configurations...')

        rubric = PortfolioConfig.from_file(args.portfolio_config)
        console.print(f'✅ {args.portfolio_config.name}: Portfolio configuration validated')

        canvas_token = CanvasAPIConfig.from_file(args.canvasapi_config).canvas_token
        console.print(f'✅ {args.canvasapi_config.name}: Canvas Token configuration validated')

        # ── Step 2: Validate Canvas Unit ────────────────────────────────────────────────────
        console.print(SectionRule(f'🌏 Validating Canvas Unit 🌏'))
        canvas = CanvasManager(str(rubric.canvas.base_url), canvas_token, rubric)

        # ── Step 2a: Select Unit ────────────────────────────────────────────────────────────
        with rich.live.Live(AppStatus('Fetching Canvas Unit Details...'), console=console, refresh_per_second=10, transient=True):
            all_units = canvas.find_user_units(rubric.unit.code)

        if args.select_offering:
            canvas.select_unit(ListPrompt.ask(prompt=f'Enter a number between [b]1[/b] and [b]{len(all_units)}[/b]', choices=all_units) if len(all_units) > 1 else all_units[0])
        else:
            logger.app_log.info(f'Selecting most recent offering of Unit')
            canvas.select_unit(all_units[0])

        console.print(f'📚 Selected unit: {canvas.unit.name}')

        # ── Step 2b: Validate Unit Assessments ──────────────────────────────────────────────
        with rich.live.Live(AppStatus('Validating Portfolio Assessments are in Canvas Shell...'), console=console, refresh_per_second=10, transient=True) as live:
            canvas.validate_portfolio_assessments(assessment_names=rubric.assessments.keys(),
                                                  base_assessment_name=rubric.canvas.portfolio_base_assignment,
                                                  bonus_assessment_name=rubric.canvas.portfolio_bonus_assignment,
                                                  freespin_assessment_name=rubric.freespin.canvas_name if rubric.freespin.enabled else None)

            if rubric.freespin.enabled: console.print(f'✅ Validated Free Spin Assessment ({rubric.freespin.canvas_name})')
            console.print(f'✅ Validated all {len(rubric.assessments)} Portfolio Assessments')
            console.print(f'✅ Validated Portfolio Base Marks Assessment ({rubric.canvas.portfolio_base_assignment})')
            console.print(f'✅ Validated Portfolio Bonus Marks Assessment ({rubric.canvas.portfolio_bonus_assignment})')

        # ── Step 3: Download Gradebook ──────────────────────────────────────────────────────
        console.print(SectionRule('💯 Downloading Canvas Gradebook 💯'))

        progress = rich.progress.Progress()
        status = AppStatus('Swinburne Portfolio Calculator')
        with rich.live.Live(rich.console.Group(progress, status), console=console, refresh_per_second=10, transient=True) as live:
            # ── Step 3a: Download Student Details ───────────────────────────────────────────
            status.update(f'Downloading Student details...')
            canvas.select_students(student_filter=args.filter_students, section_filter=args.filter_classes)
            console.print(f'👨‍🎓 {len(canvas.students)} students selected to calculate results for')

            # ── Step 3b: Download Portfolio Grades ──────────────────────────────────────────
            status.update(f'Downloading Student grades...')
            if rubric.freespin.enabled:
                canvas.update_freespin_gradebook()
                console.print(f'🎁 {canvas.freespin_gradebook_str}')

            task = progress.add_task(description="💯 Downloading Portfolio Gradebook", total=canvas.result_count)
            for result in canvas.update_portfolio_gradebook():
                progress.update(task, advance=result)

            console.print(progress)
            progress.remove_task(task)
            console.print(f'💯 {canvas.portfolio_gradebook_str}')

        # ── Step 4: Calculating Portfolio Results ───────────────────────────────────────────
        console.print(SectionRule('📊 Calculating Portfolio Results 📊'))

        gradebook: dict[str, StudentResult] = {}
        for s1 in canvas.students:
            try:
                gradebook[canvas.students[s1].sis_user_id] = StudentResult(name=canvas.students[s1].name,
                                                                           student_id=canvas.students[s1].sis_user_id,
                                                                           sid=canvas.students[s1].id,
                                                                           freespin_config=rubric.freespin,
                                                                           grading=rubric.grading,
                                                                           freespin_used=canvas.freespin_gradebook[s1],
                                                                           assessments=[AssessmentResult(rubric=assessment,
                                                                                                         grade=canvas.portfolio_gradebook[s1][canvas_name],
                                                                                                         labels=rubric.grading.binary_assessment_labels
                                                                                                         if len(assessment.base_eligibility) == 2 else rubric.grading.assessment_grade_labels)
                                                                                        for canvas_name, assessment in rubric.assessments.items()]
                                                                           )
            except (ValidationError, KeyError, TypeError) as e:
                pass

        # Calculate results summary
        #  - Outer loop creates a list of tuples addressing [grade_label, grade_for_band, grade_for_next_band] (where grade_for_next_band is None if there is no next Band)
        #  - Comprehension maps grade_label to count of total results in gradebook within the bands
        results_summary = [f'{label}({sum((lower <= value.total[MarkType.ACTUAL] < upper if upper is not None else lower <= value.total[MarkType.ACTUAL]) for value in gradebook.values())})'
                           for label, lower, upper in zip(rubric.grading.portfolio_grade_labels, rubric.grading.grade_bands, [*rubric.grading.grade_bands[1:], None])
                           ]
        console.print(f'📊 Portfolio Results Summary: {', '.join(results_summary)}')

        # ── Step 5: Output Results (spreadsheet and/or Canvas ───────────────────────────────
        if args.excel_path or args.upload_canvas: console.print(SectionRule('📈 Output Results 📈'))

        if args.excel_path:
            output_filename: pathlib.Path = args.excel_path[0] / (args.excel_path[1] if len(args.excel_path) > 1 else f'{rubric.unit.code}_Portfolio.xlsx')

            excel = ExcelGenerator(gradebook=gradebook, unit=rubric.unit, canvas_name=canvas.unit.name, grading=rubric.grading, assessment_names=[a.display_name for a in rubric.assessments.values()])
            excel.generate(output_filename)

            console.print(f'📈 Generated Excel Spreadsheet {output_filename}')

        if args.upload_canvas:
            console.print(f'❌ Uploading to Canvas not supported yet (📤)')

        # ── Finished ────────────────────────────────────────────────────────────────────────
        console.print(SectionRule(''))

        # Need to check results for:
        #                   Spreadsheet    New
        # Cui, Yingyi         50 + 11    50 + 12
        # Peiris, Ayona       70 + 7     70 + 4
        # Sisodiya, Kushal    70 + 13    70 + 12
        # Stephens, Simone    50 + 13    50 + 14
        # Xu, Zihan           50 + 11    50 + 12
        # Zhang, Jiajin       50 + 11    50 + 12

    except Exception as e:
        if logger.app_log.isEnabledFor(logging.DEBUG):
            console.print_exception()
        else:
            console.print_exception()
        logger.app_log.error(e)
        sys.exit(1)
