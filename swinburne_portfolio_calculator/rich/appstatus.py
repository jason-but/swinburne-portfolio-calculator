"""
Provides the AppStatus class. A rich renderable that provides a Status with default properties
"""
# Import System Libraries
import rich.status


class AppStatus(rich.status.Status):
    """
    Rich Renderable to render a Spinner/Status with a default styling for the text so it does not need to be provided all the time
    """
    def __init__(self, text: str, *, spinner: str = 'aesthetic', spinner_style='bold green', text_style='bold white', console: rich.console.Console | None = None):
        """
        Construct the AppStatus() Status() subclass. This class allows for a spinner with a default spinner type, style, and text style

        :param text: The text to initialise the Status() superclass with
        :param spinner: The spinner style to use
        :param spinner_style: The style to use for the spinner
        :param text_style: The style to apply to all updates to the status text
        :param console: The console object to use
        """
        self._text_style = text_style

        super().__init__(f'[{text_style}]{text}[/]', spinner=spinner, spinner_style=spinner_style, console=console)

    def change_text(self, status: str) -> None:
        """
        Call the update() method on the superclass to update the text

        :param status: New text to display on the status
        """
        super().update(status=f'[{self._text_style}]{status}[/]')
