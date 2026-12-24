"""
Portfolio Calculator - description placeholder
"""
import logging
import pathlib
import sys

from pydantic import ValidationError

from rich.progress import Progress

from swinburne_portfolio_calculator import PortfolioConfig, AssessmentResult, StudentResult
from .configs import CanvasAPIConfig

import rich.console, rich.logging, rich.panel, rich.status, rich.spinner, rich.live
import rich.prompt
import rich.table

from canvasresults import CanvasResults

from .portfoliolog import PortfolioLog
from .calculator.studentresult import MarkType
from .apptui import SwinburnePanel, AppStatus, SectionRule, ListPrompt
from .portfoliocalcargparser import PortfolioCalcArgParser
from .excelgenerator import ExcelGenerator


def _panel_table(config_file: pathlib.Path, output: str) -> rich.table.Table:
    # Create and print the SwinburnePanel
    panel_table = rich.table.Table(title='Swinburne Portfolio Calculator', title_style="bold blue not italic", title_justify='left', box=None,
                                   padding=(0, 1, 0, 0))
    panel_table.add_column('')
    panel_table.add_column('', min_width=40)
    panel_table.add_row('[bold yellow]Filename:[/]', config_file.name)
    panel_table.add_row('', '')
    panel_table.add_row('[bold yellow]Output:[/]', output)

    return panel_table


def _portfolio_grade(score: int | float | None) -> int | None:
    """Convert raw Canvas grade into an integer grade as required by the Portfolio Calculator"""
    return None if score is None else round(score)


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
        logging.getLogger('canvasresults').setLevel(args.log_level)

        console.print(SwinburnePanel(_panel_table(args.portfolio_config,
                                                  output=" and ".join(filter(None, ["Excel Spreadsheet" if args.excel_path else "", "Upload to Canvas" if args.upload_canvas else ""])) or "No output"
                                                  )))

        # ── Step 1: Load configuration files ────────────────────────────────────────────────
        console.print(SectionRule(f'⚙️ Loading Portfolio Configuration Files '))

        portfolio: PortfolioConfig = PortfolioConfig.from_file(args.portfolio_config)
        console.print(f' ✅ {args.portfolio_config.name}: Portfolio configuration validated')

        canvas_token = CanvasAPIConfig.from_file(args.canvasapi_config).canvas_token
        console.print(f' ✅ {args.canvasapi_config.name}: Canvas Token configuration validated')

        # Assignment names used for downloading results and uploading calculated Portfolio marks
        download_names: list[str] = list(portfolio.assessments.keys()) + ([portfolio.freespin.canvas_name] if portfolio.freespin.enabled else [])
        upload_names: list[str] = [portfolio.canvas.portfolio_base_assignment, portfolio.canvas.portfolio_bonus_assignment]

        # ── Step 2: Validate Canvas Unit ────────────────────────────────────────────────────
        console.print(SectionRule(f'🌏 Validating Canvas Unit'))
        canvas = CanvasResults(canvas_url=str(portfolio.canvas.base_url), token=canvas_token)

        # ── Step 2a: Select Unit ────────────────────────────────────────────────────────────
        with rich.live.Live(AppStatus('Fetching Canvas Unit Details...'), console=console, refresh_per_second=10, transient=True):
            # find_courses() yields progress and so needs to be called in a loop even if we are not updating
            for _ in canvas.find_courses(portfolio.unit.code): ...

        if args.select_offering:
            canvas.set_course(ListPrompt.ask(prompt=f'Enter a number between [b]1[/b] and [b]{len(canvas.courses)}[/b]', choices=canvas.courses) if len(canvas.courses) > 1 else canvas.courses[0])
        else:
            logger.app_log.info(f'Selecting most recent offering of Unit')
            canvas.set_course(canvas.courses[0])

        console.print(f' 📚 Selected unit: {canvas.course.name}')

        # ── Step 2b: Validate Unit Assessments ──────────────────────────────────────────────
        with rich.live.Live(AppStatus('Validating Portfolio Assessments are in Canvas Shell...'), console=console, refresh_per_second=10, transient=True) as live:
            for _ in canvas.find_assignments(): ...
            canvas.validate_assignments(assignment_names=list(portfolio.assessments.keys()) +
                                                         ([portfolio.freespin.canvas_name] if portfolio.freespin.enabled else []) +
                                                         [portfolio.canvas.portfolio_base_assignment, portfolio.canvas.portfolio_bonus_assignment]
                                        )

            if portfolio.freespin.enabled: console.print(f' ✅ Validated Free Spin Assessment ({portfolio.freespin.canvas_name})')
            console.print(f' ✅ Validated all {len(portfolio.assessments)} Portfolio Assessments')
            console.print(f' ✅ Validated Portfolio Base Marks Assessment ({portfolio.canvas.portfolio_base_assignment})')
            console.print(f' ✅ Validated Portfolio Bonus Marks Assessment ({portfolio.canvas.portfolio_bonus_assignment})')

        # ── Step 3: Download Gradebook ──────────────────────────────────────────────────────
        console.print(SectionRule('💯 Downloading Canvas Gradebook'))

        progress = rich.progress.Progress()
        status = AppStatus('Swinburne Portfolio Calculator')
        with rich.live.Live(rich.console.Group(progress, status), console=console, refresh_per_second=10, transient=True) as live:
            # ── Step 3a: Download Student Details ───────────────────────────────────────────
            status.change_text(f'Downloading Student details...')
            canvas.select_students(student_filter=args.filter_students, section_filter=args.filter_classes)
            console.print(f' 👨 {len(canvas.students)} students selected to calculate results for')

            # ── Step 3b: Download Portfolio Grades ──────────────────────────────────────────
            status.change_text(f'Downloading Student grades...')

            task = progress.add_task(description=" 💯 Downloading Portfolio Gradebook", total=1.0)
            for result in canvas.download_gradebook(download_names):
                progress.update(task, completed=result['percentage'])

            console.print(progress)
            progress.remove_task(task)
            console.print(f' 💯 {canvas.gradebook_str}')

        # ── Step 4: Calculating Portfolio Results ───────────────────────────────────────────
        console.print(SectionRule('📊 Calculating Portfolio Results'))

        gradebook: dict[str, StudentResult] = {}
        for student_id, student in canvas.students.items():
            try:
                student_grades = canvas.gradebook[student_id]
                gradebook[student_id] = StudentResult(name=student.sortable_name,
                                                      student_id=student_id,
                                                      sid=student.id,
                                                      freespin_config=portfolio.freespin,
                                                      grading=portfolio.grading,
                                                      freespin_used=bool(student_grades[portfolio.freespin.canvas_name]) if portfolio.freespin.enabled else False,
                                                      assessments=[AssessmentResult(rubric=assessment,
                                                                                    grade=_portfolio_grade(student_grades[canvas_name]),
                                                                                    labels=portfolio.grading.binary_assessment_labels if len(assessment.base_eligibility) == 2 else portfolio.grading.assessment_grade_labels)
                                                                   for canvas_name, assessment in portfolio.assessments.items()]
                                                      )
            except (ValidationError, KeyError, TypeError) as e:
                pass

        # Calculate results summary
        #  - Outer loop creates a list of tuples addressing [grade_label, grade_for_band, grade_for_next_band] (where grade_for_next_band is None if there is no next Band)
        #  - Comprehension maps grade_label to count of total results in gradebook within the bands
        results_summary = [f'{label}({sum((lower <= value.total[MarkType.ACTUAL] < upper if upper is not None else lower <= value.total[MarkType.ACTUAL]) for value in gradebook.values())})'
                           for label, lower, upper in zip(portfolio.grading.portfolio_grade_labels, portfolio.grading.grade_bands, [*portfolio.grading.grade_bands[1:], None])
                           ]
        console.print(f' 📊 Portfolio Results Summary: {', '.join(results_summary)}')

        # ── Step 5: Output Results (spreadsheet and/or Canvas ───────────────────────────────
        if args.excel_path or args.upload_canvas: console.print(SectionRule('📈 Output Results'))

        if args.excel_path:
            output_filename: pathlib.Path = args.excel_path[0] / (args.excel_path[1] if len(args.excel_path) > 1 else f'{portfolio.unit.code}_Portfolio.xlsx')

            excel = ExcelGenerator(gradebook=gradebook, unit=portfolio.unit, canvas_name=canvas.course.name, freespin=portfolio.freespin, grading=portfolio.grading, assessment_names=[a.display_name for a in portfolio.assessments.values()])
            excel.generate(output_filename)

            console.print(f' 📈 Generated Excel Spreadsheet: {output_filename}')

        if args.upload_canvas:
            console.print(f' ❌ Uploading to Canvas not supported yet (📤)')
            upload_data = {} #: dict[str, dict[str, CanvasUploadEntry]] = {}

            for sis_id, student_result in gradebook.items():
                upload_data[sis_id] = {
                    portfolio.canvas.portfolio_base_assignment: {
                        'result': student_result.base[MarkType.ACTUAL],
                        'comment': f'Grades resulting in this base mark: {student_result.reason[MarkType.ACTUAL]}'
                    },
                    portfolio.canvas.portfolio_bonus_assignment: {
                        'result': student_result.bonus[MarkType.ACTUAL],
                    },
                }

            progress = rich.progress.Progress()
            status = AppStatus('Uploading Portfolio Results to Canvas...')
            # with rich.live.Live(rich.console.Group(progress, status), console=console, refresh_per_second=10, transient=True) as live:
            #     task = progress.add_task(description=' 📤 Uploading Portfolio Results', total=2 * len(upload_data))
            #
            #     for increment in canvas.upload_gradebook(upload_data):
            #         progress.update(task, advance=increment)

            console.print(upload_data)
            console.print(2 * len(upload_data))

        # ── Finished ────────────────────────────────────────────────────────────────────────
        console.print(SectionRule(''))

        # All results checked.
        # All Base Marks Correctly Calculated
        # All Bonus Weights Correctly Calculated
        # Conversion of Weight --> Mark slightly different due to new an improved formula. For TNE30024 differences listed below
        #
        # PASS Portfolio
        #   28 Bonus Weight ===> 11 Bonus Marks on old formula, 12 Bonus Marks on new formula
        #   33 Bonus Weight ===> 13 Bonus Marks on old formula, 14 Bonus Marks on new formula
        # CREDIT Portfolio
        #   31 Bonus Weight ===> 14 Bonus Marks on old formula, 15 Bonus Marks on new formula
        #
        # All Bonus Marks < 10 is same formula, no problems
        # For Bonus Marks >= 10, here is the difference
        #  - jump = gap between grades, for this portfolio 10
        #  - thresh = bonus weight needs to clear thresh to earn 10 bonus marks = (sum of tasks that would actually earn next grade - for TNE30024 is 23(P), 20(C) and 10(D)
        #  - wieght = bonus weight earny by student
        #
        # Old Formula
        #   bonus = 10 + FLOOR((jump - 1) * (weight - thresh) / thresh))
        #
        # New Formula = 10 + FLOOR(0.5 + (jump - 1) * (weight - (thresh + 1)) / thresh)
        #             = 10 + ROUND((jump - 1) * (weight - (thresh + 1)) / thresh)

    except Exception as e:
        if logger.app_log.isEnabledFor(logging.DEBUG):
            console.print_exception()
        # else:
        #     console.print_exception()
        logger.app_log.error(e)
        sys.exit(1)
