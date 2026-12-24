"""
NiceGUI user interfaces for the Swinburne Portfolio Calculator and Portfolio Rubric Viewer

All relevant CSS is in ``assets/appgui.css``
"""
from .native import run_native_app
from .calculator_app import run_explorer
from .calculator_database import LoadedData, LoadStatus
from .rubric_gui import RubricGUI, ErrorGUI
from .calculator_gui import CalculatorGUI

__all__ = ['run_native_app', 'run_explorer', 'RubricGUI', 'ErrorGUI', 'CalculatorGUI', 'LoadStatus', 'LoadedData']
