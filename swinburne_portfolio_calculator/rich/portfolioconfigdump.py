"""
Provides the SectionRule class. A rich renderable that renders a Rule with an empty line both before and after the Rule
"""
# Import System Libraries
from rich.console import Group
from rich.pretty import Pretty

# Import swinburne_portfolio_calculator sub-module classes
from ..configs import PortfolioConfig
from . import UnderlinedHeader


class PortfolioConfigDump(Group):
    """
    Rich Renderable to render a Rule with an empty line both before and after the Rule
    """
    def __init__(self, portfolio: PortfolioConfig, **kwargs) -> None:
        """
        Create a Group object containing a simple Rule instance surrounded by empty renderables. This causes an empty line to be printed both above and below
        the Rule

        :param title: The string to display within the Rule instance
        """
        super().__init__(UnderlinedHeader(header='Raw Parsed Portfolio Configuration TOML', style='bold blue'), Pretty(portfolio))
