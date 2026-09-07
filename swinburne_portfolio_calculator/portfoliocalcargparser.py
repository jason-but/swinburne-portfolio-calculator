"""
Provides the PortfolioCalcArgParser class. A ArgumentParser subclass that allows multiple applications to create an argument parser and select from a set of
parameters to add

As a subclass, the caller is free to add more parameters
"""
# Import System Libraries
import argparse
import logging
import pathlib
from importlib.metadata import version


class LogLevelAction(argparse.Action):
    """
    ArgParse action type for a CLI argument - intended to be used to set/increase the logging/debug level. The variable should start with a default of
    ``log.WARNING``. Everytime the variable is provided it increases to ``log.INFO``, then ``log.DEBUG``

    NOTE: This class is designed to be used for actioning a flag-type parameter in the context of command-line argument parsing. When executed due to
    specification on the command line, the parameter name is set/modified as per above
    """
    def __call__(self, parser, namespace, values, option_string=None):
        """
        Called when parameter/flag has been specified.

        No validation, retrieve the current parameter value (with default ``log.WARNING`` if it does not yet exist). Then use a look-up table to increase the
        log level to the next value, capping at a maximum value of ``log.DEBUG``. Save the updated value back to the ``namespace``

        :param parser: ArgParse instance, used to send errors back to the parser.
        :param namespace: Current parsed parameters.
        :param values: Current option being parsed.
        :param option_string: Actual option (e.g. --hint)
        """
        # Get the current log level stored in self.dest. If not set, return logging.WARNING
        level = getattr(namespace, self.dest, logging.WARNING)

        # Maps the next logging level to choose based on the current logging level. Each level maps to the next, logging.DEBUG is the max level so maps to itself
        next_level_map: dict[int, int] = {logging.WARNING: logging.INFO, logging.INFO: logging.DEBUG, logging.DEBUG: logging.DEBUG}

        # Set the stored logging level to the next one
        setattr(namespace, self.dest, next_level_map[level])


class ValidFileAction(argparse.Action):
    """
    Validate that a CLI argument is an existing directory on the system, then store argument as type pathlib.Path

    NOTE: This class is designed to be used for actioning a formatted parameter in the context of command-line argument parsing. When executed due to
    specification on the command line, the parameter name is appended to the "actions" list as a string
    """
    def __call__(self, parser, namespace, values, option_string=None):
        """
        Called when parameter/flag has been specified.

        Validate that the provided path is either an existing directory, or its parent is an existing directory, otherwise fail parameter validation

        :param parser: ArgParse instance, used to send errors back to the parser.
        :param namespace: Current parsed parameters.
        :param values: Current option being parsed.
        :param option_string: Actual option (e.g. --hint)
        """
        try:
            param = pathlib.Path(values).resolve()
        except Exception as e:
            parser.error(f'Validation failed, could not resolve path "{values}": {e}')

        if not param.exists(): parser.error(f'Validation failed: "{param}" does not exist on the file system')

        if param.is_dir(): parser.error(f'Validation failed: "{param}" is a directory, must be an existing file')

        if not param.is_file(): parser.error(f'Validation failed: "{param}" is not a file')

        setattr(namespace, self.dest, param)


class PortfolioCalcArgParser(argparse.ArgumentParser):
    """
    Most apps share a common set of command line parameters, this class allows simple generation of common parameters whilst improving code maintenance by
    putting all argument parsing in one place
    """
    def __init__(self, arglist: list[str], **kwargs):
        """
        Construct the argument parser and add a list of pre-determined parameters as options

        :param arglist: List of registered command line arguments to add to the parser. Each name (XXX) must exist as a method called _arg_XXX()
        """
        super().__init__(**kwargs)

        for arg in arglist:
            method = getattr(self, f'_arg_{arg}')
            method()

    # ── Registered Methods to optionally create parameters ──────────────────────────────
    def _arg_portfolio_config(self) -> None:
        self.add_argument('portfolio_config', action=ValidFileAction, help='Path to the Portfolio TOML Configuration file')

    def _arg_canvasapi_config(self) -> None:
        self.add_argument('canvasapi_config', action=ValidFileAction, help='Path to the TOML Configuration file containing your Canvas API Token')

    def _arg_verbose(self):
        self.add_argument('-v', '--verbose', dest='log_level', nargs=0, action=LogLevelAction, default=logging.WARNING,  help='-v: Verbose output, -vv: Increase verbosity')

    def _arg_version(self):
        self.add_argument('-V', '--version', action='version', version=f'%(prog)s v{version('swinburne_portfolio_calculator')}')

    def _arg_no_display(self):
        self.add_argument('-n', '--no-display', action='store_true', help='Do not display Portfolio Configuration, only validate the TOML file')
