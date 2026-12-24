"""
Portfolio Rubric Viewer - Graphical tool to view the Portfolio Rubric, rules, and calculation process.

The configuration file is validated on startup. If valid, the configuration is displayed in a tabbed interface, otherwise the validation errors are displayed.
"""
import pathlib

from .appgui import run_native_app, RubricGUI, ErrorGUI
from .configs import PortfolioConfig
from .portfoliocalcargparser import PortfolioCalcArgParser


APP_TITLE = 'Swinburne Portfolio Rubric'
"""Application title - displayed on the title bar and in the header bar"""

WINDOW_WIDTH = 1250
WINDOW_HEIGHT = 900
"""Initial window size"""


def main() -> None:
    """
    Entry point of the installed ``rubric`` script: parse the command line, load the Portfolio configuration and run the Rubric Viewer

    The configuration is loaded and validated once at startup. A configuration that fails to load is not fatal; the error is displayed in
    the viewer instead.
    """
    args = PortfolioCalcArgParser(description=__doc__,
                                  arglist=['Portfolio configuration:portfolio_config', 'Extra functionality:help', 'Extra functionality:version']).parse_args()
    config_file: pathlib.Path = args.portfolio_config

    def rubric_gui() -> None:
        """Root page: build the header bar and either the tabbed viewer or the configuration error"""
        if isinstance(configuration, PortfolioConfig):
            RubricGUI(title=APP_TITLE, config_file=config_file, portfolio=configuration)
        else:
            ErrorGUI(title=APP_TITLE, config_file=config_file, error=configuration)

    try:
        configuration: PortfolioConfig | Exception = PortfolioConfig.from_file(path=config_file)
    except Exception as ex:
        configuration = ex

    run_native_app(root=rubric_gui, title=APP_TITLE, window_size=(WINDOW_WIDTH, WINDOW_HEIGHT))

