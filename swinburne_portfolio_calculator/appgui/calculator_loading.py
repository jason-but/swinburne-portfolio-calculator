"""
Create and display loading progress GUI for the ``portfolio_calculator`` application while Canvas grades are downloaded
"""
# Import System Libraries
from collections.abc import Callable

from nicegui import ui

# Import submodule HTML formatting functions
from .common_widgets import title_block
from .calculator_database import LoadStatus

POLL_INTERVAL = 0.1
"""Seconds between updates of the dialog from the shared ``LoadStatus``"""


class LoadingDialog:
    """
    Persistent dialog showing download progress: a spinner, the current step, an optional progress bar and the list of completed steps

    Downloading is done in a separate thread, which updates a ``LoadStatus`` object polled within this class.

    On failure, :meth:`show_error` replaces the progress display with the error message and a Close button.
    """

    def __init__(self, title: str, status: LoadStatus, on_close: Callable[[], None]) -> None:
        """
        Create and open the loading dialog in the current NiceGUI window, and start polling ``status``

        :param title: Application title displayed in the dialog title block
        :param status: Progress information updated by the download thread
        :param on_close: Called when the Close button (only shown after an error) is clicked
        """
        self._status = status
        self._steps_shown = 0

        # Create the User Interface
        with ui.dialog().props('persistent') as self._dialog, ui.card().classes('min-w-[28rem] items-center gap-3'):
            # Title block
            title_block(title, subtitle='Downloading results from Canvas...')

            # Add an hourglass spinner
            self._spinner = ui.spinner('hourglass', size='xl', color='primary')

            # Create the label indicating the current task and the progress bar
            self._status_label = ui.label().classes('text-body1')
            self._progress_bar = ui.linear_progress(value=0, show_value=False).classes('w-full')

            # Create the widget showing the log of the loading thread
            self._steps = ui.column().classes('w-full gap-0 text-caption text-grey-8')

            # Create the (hidden) User Interface to display if there is an error while downloading results
            self._error_label = ui.label().classes('text-negative whitespace-pre-wrap')
            self._error_label.set_visibility(False)
            self._close_button = ui.button('Close', on_click=on_close).props('color=negative')
            self._close_button.set_visibility(False)

        # Install a polling timer that fires periodically, calling the update() method to update the GUI contents
        self._poll_timer = ui.timer(POLL_INTERVAL, self.update)

        self._dialog.open()

    def update(self) -> None:
        """
        Called automatically by the installed Polling Timer to update the display from the current contents of ``LoadStatus`` as updated by the download thread
        """
        # Retrieve a copy of the current status
        status = self._status

        # Update the label
        self._status_label.set_text(status.text)

        # Show/hide and update the Progress Bar based on the status
        self._progress_bar.set_visibility(status.progress is not None)
        if status.progress is not None:
            self._progress_bar.set_value(status.progress)

        # Add any NEW log messages (_steps_shown is count of previously displayed messages) to the log widget
        new_messages: list[str] = status.log[self._steps_shown:]

        for message in new_messages:
            with self._steps:
                ui.label(message)

        # Update count of displayed log messages
        self._steps_shown += len(new_messages)

    def close(self) -> None:
        """
        Called when the download thread terminates. Stop the Polling Timer and close the dialog box
        """
        self._poll_timer.deactivate()
        self._dialog.close()

    def show_error(self, message: str) -> None:
        """
        Called when the download thread terminates with an error. Stop the Polling Timer and display the error. The user terminates the dialog by clicking the
        Close button

        :param message: Error message to display
        """
        # Stop the timer and update any non-logged messages
        self._poll_timer.deactivate()
        self.update()

        # Hide the Spinner and Progress bar
        self._spinner.set_visibility(False)
        self._progress_bar.set_visibility(False)

        # Update the label to indicate an error has occurred, then set and unhide the two error dialog widgets
        self._status_label.set_text('Unable to load Portfolio results')
        self._error_label.set_text(message)
        self._error_label.set_visibility(True)
        self._close_button.set_visibility(True)
