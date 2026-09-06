import logging
import rich.console
import rich.logging


def configure_library_logging(log_level: int, console: rich.console.Console, app_logger: logging.Logger | None = None) -> None:
    """
    Configure logging for all modules in the swinburne_portfolio_calculator package

    :param log_level: Logging level to apply to the package and the application
    :param console: Rich Console object to use for logging to screen
    :param app_logger: Application logger object to configure (if set)
    """
    logging.basicConfig(format="%(message)s", handlers=[rich.logging.RichHandler(console=console, show_time=False, markup=True, rich_tracebacks=True)])

    logging.getLogger(__package__).setLevel(log_level)

    if app_logger: app_logger.setLevel(log_level)
