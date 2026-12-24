"""
Provides the SectionRule class. A rich renderable that renders a Rule with an empty line both before and after the Rule
"""
# Import System Libraries
from rich.align import AlignMethod
from rich.console import Group
from rich.rule import Rule


class SectionRule(Group):
    """
    Rich Renderable to render a Rule with an empty line both before and after the Rule
    """
    def __init__(self, title: str, *, align: AlignMethod = 'left', style: str = 'bold green', **kwargs) -> None:
        """
        Create a Group object containing a simple Rule instance surrounded by empty renderables. This causes an empty line to be printed both above and below
        the Rule

        :param title: The string to display within the Rule instance
        :param align: Optionally modify the alignment
        :param style: Optionally modify the style
        """
        super().__init__('', Rule(f'{f'[{style}]── {title}' if len(title) else ''}', align=align, style=style, **kwargs), '')
