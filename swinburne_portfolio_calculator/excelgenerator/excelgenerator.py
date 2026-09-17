"""
Provides the ExcelGenerator class that can take a set of calculated Portfolio Results as a gradebook and generate an Excel XLSX file with the results
"""
# Import system libraries
import logging
import pathlib

# Import openpyxl Libraries
from openpyxl import Workbook

# Import swinburne_portfolio_calculator classes
from ..configs import Unit, FreeSpin, Grading
from ..calculator import MarkType, AssessmentResult, StudentResult

# Import Worksheet Generators from the excelgenerator submodule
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
        try:
            upper = self._grading.grade_bands[grade_band + 1]
            return {sid: sr for sid, sr in self._gradebook.items() if lower <= sr.total[MarkType.ACTUAL] < upper}
        except IndexError:
            # Error occurs when there is no upper bound (max grade range). In this case use lower bound only
            return {sid: sr for sid, sr in self._gradebook.items() if lower <= sr.total[MarkType.ACTUAL]}

    # ── Public Methods ────────────────────────────────────────────────────────
    def generate(self, output_path: pathlib.Path) -> None:
        """
        Build and save the complete XLSX spreadsheet

        :param output_path: Path to the output file
        """
        self._log.info(f'Generating Excel Spreadsheet')
        workbook = Workbook()

        # Filter self._gradebook into smaller gradebooks at each grade band, also calculate the grade distribution
        grade_groups: dict[int, dict[str, StudentResult]] = {index: self._filter_by_band(index) for index in range(len(self._grading.grade_bands))}
        distribution: dict[str, int] = {self._grading.portfolio_grade_labels[index]: len(grade_groups[index]) for index in range(len(self._grading.grade_bands) - 1, -1, -1)}
        self._log.debug(f'  Grade Distribution: {distribution}')

        # Create the summary sheet
        summary_sheet: SummarySheet = SummarySheet(workbook=workbook, unit=self._unit, course_name=self._canvas_name)
        summary_sheet.populate(distribution)

        # Create Results and Details sheets for all students
        results_sheet = ResultsSheet(workbook=workbook, title_prefix='', min_pass_base_grade=self._grading.grade_bands[1], max_pass_base_grade=self._grading.grade_bands[-1])
        results_sheet.append_results(gradebook=self._gradebook, colour_rows=True)
        results_sheet.finalise_sheet()

        details_sheet = DetailsSheet(workbook=workbook, title_prefix='', freespin=self._freespin, assessment_names=self._assessment_names, grading=self._grading)
        details_sheet.append_results(gradebook=self._gradebook)
        details_sheet.finalise_sheet()

        # Loop backwards from the highest Grade Band to lowest
        for index in range(len(self._grading.grade_bands) - 1, 0, -1):
            if not grade_groups[index]: continue

            label = self._grading.assessment_grade_labels[index]

            # Create Results and Details sheets for students at this Grade Band
            results_sheet = ResultsSheet(workbook=workbook, title_prefix=label, min_pass_base_grade=self._grading.grade_bands[1], max_pass_base_grade=self._grading.grade_bands[-1])
            results_sheet.append_results(gradebook=grade_groups[index], colour_rows=False)
            results_sheet.finalise_sheet()

            details_sheet = DetailsSheet(workbook=workbook, title_prefix=label, freespin=self._freespin, assessment_names=self._assessment_names, grading=self._grading)
            details_sheet.append_results(gradebook=grade_groups[index])
            details_sheet.finalise_sheet()

        if grade_groups[0]:
            # Create Results and Details sheets for failing student
            fail_sheet = FailResultsSheet(workbook=workbook, title_prefix='Fail')
            fail_sheet.append_results(gradebook=grade_groups[0])
            fail_sheet.finalise_sheet()

            fail_assessment_names: list[str] = []
            for name in self._assessment_names:
                # This assessment is not required to Pass the Portfolio, do not add to list of assessments to show on Fail Details sheet
                if next(iter(self._gradebook.values())).find_assessment(name).rubric.base_eligibility[0] > 0: continue

                # All failing students have passed this assessment, do not add to list of assessments to show on Fail Details sheet
                if all((a := sr.find_assessment(name)) and a.passed for sr in grade_groups[0].values()): continue

                # This assessment needs to be on the Fail Details Worksheet
                fail_assessment_names.append(name)

            details_sheet = DetailsSheet(workbook=workbook, title_prefix='Fail', freespin=self._freespin, assessment_names=fail_assessment_names, grading=self._grading)
            details_sheet.append_results(grade_groups[0])
            details_sheet.finalise_sheet()

        workbook.save(output_path)
        self._log.info(f'Created XLSX file: {output_path}')
