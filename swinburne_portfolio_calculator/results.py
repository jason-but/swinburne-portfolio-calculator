"""
Portfolio Calculator - description placeholder
"""
import logging
import pathlib
import sys

import argparse

from rich.console import Console
from rich.progress import Progress
from swinburne_portfolio_calculator import PortfolioConfig, AssessmentRubric, AssessmentResult, StudentResult
from swinburne_portfolio_calculator.configs import CanvasAPIConfig

import rich.console, rich.logging, rich.panel, rich.status, rich.spinner, rich.live

from swinburne_portfolio_calculator.portfoliolog import PortfolioLog
from swinburne_portfolio_calculator.canvasclass import CanvasManager, CanvasProgress
from swinburne_portfolio_calculator.calculator.studentresult import MarkType
from swinburne_portfolio_calculator.rich import SwinburnePanel, SectionRule
from .portfoliocalcargparser import PortfolioCalcArgParser


class AppStatus(rich.status.Status):
    def __init__(self, text: str, *, spinner: str = 'aesthetic', spinner_style = 'bold green', text_style = 'bold white', console: rich.console.Console | None = None):
        self._text_style = text_style

        super().__init__(f'[{text_style}]{text}[/]', spinner=spinner, spinner_style=spinner_style, console=console)

    def update(self, status: str) -> None:
        super().update(status=f'[{self._text_style}]{status}[/]')


def main():
    # Create rich console and application logger
    console = rich.console.Console(stderr=True)
    logger = PortfolioLog(console=console, app_log=logging.getLogger('portfolio_chkconfig'))

    try:
        # Parse command line arguments
        args = PortfolioCalcArgParser(description=__doc__, arglist=['Portfolio configuration:portfolio_config', 'Portfolio configuration:canvasapi_config', 'Extra functionality:help', 'Extra functionality:verbose', 'Extra functionality:version']).parse_args()

        # Configure logging level
        logger.set_level(args.log_level)

        progress = rich.progress.Progress()
        status = AppStatus('Swinburne Portfolio Calculator')

        with rich.live.Live(rich.console.Group(progress, status), console=console, refresh_per_second=10) as live:
            console.print(SwinburnePanel('[bold]Swinburne Portfolio Calculator[/]\n\nAnd here is some more text...'))

            # ── Step 1: Load configuration file ─────────────────────────────────────────────────
            console.print(SectionRule(f'⚙️ Loading Exam Portfolio from: {args.portfolio_config.name} ⚙️'))
            status.update(status='Loading and validating Portfolio Configurations...')

            rubric = PortfolioConfig.from_file(args.portfolio_config)
            console.print('✅ Portfolio configuration validated')

            # ── Step 2: Fetch Canvas Unit Details ───────────────────────────────────────────────
            console.print(SectionRule(f'🌏 Fetching Canvas Unit Details 🌏'))
            status.update(status='Fetching Canvas Unit Details...')

            canvas_token = CanvasAPIConfig.from_file(args.canvasapi_config).canvas_token

            canvas = CanvasManager(str(rubric.canvas.base_url), canvas_token, rubric)

            all_units = canvas.units

            status.update(status='Selecting Unit...')
            canvas.select_unit(all_units[0])
            console.print(f'Selected unit: {canvas.unit.name}')

            status.update(f'Validating Portfolio Configuration against Canvas Shell...')
            canvas.find_portfolio_assessments()
            console.print(canvas.get_status_message(CanvasProgress.ASSESSMENTS))

            status.update(f'Downloading enrolled students...')
            canvas.fetch_students()
            console.print(canvas.get_status_message(CanvasProgress.STUDENT))

            # ── Step 3: Download Student Results ────────────────────────────────────────────────
            console.rule('💯 Downloading Canvas Gradebook 💯')
            status.update(f'Downloading Student Grades...')
            task = progress.add_task(description="Download Progress", total=canvas.result_count())
            for result in canvas.fetch_grades():
                progress.update(task, advance=result)

            console.print(progress)
            progress.remove_task(task)
            console.print(canvas.get_status_message(CanvasProgress.GRADES))

            # ── Step 4: Calculating Portfolio Results ───────────────────────────────────────────
            console.rule('📊 Calculating Portfolio Results 📊')
            status.update(f'Calculating...')

            # itr = iter(canvas.students)
            for s1 in canvas.students:
            # for s1 in list(canvas.students.keys())[:5]:
                r1 = StudentResult(name=canvas.students[s1].name,
                                   student_id=canvas.students[s1].sis_user_id,
                                   sid=canvas.students[s1].id,
                                   freespin_config=rubric.freespin,
                                   grading=rubric.grading,
                                   freespin_used=canvas.freespin_used[s1],
                                   assessments=[AssessmentResult(rubric=assessment, grade=canvas.grades[s1][canvas_name]) for canvas_name, assessment in rubric.assessments.items()]
                                   )

                console.print(f'{r1.name}({r1.student_id}): Base({r1.base['actual']}) Bonus({r1.bonus['actual']}) Freespin Used({r1.freespin_used}) Reason({r1.reason['actual']})')

    except Exception as e:
        if logger.app_log.isEnabledFor(logging.DEBUG):
            console.print_exception()
        # else:
            # console.print_exception()
        logger.app_log.error(e)
        sys.exit(1)
