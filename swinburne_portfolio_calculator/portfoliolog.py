"""
Provides the PortfolioLog class. Used to manage logging and output for both the system library and any applications that use the system library
"""
# Import System Libraries
import logging
import rich.console
import rich.logging


class PortfolioLog:
    def __init__(self, console: rich.console.Console, app_log: logging.Logger | None = None) -> None:
        """
        Initialise the application AND library logger. Logging formatting is configured for the application and library, and the application level logger is
        saved so the level can be set later

        :param console: Rich Console object to use for logging to screen
        :param app_log: Application logger object to store (if set)
        """
        logging.basicConfig(format="%(message)s", handlers=[rich.logging.RichHandler(console=console, show_time=False, markup=True, rich_tracebacks=True)])

        self._app_log = app_log

    def set_level(self, log_level: int) -> None:
        """
        Set the log level for both the library package and the application level logger (if set)

        :param log_level: Logging level to apply to the package and the application
        """
        # Get the library/package logger and set to log level
        logging.getLogger(__package__).setLevel(log_level)

        # If there is an application logger, set the level on that as well
        if self._app_log: self._app_log.setLevel(log_level)

    @property
    def app_log(self) -> logging.Logger:
        """:return: Pre-registered application level logger object"""
        return self._app_log
