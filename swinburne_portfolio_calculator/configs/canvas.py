"""
Provides the Canvas class. A Pydantic model that can parse and validate the [canvas] portion of the PortfolioConfig TOML file and store the information for later use
"""
# Import System Libraries
from pydantic import BaseModel, Field, HttpUrl, ConfigDict


class Canvas(BaseModel):
    """
    Validate the [canvas] part of the TOML file

    Contains information about the Canvas URL and the assessment names to upload the calculated Portfolio Base and Bonus Marks to
    """
    model_config = ConfigDict(extra="forbid")
    """Define model to validate such that no extra field names are allowed"""

    base_url: HttpUrl
    """The Canvas base URL to access via the Canvas API"""
    portfolio_base_assignment: str = Field(min_length=1)
    """The name of the Canvas Assessment where the calculated Portfolio Base Mark should be uploaded to"""
    portfolio_bonus_assignment: str = Field(min_length=1)
    """The name of the Canvas Assessment where the calculated Portfolio Bonus Marks should be uploaded to"""
