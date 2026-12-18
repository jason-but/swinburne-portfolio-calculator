"""
Portfolio Explorer - Interactive NiceGUI tool to view current Portfolio results and explore possible outcomes for unsubmitted assessments

When run by a staff member, all (filtered) students in the unit can be selected. When run by a student, only their own results are available.
"""
import bisect
import logging
import pathlib
import sys
from dataclasses import dataclass, field
from typing import Any

import rich.console
from nicegui import app, ui, run
from pydantic import ValidationError

from canvasresults import CanvasResults
from swinburne_portfolio_calculator import PortfolioConfig, AssessmentResult, StudentResult

from .configs import CanvasAPIConfig
from .portfoliolog import PortfolioLog
from .calculator.studentresult import MarkType
from .portfoliocalcargparser import PortfolioCalcArgParser

# The three columns calculated directly by StudentResult (Explore is calculated from a separate StudentResult instance)
FIXED_COLUMNS: list[tuple[MarkType, str]] = [(MarkType.ACTUAL, 'Actual Result'), (MarkType.BARE_MINIMUM, 'Bare Minimum'), (MarkType.BEST_POSSIBLE, 'Highest Possible')]
EXPLORE_TITLE = 'Explore'
APP_TITLE = 'Swinburne Portfolio Calculator'
LOGO_PATH = pathlib.Path(__file__).parent / 'assets' / 'logo.png'
"""Logo displayed to the left of the title. The header is displayed without a logo if this file does not exist"""
ICON_PNG = pathlib.Path(__file__).parent / 'assets' / 'icon.png'
ICON_ICO = pathlib.Path(__file__).parent / 'assets' / 'icon.ico'
"""Square application icon for the title bar and taskbar. PNG is used on Linux/macOS, ICO on Windows (falls back to the other if one is missing)"""
WINDOW_WIDTH = 1150
WINDOW_HEIGHT = 850
"""Initial window size - the height is adjusted to fit the content once the results are displayed"""
GRID_COLUMNS = 'minmax(10rem, 2fr) repeat(4, minmax(6.5rem, 1fr))'

# Text styles for result cells
STYLE_SUBMITTED = 'font-bold'
STYLE_PROJECTED = 'italic text-grey-7'
STYLE_MISSING = 'font-bold text-negative'


def text_glyph(label: str) -> str:
    """
    Force text (not emoji) presentation of symbols in a grade label. Symbols such as ✖ ✔ ❌ are often rendered from a colour emoji font,
    which ignores the CSS text colour. Removing any emoji variation selector (U+FE0F) and appending the text variation selector (U+FE0E)
    after each non-ASCII character makes the browser use a monochrome glyph that follows the text colour
    """
    return ''.join(c if c.isascii() else c + '\ufe0e' for c in label.replace('\ufe0f', ''))


def _portfolio_grade(score: int | float | None) -> int | None:
    """Convert raw Canvas grade into an integer grade as required by the Portfolio Calculator"""
    return None if score is None else round(score)


# ── Canvas download (runs in a worker thread) ───────────────────────────────────────────
@dataclass
class LoadStatus:
    """Progress information shared between the download thread and the NiceGUI loading dialog"""
    text: str = 'Starting...'
    progress: float | None = None
    """Download progress (0.0 - 1.0), or None when no progress bar should be shown"""
    log: list[str] = field(default_factory=list)
    """Completed steps, displayed underneath the spinner"""

    def step(self, message: str) -> None:
        self.log.append(message)


# def _filter_str(value: Any) -> str:
#     """Human readable form of a student/class filter command line option"""
#     return ', '.join(str(v) for v in value) if isinstance(value, (list, tuple, set)) else str(value)


@dataclass
class LoadedData:
    portfolio: PortfolioConfig
    course_name: str
    gradebook: dict[str, StudentResult]


def load_gradebook(args: Any, status: LoadStatus, logger: PortfolioLog) -> LoadedData:
    """
    Load configuration, download all required results from Canvas and calculate a StudentResult for every selected student.
    Blocking - call via ``run.io_bound()``. Progress is reported by updating ``status``
    """
    status.text = 'Loading Portfolio configuration...'
    portfolio: PortfolioConfig = PortfolioConfig.from_file(args.portfolio_config)
    status.step(f'✅ {args.portfolio_config.name}: Portfolio configuration validated')
    canvas_token = CanvasAPIConfig.from_file(args.canvasapi_config).canvas_token
    status.step(f'✅ {args.canvasapi_config.name}: Canvas Token configuration validated')

    # Only assessments are needed - the Portfolio Base/Bonus upload assignments are not required (and may not be visible to students)
    download_names: list[str] = list(portfolio.assessments.keys()) + ([portfolio.freespin.canvas_name] if portfolio.freespin.enabled else [])

    canvas = CanvasResults(canvas_url=str(portfolio.canvas.base_url), token=canvas_token)

    status.text = 'Fetching Canvas Unit details...'
    for _ in canvas.find_courses(portfolio.unit.code): ...
    canvas.set_course(canvas.courses[0])
    status.step(f'📚 Selected unit: {canvas.course.name}')

    status.text = 'Validating Portfolio Assessments are in Canvas Shell...'
    for _ in canvas.find_assignments(): ...
    canvas.validate_assignments(assignment_names=download_names)
    status.step(f'✅ Validated all {len(download_names)} Portfolio Assessments')

    status.text = 'Downloading Student details...'
    canvas.select_students(student_filter=args.filter_students, section_filter=args.filter_classes)
    status.step(f'👨 {len(canvas.students)} student(s) selected')

    status.text = 'Downloading Student grades...'
    status.progress = 0.0
    for result in canvas.download_gradebook(download_names):
        status.progress = result['percentage']
    status.progress = None
    status.step(f'💯 {canvas.gradebook_str}')

    status.text = 'Calculating Portfolio results...'
    gradebook: dict[str, StudentResult] = {}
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
            logger.app_log.warning(f'Unable to calculate Portfolio result for {student_id}: {e}')

    if not gradebook: raise RuntimeError('No student results could be calculated')
    return LoadedData(portfolio=portfolio, course_name=canvas.course.name, gradebook=gradebook)


# ── Header ──────────────────────────────────────────────────────────────────────────
def header(subtitle: str) -> None:
    """Header bar: logo (if available) to the left of the fixed title, with a subtitle underneath the title"""
    with ui.row().classes('items-center gap-4 no-wrap'):
        if LOGO_PATH.is_file():
            ui.image(LOGO_PATH).props('fit=contain no-spinner').classes('h-16 w-32 shrink-0')    # Logo is twice as wide as it is high
        with ui.column().classes('gap-0'):
            ui.label(APP_TITLE).classes('text-h5 leading-tight')
            ui.label(subtitle).classes('text-grey-7')


# ── Explorer UI ─────────────────────────────────────────────────────────────────────────
def build_explorer(data: LoadedData) -> None:
    """Build the Portfolio Explorer UI in the current NiceGUI context"""
    portfolio, course_name, gradebook = data.portfolio, data.course_name, data.gradebook
    grading = portfolio.grading
    freespin_enabled = portfolio.freespin.enabled

    # Explore state, kept per student so switching students and back retains selections
    #  - explore_grades: Student ID -> {assessment index -> selected grade} (only unsubmitted assessments appear)
    #  - explore_freespin: Student ID -> whether Free Spin is treated as used
    # Student selector options (Student ID -> name), sorted by name. The ID is the value so duplicate names remain distinct
    student_options: dict[str, str] = {sid: r.name for sid, r in sorted(gradebook.items(), key=lambda item: (item[1].name.casefold(), item[0]))}
    state: dict[str, Any] = {'student_id': next(iter(student_options)), 'reasons_open': False}
    explore_grades: dict[str, dict[int, int]] = {}
    explore_freespin: dict[str, bool] = {}

    def current() -> StudentResult:
        return gradebook[state['student_id']]

    def explore_selection() -> dict[int, int]:
        """Explore selections for the current student, defaulting unsubmitted assessments to their lowest possible grade (normally 0)"""
        sid = state['student_id']
        if sid not in explore_grades:
            result = current()
            explore_grades[sid] = {i: min(a.rubric.base_eligibility) for i, a in enumerate(result.assessments) if a.grade is None}
            explore_freespin[sid] = result.freespin_used
        return explore_grades[sid]

    def explore_result() -> StudentResult:
        """
        Separate StudentResult where every unsubmitted assessment is given the selected Explore grade. As all assessments now have grades,
        MarkType.ACTUAL of this instance is the Explore result
        """
        result, grades = current(), explore_selection()
        return StudentResult(name=result.name, student_id=result.student_id, sid=result.sid,
                             freespin_used=explore_freespin[state['student_id']],
                             freespin_config=result.freespin_config, grading=result.grading,
                             assessments=[a.model_copy(update={'grade': grades[i]}) if i in grades else a for i, a in enumerate(result.assessments)])

    def portfolio_label(total: int) -> str:
        """Portfolio grade label (eg. N/P/C/D/HD) for a total mark"""
        return grading.portfolio_grade_labels[max(0, bisect.bisect_right(grading.grade_bands, total) - 1)]

    # ── Event handlers ──────────────────────────────────────────────────────────────────
    def refresh_all() -> None:
        assessments_panel.refresh()
        marks_panel.refresh()

    def select_student(student_id: str) -> None:
        if student_id not in gradebook: return
        state['student_id'] = student_id
        id_label.set_text(student_id)
        refresh_all()

    def set_grade(index: int, grade: int) -> None:
        explore_selection()[index] = grade
        refresh_all()       # Assessments panel is refreshed too so the Explore dropdown colour tracks failing (0) selections

    def set_freespin(used: bool) -> None:
        explore_freespin[state['student_id']] = used
        marks_panel.refresh()

    def reset_explore() -> None:
        explore_grades.pop(state['student_id'], None)
        refresh_all()

    # ── Cell helpers ────────────────────────────────────────────────────────────────────
    def header_row(first: str) -> None:
        for title in [first] + [t for _, t in FIXED_COLUMNS] + [EXPLORE_TITLE]:
            ui.label(title).classes('font-bold text-grey-8' + ('' if title == first else ' text-center'))

    def cell(text: str, style: str) -> None:
        ui.label(text_glyph(text)).classes(f'text-center {style}')

    def result_style(assessment: AssessmentResult, mark_type: MarkType) -> str:
        """
        - Unsubmitted (Actual column) or failed (grade 0) results are red
        - Results recorded in Canvas are bold
        - Projected results for unsubmitted assessments are grey italic
        """
        if assessment.grade is None:
            return STYLE_MISSING if mark_type == MarkType.ACTUAL or assessment.adjusted_grade(mark_type) == 0 else STYLE_PROJECTED
        return STYLE_MISSING if assessment.grade == 0 else STYLE_SUBMITTED

    # ── Refreshable panels ──────────────────────────────────────────────────────────────
    @ui.refreshable
    def assessments_panel() -> None:
        result, grades = current(), explore_selection()
        with ui.grid(columns=GRID_COLUMNS).classes('w-full items-center gap-x-4 gap-y-2'):
            header_row('Assessment')

            if freespin_enabled:
                ui.label('Free Spin')
                used_text = 'Used' if result.freespin_used else 'Available'
                for _ in FIXED_COLUMNS: cell(used_text, STYLE_SUBMITTED if result.freespin_used else STYLE_PROJECTED)
                if result.freespin_used:
                    cell(used_text, STYLE_SUBMITTED)
                else:
                    ui.select(options={False: 'Available', True: 'Used'}, value=explore_freespin[state['student_id']],
                              on_change=lambda e: set_freespin(bool(e.value))).props('dense outlined options-dense').classes('w-full')

            for i, assessment in enumerate(result.assessments):
                ui.label(assessment.label)
                for mark_type, _ in FIXED_COLUMNS: cell(assessment.result(mark_type), result_style(assessment, mark_type))
                if assessment.grade is not None:
                    cell(assessment.result(MarkType.ACTUAL), result_style(assessment, MarkType.ACTUAL))
                else:
                    failing = grades[i] == 0
                    ui.select(options={grade: text_glyph(assessment.labels[grade]) for grade in sorted(assessment.rubric.base_eligibility)}, value=grades[i],
                              on_change=lambda e, idx=i: set_grade(idx, e.value)) \
                        .props('dense outlined options-dense' + (' color=negative' if failing else '')) \
                        .classes('w-full' + (' explore-fail' if failing else ''))

    @ui.refreshable
    def marks_panel() -> None:
        result, explore = current(), explore_result()
        # Values for each of the four columns: three MarkTypes from the real result, plus ACTUAL from the Explore result
        columns: list[tuple[str, StudentResult, MarkType]] = [(title, result, mt) for mt, title in FIXED_COLUMNS] + [(EXPLORE_TITLE, explore, MarkType.ACTUAL)]

        with ui.grid(columns=GRID_COLUMNS).classes('w-full items-center gap-x-4 gap-y-2'):
            ui.label('Portfolio Base Marks').classes('font-bold')
            for title, r, mt in columns:
                with ui.row().classes('justify-center items-center gap-1 no-wrap'):
                    ui.label(str(r.base[mt])).classes('font-bold')
                    with ui.icon('info', size='xs').classes('text-grey-6 cursor-help'):
                        ui.tooltip(r.reason[mt]).classes('text-body2 max-w-xs')

            ui.label('Portfolio Bonus Marks').classes('font-bold')
            for _, r, mt in columns: ui.label(str(r.bonus[mt])).classes('text-center font-bold')

            ui.label('Portfolio Total').classes('font-bold')
            for _, r, mt in columns:
                ui.badge(f'{r.total[mt]} ({portfolio_label(r.total[mt])})',
                         color='negative' if r.base[mt] < grading.grade_bands[1] else 'primary').classes('justify-self-center text-sm')

        # Base mark reasons can be long, so show each column as a card of chips inside a collapsible section
        with ui.expansion('Expand to see what assessments have resulted in this Base Mark being allocated', icon='help_outline', value=state['reasons_open'],
                          on_value_change=lambda e: state.update(reasons_open=e.value)).classes('w-full'):
            with ui.grid(columns=2).classes('w-full gap-3'):
                for title, r, mt in columns:
                    with ui.card().tight().classes('p-3'):
                        ui.label(f'{title}: {r.base[mt]}').classes('font-bold')
                        with ui.row().classes('gap-1'):
                            for item in r.reason[mt].split(', '):
                                ui.chip(item, color='grey-3').props('dense square')

    # ── Layout ──────────────────────────────────────────────────────────────────────────
    # Quasar renders the selected value of a q-select in .q-field__native, which ignores the field colour and input-class,
    # so failing Explore selections need explicit CSS to show the selected label in red
    ui.add_css('''
        .q-page, .q-menu { font-variant-emoji: text; }
        .explore-fail .q-field__native, .explore-fail .q-field__native span { color: var(--q-negative) !important; font-weight: bold; }
        .explore-fail .q-field__control:before { border-color: var(--q-negative); }
    ''')

    with ui.column().classes('w-full max-w-5xl mx-auto p-4 gap-4'):
        with ui.row().classes('w-full items-center no-wrap'):
            header(subtitle=course_name)
            ui.space()
            ui.button('Exit', icon='close', on_click=app.shutdown).props('flat color=negative')

        with ui.card().classes('w-full'):
            with ui.row().classes('w-full items-center gap-6'):
                with ui.column().classes('gap-0 w-40'):
                    ui.label('Student ID').classes('text-caption text-grey-7')
                    id_label = ui.label(state['student_id']).classes('text-h6')
                if len(student_options) > 1:
                    # Searchable by name - the select displays the name while its value is the Student ID
                    ui.select(options=student_options, value=state['student_id'], label='Student Name', with_input=True,
                              on_change=lambda e: select_student(e.value)).props('outlined dense').classes('w-80')
                else:
                    # Only one student (student running the program, or filters selected a single student) - no dropdown required
                    with ui.column().classes('gap-0'):
                        ui.label('Student Name').classes('text-caption text-grey-7')
                        ui.label(current().name).classes('text-h6')
                ui.space()
                ui.button('Reset Explore', icon='restart_alt', on_click=reset_explore).props('flat')

        with ui.card().classes('w-full'):
            assessments_panel()
            ui.separator().classes('my-2')
            marks_panel()

        with ui.row().classes('gap-4 text-caption'):
            ui.label('Bold: recorded in Canvas').classes('font-bold')
            ui.label('Italic: projected for unsubmitted assessments').classes('italic text-grey-7')
            ui.label('Red: failed or not submitted').classes('font-bold text-negative')
            ui.label('Explore starts at the lowest grade and can be changed for any unsubmitted assessment').classes('text-grey-7')


# ── Entry point ─────────────────────────────────────────────────────────────────────────
def main():
    console = rich.console.Console(stderr=True)
    logger = PortfolioLog(console=console, app_log=logging.getLogger('portfolio_explorer'))

    try:
        args = PortfolioCalcArgParser(description=__doc__, arglist=['Portfolio configuration:portfolio_config', 'Portfolio configuration:canvasapi_config',
                                                                    'Canvas:filter_students', 'Canvas:filter_classes',
                                                                    'Extra functionality:help', 'Extra functionality:verbose', 'Extra functionality:version']).parse_args()
        logger.set_level(args.log_level)
        logging.getLogger('canvasresults').setLevel(args.log_level)
    except Exception as e:
        logger.app_log.error(e)
        sys.exit(1)

    # Downloaded data is cached so a page reload does not download from Canvas again
    cache: dict[str, LoadedData] = {}

    @ui.page('/')
    def index() -> None:
        content = ui.column().classes('w-full')

        if 'data' in cache:
            with content: build_explorer(cache['data'])
            ui.timer(0.1, fit_window, once=True)
            return

        status = LoadStatus()

        # ── Loading dialog ──────────────────────────────────────────────────────────────
        with ui.dialog().props('persistent') as dialog, ui.card().classes('min-w-[28rem] items-center gap-3'):
            header(subtitle='Loading results from Canvas...')
            spinner = ui.spinner('dots', size='xl', color='primary')
            status_label = ui.label().classes('text-body1')
            progress_bar = ui.linear_progress(value=0, show_value=False).classes('w-full')
            steps = ui.column().classes('w-full gap-0 text-caption text-grey-8')
            error_label = ui.label().classes('text-negative whitespace-pre-wrap')
            error_label.set_visibility(False)
            close_button = ui.button('Close', on_click=lambda: app_shutdown()).props('color=negative')
            close_button.set_visibility(False)

        shown_steps = [0]

        def update_dialog() -> None:
            status_label.set_text(status.text)
            progress_bar.set_visibility(status.progress is not None)
            if status.progress is not None: progress_bar.set_value(status.progress)
            for message in status.log[shown_steps[0]:]:
                with steps: ui.label(message)
            shown_steps[0] = len(status.log)

        poll = ui.timer(0.1, update_dialog)
        dialog.open()

        async def load() -> None:
            try:
                cache['data'] = await run.io_bound(load_gradebook, args, status, logger)
            except Exception as e:
                poll.deactivate()
                update_dialog()
                if logger.app_log.isEnabledFor(logging.DEBUG): console.print_exception()
                logger.app_log.error(e)
                spinner.set_visibility(False)
                progress_bar.set_visibility(False)
                status_label.set_text('Unable to load Portfolio results')
                error_label.set_text(str(e))
                error_label.set_visibility(True)
                close_button.set_visibility(True)
                return
            poll.deactivate()
            dialog.close()
            with content: build_explorer(cache['data'])
            await fit_window()

        # Start the download once the page is delivered so the dialog is displayed while downloading
        ui.timer(0.1, load, once=True)

    def app_shutdown() -> None:
        app.shutdown()

    async def fit_window() -> None:
        """
        Resize the native window height to fit the page content so no scroll bar is shown initially. If the content is taller than the
        available screen height, the window is limited to the screen height and the page scrolls as normal
        """
        window = app.native.main_window
        if window is None: return       # Not running in native mode
        try:
            # Measure after the browser has laid out the page:
            #  - content: full height of the rendered page
            #  - frame: height of the window title bar/borders (outer - inner)
            #  - screen: usable screen height (excluding taskbar/dock)
            sizes = await ui.run_javascript('''
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
                return {content: document.documentElement.scrollHeight,
                        frame: Math.max(0, window.outerHeight - window.innerHeight),
                        screen: window.screen.availHeight};
            ''', timeout=3.0)
            height = min(int(sizes['content']) + int(sizes['frame']), int(sizes['screen']))
            window.resize(WINDOW_WIDTH, height)
        except Exception as e:
            logger.app_log.debug(f'Unable to resize window to fit content: {e}')

    # native=True opens a desktop window (requires pywebview: pip install "nicegui[native]") rather than a browser tab
    # reload=False is required as the app is started from main() inside a package rather than as a top-level script
    # ── Application icon (title bar and taskbar) ──
    #  - favicon: NiceGUI applies a local .ico favicon as the native window icon on Windows
    #  - start_args['icon']: passed to webview.start(icon=...) which sets the icon on GTK/Qt (Linux) and macOS in recent pywebview versions
    icon_files = [ICON_ICO, ICON_PNG] if sys.platform == 'win32' else [ICON_PNG, ICON_ICO]
    icon = next((f for f in icon_files if f.is_file()), None)
    if icon is not None:
        app.native.start_args['icon'] = str(icon)
    else:
        logger.app_log.debug(f'No application icon found ({ICON_PNG.name} / {ICON_ICO.name}), using default icon')

    ui.run(title=APP_TITLE, favicon=icon, native=True, window_size=(WINDOW_WIDTH, WINDOW_HEIGHT), reload=False, show_welcome_message=False)
