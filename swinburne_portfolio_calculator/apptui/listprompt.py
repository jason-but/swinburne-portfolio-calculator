"""
Provides the SectionRule class. A rich renderable that renders a Rule with an empty line both before and after the Rule
"""
# Import System Libraries
import rich.prompt
import canvasapi.course

# Import swinburne_portfolio_calculator classes
from . import UnderlinedHeader


class ListPrompt(rich.prompt.IntPrompt):
    """
    Rich Prompt that extends IntPrompt to provide a menu with detailed information

    The prompt is initialised with a list of ``canvasapi.course.Course`` objects from which the ``name`` is extracted as the menu details
    """
    response_type = int

    def __init__(self, prompt: str = '', *, choices: list[canvasapi.course.Course], **kwargs):
        """
        Initialise the ListPrompt, store the list of ``canvasapi.course.Course`` objects to later create the menu, then call the superclass constructor

        :param prompt: String containing the prompt
        :param choices: List of ``canvasapi.course.Course`` objects to create the menu from
        """
        self._course_list: list[canvasapi.course.Course] = choices

        super().__init__(prompt=prompt, choices=[str(i + 1) for i in range(len(self._course_list))], **kwargs)

    def pre_prompt(self) -> None:
        """
        Called before ``IntPrompt`` prints its regular prompt to seek user input. In this case we display the stored menu items with a header
        """
        self.console.print(UnderlinedHeader(header='Select Canvas Shell', style='bold blue'))

        for i, item in enumerate(self._course_list, start=1):
            self.console.print(f'[bold cyan]{i:>2}[/] {item.name}')

    def process_response(self, value: str) -> canvasapi.course.Course:
        """
        ``IntPrompt`` returns the entered integer, we wish to return the actual selected ``canvasapi.course.Course`` item from the menu

        :param value: String containing the captured response
        :return: ``canvasapi.course.Course`` indicating the selected menu item
        """
        index = super().process_response(value) - 1

        return self._course_list[index]
