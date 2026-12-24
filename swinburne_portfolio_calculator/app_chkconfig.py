"""
Check and validate a Portfolio TOML Configuration file. Once the format and contents of the file are validated, an interactive interface is provided to allow
inspection of the Portfolio parameters and calculation process
"""
import logging
import sys
import pathlib

import rich.console
import rich.table
import rich.live

from canvasresults import CanvasResults

from .portfoliolog import PortfolioLog
from .apptui import SectionRule, AppStatus, SwinburnePanel, run_portfolio_viewer_app
from .configs import PortfolioConfig, CanvasAPIConfig
from .portfoliocalcargparser import PortfolioCalcArgParser


def _panel_table(config_file: pathlib.Path) -> rich.table.Table:
    # Create and print the SwinburnePanel
    panel_table = rich.table.Table(title='Swinburne Portfolio Configuration Validation', title_style="bold blue not italic", title_justify='left', box=None,
                                   padding=(0, 1, 0, 0))
    panel_table.add_column('')
    panel_table.add_column('', min_width=40)
    panel_table.add_row('[bold yellow]Filename:[/]', config_file.name)

    return panel_table


def main():
    """
    The main application called on the installed script
    """
    # Create rich console and application logger
    console = rich.console.Console(stderr=True)
    logger = PortfolioLog(console=console, app_log=logging.getLogger('portfolio_chkconfig'))

    try:
        # Configure and parse command line arguments
        args = PortfolioCalcArgParser(description=__doc__,
                                      arglist=['Portfolio configuration:portfolio_config', 'Canvas:optional_canvasapi_config', 'Output:no_display', 'Extra functionality:help', 'Extra functionality:verbose', 'Extra functionality:version']
                                      ).parse_args()

        # Configure logging level
        logger.set_level(args.log_level)
        logging.getLogger('canvasresults').setLevel(args.log_level)

        # Create and print the SwinburnePanel
        console.print(SwinburnePanel(_panel_table(args.portfolio_config)))

        # ── Load and validate configuration file ────────────────────────────────────────────
        console.print(SectionRule('⚙️ Validating Portfolio Configuration'))

        portfolio = PortfolioConfig.from_file(args.portfolio_config)
        console.print(f' ✅ {args.portfolio_config.name}: Portfolio configuration validated')

        # ── Optionally validate Canvas Configuration ────────────────────────────────────────
        if args.canvasapi_config:
            console.print(SectionRule(f'🌏 Validating Canvas Configuration'))

            canvas_token = CanvasAPIConfig.from_file(args.canvasapi_config).canvas_token
            console.print(f' ✅ {args.canvasapi_config.name}: Canvas Token configuration validated')

            canvas = CanvasResults(canvas_url=str(portfolio.canvas.base_url), token=canvas_token)

            status = AppStatus('Fetching Canvas Unit Details...')
            with rich.live.Live(status, console=console, refresh_per_second=10, transient=True):
                # ── Select Unit ─────────────────────────────────────────────────────────────────
                for _ in canvas.find_courses(portfolio.unit.code): ...

                logger.app_log.info(f'Selecting most recent offering of Unit')
                canvas.set_course(canvas.courses[0])

                console.print(f' 📚 Selected unit: {canvas.course.name}')

                # ── Validate Unit Assessments ───────────────────────────────────────────────────
                status.change_text('Validating Portfolio Assessments are in Canvas Shell...')
                for _ in canvas.find_assignments(): ...
                canvas.validate_assignments(assignment_names=list(portfolio.assessments.keys()) +
                                                             ([portfolio.freespin.canvas_name] if portfolio.freespin.enabled else []) +
                                                             [portfolio.canvas.portfolio_base_assignment, portfolio.canvas.portfolio_bonus_assignment]
                                            )

                if portfolio.freespin.enabled: console.print(f' ✅ Validated Free Spin Assessment ({portfolio.freespin.canvas_name})')
                console.print(f' ✅ Validated all {len(portfolio.assessments)} Portfolio Assessments')
                console.print(f' ✅ Validated Portfolio Base Marks Assessment ({portfolio.canvas.portfolio_base_assignment})')
                console.print(f' ✅ Validated Portfolio Bonus Marks Assessment ({portfolio.canvas.portfolio_bonus_assignment})')

        console.print(SectionRule(''))

        # ── Run interactive application to browse configuration ─────────────────────────────
        if not args.no_display:
            run_portfolio_viewer_app(args.portfolio_config, portfolio)

    except Exception as e:
        if logger.app_log.isEnabledFor(logging.DEBUG):
            console.print_exception()
        # else:
            # console.print_exception()
        logger.app_log.error(e)
        sys.exit(1)
