"""
Portfolio Explorer - Interactive NiceGUI tool to view current Portfolio results and explore possible outcomes for unsubmitted assessments

When run by a staff member, all (filtered) students in the unit can be selected. When run by a student, only their own results are available.
"""
import argparse
import functools

from pydantic import ValidationError

from canvasresults import CanvasResults
from swinburne_portfolio_calculator import PortfolioConfig, AssessmentResult, StudentResult

from .appgui import run_native_app, CalculatorApp, LoadedData, LoadStatus
from .configs import CanvasAPIConfig
from .portfoliocalcargparser import PortfolioCalcArgParser


APP_TITLE = 'Swinburne Portfolio Calculator'
"""Application title - displayed on the title bar and in the title block"""
WINDOW_WIDTH = 1150
WINDOW_HEIGHT = 850
"""Initial window size - the height is adjusted to fit the content once the results are displayed"""


def _portfolio_grade(score: int | float | None) -> int | None:
    """
    Convert a raw Canvas score into the integer grade required by the Portfolio Calculator

    :param score: Score downloaded from Canvas, or ``None`` if the assessment has not been graded
    :return: Score rounded to the nearest integer, or ``None`` if ungraded
    """
    return None if score is None else round(score)


def load_portfolio_results(args: argparse.Namespace, status: LoadStatus) -> LoadedData:
    """
    Load the configuration, download all required results from Canvas and calculate a ``StudentResult`` for every selected student

    Blocking - call via ``run.io_bound()``. Progress is reported by updating ``status``. Students whose result cannot be calculated are
    skipped and reported in ``LoadedData.warnings``.

    :param args: Parsed command line arguments (``portfolio_config``, ``canvasapi_config``, ``filter_students``, ``filter_classes``)
    :param status: Progress information displayed by the loading dialog
    :return: Portfolio configuration, Canvas course name, the calculated result of each student and any warnings
    :raises pydantic.ValidationError: If a configuration file is not valid
    :raises OSError: If a configuration file cannot be read
    :raises IndexError: If no Canvas course matches the unit code
    :raises RuntimeError: If no student results could be calculated
    :raises Exception: Any error raised by ``CanvasResults`` while communicating with Canvas (eg. authentication, network or missing
                       assignment errors) is propagated unchanged
    """
    status.text = 'Loading Portfolio configuration...'
    portfolio: PortfolioConfig = PortfolioConfig.from_file(path=args.portfolio_config)
    status.complete_step(f'✅ {args.portfolio_config.name}: Portfolio configuration validated')
    canvas_token = CanvasAPIConfig.from_file(path=args.canvasapi_config).canvas_token
    status.complete_step(f'✅ {args.canvasapi_config.name}: Canvas Token configuration validated')

    # Only assessments are needed - the Portfolio Base/Bonus upload assignments are not required (and may not be visible to students)
    download_names: list[str] = list(portfolio.assessments.keys()) + ([portfolio.freespin.canvas_name] if portfolio.freespin.enabled else [])

    canvas = CanvasResults(canvas_url=str(portfolio.canvas.base_url), token=canvas_token)

    status.text = 'Fetching Canvas Unit details...'
    for _ in canvas.find_courses(portfolio.unit.code): ...
    canvas.set_course(canvas.courses[0])
    status.complete_step(f'📚 Selected unit: {canvas.course.name}')

    status.text = 'Validating Portfolio Assessments are in Canvas Shell...'
    for _ in canvas.find_assignments(): ...
    canvas.validate_assignments(assignment_names=download_names)
    status.complete_step(f'✅ Validated all {len(download_names)} Portfolio Assessments')

    status.text = 'Downloading Student details...'
    canvas.select_students(student_filter=args.filter_students, section_filter=args.filter_classes)
    status.complete_step(f'👨 {len(canvas.students)} student(s) selected')

    status.text = 'Downloading Student grades...'
    status.progress = 0.0
    for result in canvas.download_gradebook(download_names):
        status.progress = result['percentage']
    status.progress = None
    status.complete_step(f'💯 {canvas.gradebook_str}')

    status.text = 'Calculating Portfolio results...'
    gradebook: dict[str, StudentResult] = {}
    warnings: list[str] = []
    for student_id, student in canvas.students.items():
        try:
            student_grades = canvas.gradebook[student_id]
            gradebook[student_id] = StudentResult(name=student.sortable_name,
                                                  student_id=student_id,
                                                  sid=student.id,
                                                  freespin_config=portfolio.freespin,
                                                  grading=portfolio.grading,
                                                  freespin_used=bool(student_grades[portfolio.freespin.canvas_name]) if portfolio.freespin.enabled else False,
                                                  assessments=[AssessmentResult(rubric=assessment,
                                                                                grade=_portfolio_grade(student_grades[canvas_name]),
                                                                                labels=portfolio.grading.binary_assessment_labels if len(assessment.base_eligibility) == 2 else portfolio.grading.assessment_grade_labels)
                                                               for canvas_name, assessment in portfolio.assessments.items()]
                                                  )
        except (ValidationError, KeyError, TypeError) as e:
            warnings.append(f'Unable to calculate Portfolio result for {student_id}: {e}')

    if not gradebook:
        raise RuntimeError('No student results could be calculated')
    return LoadedData(portfolio=portfolio, course_name=canvas.course.name, gradebook=gradebook, warnings=warnings)


def main() -> None:
    """
    Entry point of the installed ``explorer`` script: parse the command line and run the Portfolio Explorer

    Configuration and Canvas errors are not fatal; they are displayed in the application window instead of the results.
    """
    args = PortfolioCalcArgParser(description=__doc__, arglist=['Portfolio configuration:portfolio_config', 'Portfolio configuration:canvasapi_config',
                                                                'Canvas:filter_students', 'Canvas:filter_classes',
                                                                'Extra functionality:help', 'Extra functionality:version']).parse_args()

    calculator = CalculatorApp(title=APP_TITLE, window_width=WINDOW_WIDTH, load_data=functools.partial(load_portfolio_results, args))
    run_native_app(root=calculator.build_page, title=APP_TITLE, window_size=(WINDOW_WIDTH, WINDOW_HEIGHT))
