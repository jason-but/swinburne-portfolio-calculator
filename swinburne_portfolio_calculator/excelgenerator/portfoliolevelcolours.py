"""
Provides the PortfolioLevelColours dictionary. A dictionary mapping Portfolio Grade Levels to OpenPyXL Color class instances that can be applied within the
generated Spreadsheet
"""
# Import openpyxl Libraries
from openpyxl.styles import Color


PortfolioLevelColours: dict[int, Color] = {0: Color(rgb='E06666'),
                                           1: Color(rgb='FFD966'),
                                           2: Color(rgb='9DC3E6'),
                                           3: Color(rgb='A9D18E'),
                                           4: Color(rgb='70AD47')
                                           }
"""Dictionary mapping Portfolio Grade Levels to OpenPyXL Color class instances that can be applied within the generated Spreadsheet"""
