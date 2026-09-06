import logging
import pathlib
import argparse


class ValidFile:
    """ArgParse Validator to validate if a given file path exists."""
    def __call__(self, path) -> str:
        """
        :param path: Command line argument specifying a file path.
        :return: Parameter path if validation is successful.
        :raises: Exception argparse.ArgumentTypeError if validation fails.
        """
        if pathlib.Path(path).is_file(): return path
        raise argparse.ArgumentTypeError(f'Nominated file "{path}" does not exist.')


class LogLevelAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        # Get the current log level stored in self.dest. If not set, return logging.WARNING
        level = getattr(namespace, self.dest, logging.WARNING)

        # Maps the next logging level to choose based on the current logging level. Each level maps to the next, logging.DEBUG is the max level so maps to itself
        map: dict[int, int] = {logging.WARNING: logging.INFO, logging.INFO: logging.DEBUG, logging.DEBUG: logging.DEBUG}

        # Set the stored logging level to the next one
        setattr(namespace, self.dest, map[level])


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

        if not param.exists(): parser.error(f'Validation failed for file "{param}": {param} does not exist on the file system')

        if param.is_dir(): parser.error(f'Validation failed for file "{param}": {param} is a directory, must be an existing file')

        if not param.is_file(): parser.error(f'Validation failed for file "{param}": {param} is not a file')

        setattr(namespace, self.dest, param)

