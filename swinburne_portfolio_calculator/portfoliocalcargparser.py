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
    Validate that a CLI argument is an existing file on the system, then store argument as type pathlib.Path

    NOTE: This class is designed to be used for actioning a formatted parameter in the context of command-line argument parsing. When executed due to
    specification on the command line, the parameter name is appended to the "actions" list as a string
    """
    def __call__(self, parser, namespace, values, option_string=None):
        """
        Called when parameter/flag has been specified.

        Validate that the provided path is an existing file, otherwise fail parameter validation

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


class ValidExcelAction(argparse.Action):
    """
    Validate that a CLI argument is either an existing directory on the system, OR an existing directory and valid Excel Spreadsheet filename, then store
    argument as a list containing ``[directory, filename]`` or `[directory]`` where ``directory`` is the validated path and ``filename`` is the validated
    filename

    NOTE: This class is designed to be used for actioning a formatted parameter in the context of command-line argument parsing. When executed due to
    specification on the command line, the parameter name is appended to the "actions" list as a string
    """
    def __call__(self, parser, namespace, values, option_string=None):
        """
        Called when parameter/flag has been specified.

        The parameter is allowed length one or two. The first value is a path, the second (optional) is a filename

        Validate that the provided parameter path is an existing directory, otherwise fail parameter validation
        Validate that the provided parameter filename is a valid filename and has a suffix ".xlsx", otherwise fail parameter validation

        Store option as a list containing ``[directory, filename]`` or `[directory]`` where ``directory`` is the validated path and ``filename`` is the
        validated filename

        :param parser: ArgParse instance, used to send errors back to the parser.
        :param namespace: Current parsed parameters.
        :param values: Current option being parsed.
        :param option_string: Actual option (e.g. --hint)
        """
        # Ensure that if parameter is provided, only 1 or 2 values are provided
        if len(values) not in (1, 2): parser.error(f'{option_string} requires ONLY one or two parameters, a PATH and an optional FILENAME')

        try:
            directory = pathlib.Path(values[0]).resolve()
        except Exception as e:
            parser.error(f'Validation failed, could not resolve path "{values[0]}": {e}')

        if not directory.exists(): parser.error(f'Validation failed: "{directory}" does not exist on the file system')

        if not directory.is_dir(): parser.error(f'Validation failed: "{directory}" is a file, not a directory')

        result: list[pathlib.Path | str] = [directory]

        if len(values) == 2:
            filename = values[1]

            if pathlib.Path(filename).name != filename: parser.error(f'Validation failed: "{filename}" must not specify folders or directories')

            if not filename.lower().endswith('.xlsx'): parser.error(f'Validation failed: "{filename}" must end with .xlsx')

            result.append(filename)

        setattr(namespace, self.dest, result)


class PortfolioCalcArgParser(argparse.ArgumentParser):
    """
    Most apps share a common set of command line parameters, this class allows simple generation of common parameters whilst improving code maintenance by
    putting all argument parsing in one place
    """
    ARG_SEPARATOR = ":"
    """String separator to split group name and argument name when constructing the argument parser"""

    _BOLD_MAGENTA = "\033[1;35m"
    """ASCII code for Bold Magenta - used to format strings in argparse output"""
    _BOLD_CYAN = "\033[1;36m"
    """ASCII code for Bold Cyan - used to format strings in argparse output"""
    _ITALIC = "\033[3m"
    """ASCII code for Italic - used to format strings in argparse output"""
    _RESET = "\033[0m"
    """ASCII code to remove markups - used to format strings in argparse output"""

    """Prefix of argument passed within ``arglist`` to constructor to create a new argument parser group"""
    def __init__(self, arglist: list[str], **kwargs):
        """
        Construct the argument parser and add a list of pre-determined parameters as options

        :param arglist: List of registered command line arguments to add to the parser. Each name (XXX) must exist as a method called _arg_XXX()
        """
        kwargs.setdefault('epilog', f'Part of the {self._ITALIC}{__name__.split('.')[0]}{self._RESET} package ({self._BOLD_CYAN}v{version('swinburne_portfolio_calculator')}{self._RESET})')
        super().__init__(add_help=False, **kwargs)

        self._arg_groups: dict[str, argparse._ArgumentGroup] = {}
        self._current_group: argparse._ArgumentGroup | None = None

        for arg in arglist:
            try:
                # Extract the group name and argument name from the provided string
                group_name, arg_name = [p for p in arg.split(self.ARG_SEPARATOR) if p]

                # If argument group has yet to be created, create it and add to _arg_groups
                if group_name not in self._arg_groups: self._arg_groups[group_name] = self.add_argument_group(group_name)

                # Store the group name for this attribute
                self._current_group = self._arg_groups[group_name]

                # Find and call the method to add the argument to the group
                method = getattr(self, f'_arg_{arg_name}')
                method()
            except ValueError:
                raise ValueError(f'Building CLI argument parser. Unable to decode parameter build argument: {arg!r}') from None
            except AttributeError:
                raise ValueError(f'Building CLI argument parser. Requested method {__class__.__name__}._arg_{arg_name}() does not exist to create an argument') from None

    def print_help(self, file=None) -> None:
        """
        Overload the ``ArgumentParser`` ``print_help()`` method to add an extra line to the end of the output
        """
        super().print_help(file)
        self._print_message('\n', file)

    # ── Registered Methods to optionally create parameters ──────────────────────────────
    def _arg_portfolio_config(self) -> None:
        self._current_group.add_argument('portfolio_config', action=ValidFileAction, help='Path to the Portfolio TOML Configuration file')

    def _arg_canvasapi_config(self) -> None:
        self._current_group.add_argument('canvasapi_config', action=ValidFileAction, help='Path to the TOML Configuration file containing your Canvas API Token')

    def _arg_optional_canvasapi_config(self) -> None:
        self._current_group.add_argument('-c', '--canvasapi_config', action=ValidFileAction, help='Path to the TOML Configuration file containing your Canvas API Token')

    def _arg_help(self):
        self._current_group.add_argument('-h', '--help', action='help', help='Show this help message and exit')

    def _arg_verbose(self):
        self._current_group.add_argument('-v', '--verbose', dest='log_level', nargs=0, action=LogLevelAction, default=logging.WARNING,
                                         help=f'Verbose mode. Causes {self._BOLD_MAGENTA}%(prog)s{self._RESET} to print debugging messages while running. Multiple -v options increase the verbosity.  The maximum is 2.')

    def _arg_version(self):
        self._current_group.add_argument('-V', '--version', action='version',
                                         version=f'{self._BOLD_MAGENTA}%(prog)s{self._RESET} {self._BOLD_CYAN}v{version('swinburne_portfolio_calculator')}{self._RESET} (part of the {self._ITALIC}{__name__.split('.')[0]}{self._RESET} package)')

    def _arg_no_display(self):
        self._current_group.add_argument('-n', '--no-display', action='store_true', help='Do not display Portfolio Configuration, only validate the TOML file')

    def _arg_filter_students(self):
        self._current_group.add_argument('-s', '--filter-students', nargs='+', metavar='ID', help=f'Only select specified students')

    def _arg_filter_classes(self):
        self._current_group.add_argument('-c', '--filter-classes', nargs='+', metavar='CLASS',
                                         help=f'Only select students where CLASS is part of the Section Name ({self._BOLD_MAGENTA}NOTE:{self._RESET} If {self._BOLD_CYAN}--filter-students{self._RESET}) is also specified will select students that meet both conditions')

    def _arg_select_offering(self):
        self._current_group.add_argument('-o', '--select-offering', action='store_true', help='Select from all offerings of the Unit instead of the most recent')

    def _arg_excel_path(self):
        self._current_group.add_argument('-x', '--excel-path',action=ValidExcelAction, nargs='+', metavar=('PATH', 'FILENAME'),
                                         help=f'Generate Excel Spreadsheet containing Portfolio results. {self._BOLD_CYAN}PATH{self._RESET} specifies the location to save the file. {self._BOLD_CYAN}FILENAME{self._RESET} specifies the filename (must end in ".xslx"). If not specified and filename will be created using the Unit Name in the Portfolio configuration file ({self._BOLD_MAGENTA}portfolio_config{self._RESET})')

    def _arg_upload_canvas(self):
        self._current_group.add_argument('-u', '--upload-canvas', action='store_true', help='Upload calculated Portfolio results back to Canvas Gradebook')
