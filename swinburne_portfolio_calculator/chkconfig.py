"""
Check and validate a Portfolio TOML Configuration file. Once the format and contents of the file are validated, an interactive interface is provided to allow
inspection of the Portfolio parameters and calculation process
"""
import logging
import sys

import rich.console
import rich.table

# from swinburne_portfolio_calculator.argparse import *
from swinburne_portfolio_calculator.portfoliolog import PortfolioLog
from swinburne_portfolio_calculator.rich import SectionRule, SwinburnePanel, run_portfolio_viewer_app
from swinburne_portfolio_calculator.configs import PortfolioConfig
from .portfoliocalcargparser import PortfolioCalcArgParser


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
                                      arglist=['Portfolio configuration:portfolio_config', 'Output:no_display', 'Extra functionality:help', 'Extra functionality:verbose', 'Extra functionality:version']
                                      ).parse_args()

        # Configure logging level
        logger.set_level(args.log_level)

        # Create and print the SwinburnePanel
        panel_table = rich.table.Table(title='Swinburne Portfolio Configuration Validation', title_style="bold blue not italic", title_justify='left', box=None, padding=(0, 1, 0, 0))
        panel_table.add_column('')
        panel_table.add_column('', min_width=40)
        panel_table.add_row('[bold yellow]Filename:[/]', args.portfolio_config.name)

        console.print(SwinburnePanel(panel_table))

        # ── Load and validate configuration file ────────────────────────────────────────────
        console.print(SectionRule(''))

        portfolio = PortfolioConfig.from_file(args.portfolio_config)

        # If we get here, the configuration file was successfully validated
        console.print('✅ Portfolio configuration validated')
        console.print()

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
