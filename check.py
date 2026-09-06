
import argparse
import logging
import sys

import rich.console
import rich.table

from swinburne_portfolio_calculator.argparse import *
from swinburne_portfolio_calculator.logsetup import configure_library_logging
from swinburne_portfolio_calculator.rich import SectionRule, SwinburnePanel, PortfolioRenderable
from swinburne_portfolio_calculator.configs import PortfolioConfig


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("config", action=ValidFileAction, help='Portfolio TOML Configuration file')

    p.add_argument('-n', '--no-display', action='store_true', help='Do not display Portfolio Configuration, only validate the TOML file')
    p.add_argument("-v", "--verbose", dest='log_level', nargs=0, action=LogLevelAction, default=logging.WARNING, help='-v: Verbose output, -vv: Increase verbosity')
    return p.parse_args()


def main():
    args = _parse_args()

    # Initialise rich Console
    console = rich.console.Console(stderr=True)

    # Configure logging
    logger = logging.getLogger("portfolio_chkconfig")
    configure_library_logging(args.log_level, console, None)

    try:
        panel_table = rich.table.Table(title='Swinburne Portfolio Configuration Validation', title_style="bold blue not italic", title_justify='left', box=None, padding=(0, 1, 0, 0))
        panel_table.add_column('')
        panel_table.add_column('')
        panel_table.add_row('[bold yellow]Filename:[/]', args.config.name)

        console.print(SwinburnePanel(panel_table))

        # ── Step 1: Load configuration file ─────────────────────────────────────────────────
        console.print(SectionRule(''))

        portfolio = PortfolioConfig.from_file(args.config)

        if not args.no_display:
            with console.pager(styles=True):
                console.print(PortfolioRenderable(args.config, portfolio))

        console.print('✅ Portfolio configuration validated')
        console.print()

    except Exception as e:
        if logger.isEnabledFor(logging.DEBUG):
            console.print_exception()
        # else:
            # console.print_exception()
        logger.error(e)
        sys.exit(1)


if __name__ == '__main__':
    main()
