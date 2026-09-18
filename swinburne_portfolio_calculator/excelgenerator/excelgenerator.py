"""
Provides the ExcelGenerator class that can take a set of calculated Portfolio Results as a gradebook and generate an Excel XLSX file with the results
"""
# Import system libraries
import logging
import pathlib

# Import openpyxl Libraries
from openpyxl import Workbook
from openpyxl.styles import Color

# Import swinburne_portfolio_calculator classes
from ..configs import Unit, FreeSpin, Grading
from ..calculator import MarkType, StudentResult

# Import Worksheet Generators from the excelgenerator submodule
from .portfoliolevelcolours import PortfolioLevelColours
from .summarysheet import SummarySheet
from .resultssheet import ResultsSheet
from .detailssheet import DetailsSheet
from .failresultssheet import FailResultsSheet


class ExcelGenerator:
    """
    Constructs a multi-sheet XLSX spreadsheet containing all calculated Portfolio results
    """
    def __init__(self, gradebook: dict[str, StudentResult], unit: Unit, canvas_name: str, freespin: FreeSpin, grading: Grading, assessment_names: list[str]) -> None:
        """
        Create an Excel XLSX Spreadsheet containing the calculated Portfolio results in ``gradebook``

        :param gradebook: Dictionary of Student Results mapping student ID to an instance of ``StudentResult``
        :param unit: Instance of ``Unit`` containing Unit information (Unit Code and Unit Name)
        :param canvas_name: Canvas Course Name to insert into the MetaData block of the Worksheet
        :param grading: The ``Grading`` object that will be used to calculate the total marks
        :param assessment_names: List of strings identifying the assessment names in the order to add to the spreadsheet results
        """
        self._log = logging.getLogger(f'{__name__.rsplit('.', maxsplit=1)[0]}.{__class__.__name__}')
        self._log.info(f'Initialising Excel Spreadsheet Generator for {unit.code} - {len(gradebook)} students')

        self._gradebook = gradebook
        self._unit = unit
        self._canvas_name = canvas_name
        self._freespin = freespin
        self._grading = grading
        self._assessment_names = assessment_names

    # ── Private Methods ───────────────────────────────────────────────────────
    def _filter_by_band(self, grade_band: int) -> dict[str, StudentResult]:
        """
        Filter the stored ``_gradebook`` to only include students whose final mark (base + bonus) falls into the nominated grade band

        :param grade_band: Portfolio Base Grade Band being filtered for
        :return: Filtered result dictionary ``dict[str, StudentResult]`` where each student result contains a total mark that falls into the grade band as provided
        """
        lower = self._grading.grade_bands[grade_band]
        # Upper is set to None if there is no upper bound
        upper = next(iter(self._grading.grade_bands[grade_band + 1:]), None)

        return {sid: sr for sid, sr in self._gradebook.items() if lower <= sr.total[MarkType.ACTUAL] and (upper is None or sr.total[MarkType.ACTUAL] < upper)}

    def _add_results_and_details(self, workbook: Workbook, title_prefix: str, gradebook: dict[str, StudentResult], colour_rows: bool, tab_colour: Color | None = None) -> None:
        """
        Create paired ``ResultsSheet`` and ``DetailsSheet`` worksheets for the provided ``gradebook``

        :param workbook:      The ``Workbook`` in which to create the sheets
        :param title_prefix:  String to prepend to "Results" and "Details" as the name of the ``Worksheet``
        :param gradebook:     (Filtered) Dictionary of Student Results mapping student ID to an instance of ``StudentResult`` to add to the sheets
        :param colour_rows:   If ``True``, colour all rows of failing students and those whose total mark is at least the maximum Base Mark
        :param tab_colour:    Optional tab colour to apply to both worksheets
        """
        results_sheet = ResultsSheet(workbook=workbook, title_prefix=title_prefix, min_pass_base_grade=self._grading.grade_bands[1], max_pass_base_grade=self._grading.grade_bands[-1])
        results_sheet.append_results(gradebook=gradebook, colour_rows=colour_rows)
        results_sheet.finalise_sheet(tab_colour=tab_colour)

        details_sheet = DetailsSheet(workbook=workbook, title_prefix=title_prefix, freespin=self._freespin, assessment_names=self._assessment_names, grading=self._grading)
        details_sheet.append_results(gradebook=gradebook)
        details_sheet.finalise_sheet(tab_colour=tab_colour)

    # ── Public Methods ────────────────────────────────────────────────────────
    def generate(self, output_path: pathlib.Path) -> None:
        """
        Build and save the complete XLSX spreadsheet

        :param output_path: Path to the output file
        """
        self._log.info(f'Generating Excel Spreadsheet')
        workbook = Workbook()

        # Filter self._gradebook into smaller grade books at each grade band, also calculate the grade distribution
        grade_groups: dict[int, dict[str, StudentResult]] = {index: self._filter_by_band(index) for index in range(len(self._grading.grade_bands))}
        distribution: dict[str, int] = {self._grading.portfolio_grade_labels[index]: len(grade_groups[index]) for index in range(len(self._grading.grade_bands) - 1, -1, -1)}
        self._log.debug(f'  Grade Distribution: {distribution}')

        # Create the summary sheet
        summary_sheet: SummarySheet = SummarySheet(workbook=workbook, unit=self._unit, course_name=self._canvas_name)
        summary_sheet.populate(distribution)

        # Create Results and Details sheets for all students
        self._add_results_and_details(workbook=workbook, title_prefix='', gradebook=self._gradebook, colour_rows=True)

        # Loop backwards from the highest Grade Band to lowest
        for index in range(len(self._grading.grade_bands) - 1, 0, -1):
            # Only add sheets if any students have results at this band
            if not grade_groups[index]: continue

            # Create Results and Details sheets for students at this Grade Band
            self._add_results_and_details(workbook=workbook, title_prefix=self._grading.assessment_grade_labels[index], gradebook=grade_groups[index],
                                          colour_rows=False, tab_colour=PortfolioLevelColours[index])

        if grade_groups[0]:
            # Create Possible Max sheet: Failing students who could achieve the maximum grade as their BEST_POSSIBLE score
            # Filter failing student gradebook to students whose BEST_POSSIBLE total score is in the highest grading band
            possible_max_gradebook = {sid: sr for sid, sr in grade_groups[0].items() if sr.total[MarkType.BEST_POSSIBLE] >= self._grading.grade_bands[-1]}

            if possible_max_gradebook:
                possible_max_sheet = DetailsSheet(workbook=workbook, sheet_name=f'Possible {self._grading.assessment_grade_labels[-1]}', freespin=self._freespin,
                                                  assessment_names=self._assessment_names, grading=self._grading)
                possible_max_sheet.append_results(gradebook=possible_max_gradebook, mark_type=MarkType.BEST_POSSIBLE)
                possible_max_sheet.finalise_sheet(tab_colour=PortfolioLevelColours[len(self._grading.grade_bands) - 1])

            # Create Results sheet for failing students
            fail_sheet = FailResultsSheet(workbook=workbook, title_prefix='Fail')
            fail_sheet.append_results(gradebook=grade_groups[0])
            fail_sheet.finalise_sheet(PortfolioLevelColours[0])

            # Filter assessment names for Fail Details sheet - Limit assessments to only those required to Pass AND where at least one student has failed
            fail_assessment_names: list[str] = [name for name in self._assessment_names
                                                # True IF this assessment is required to Pass - not completing it would result in a Portfolio Level of 0
                                                if next(iter(self._gradebook.values())).find_assessment(name).rubric.base_eligibility[0] == 0
                                                # True if at least one student has failed this assessment
                                                and not all(sr.find_assessment(name).passed for sr in grade_groups[0].values())]

            # Create Details sheet for failing students
            details_sheet = DetailsSheet(workbook=workbook, title_prefix='Fail', freespin=self._freespin, assessment_names=fail_assessment_names, grading=self._grading)
            details_sheet.append_results(grade_groups[0])
            details_sheet.finalise_sheet(PortfolioLevelColours[0])

            # Create Possible Pass sheet, what would failing students score IF they got the Bare Minimum for any unsubmitted assessments
            possible_pass_sheet = DetailsSheet(workbook=workbook, sheet_name='Possible Pass', freespin=self._freespin, assessment_names=self._assessment_names, grading=self._grading)
            possible_pass_sheet.append_results(gradebook=grade_groups[0], mark_type=MarkType.BARE_MINIMUM)
            possible_pass_sheet.finalise_sheet(PortfolioLevelColours[1])

        workbook.save(output_path)
        self._log.info(f'Created XLSX file: {output_path}')
