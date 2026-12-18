"""
Portfolio Rubric Viewer - Graphical tool to view the Portfolio Rubric, rules, and calculation process

The configuration file is validated on startup. If valid, the configuration is displayed in a tabbed interface, otherwise the validation errors are displayed.
"""
import html
import pathlib
import sys
from collections.abc import Callable, Iterable
from itertools import zip_longest
from importlib.resources import files

from nicegui import app, ui

from .configs import PortfolioConfig, Grading, AssessmentRubric
from .portfoliocalcargparser import PortfolioCalcArgParser

APP_TITLE = 'Swinburne Portfolio Rubric'
"""Application title - displayed on title bar and main window"""
APP_SUBTITLE = 'Portfolio Configuration Viewer'
"""Subtitle used only when the configuration cannot be loaded (otherwise the unit is displayed as the subtitle)"""
_ASSETS = files('swinburne_portfolio_calculator') / 'assets'
LOGO_PATH = _ASSETS / 'logo.png'
"""Logo displayed to the left of the title. The header is displayed without a logo if this file does not exist"""
ICON_PNG = _ASSETS / 'icon.png'
ICON_ICO = _ASSETS / 'icon.ico'
"""Square application icon for the title bar and taskbar. PNG is used on Linux/macOS, ICO on Windows (falls back to the other if one is missing)"""
WINDOW_WIDTH = 1250
WINDOW_HEIGHT = 900
SWINBURNE_RED = '#DC2D27'

CSS = f'''
.cfg-title      {{ font-size: 1.05rem; font-weight: 700; color: var(--q-primary); margin: 0.25rem 0 0.5rem 0; }}
.cfg-heading    {{ font-size: 1.35rem; font-weight: 700; padding-bottom: 0.2rem; margin-bottom: 0.75rem; border-bottom: 2px solid currentColor; }}
.cfg-table      {{ border-collapse: collapse; font-size: inherit; }}
.cfg-table th   {{ background: #f3f4f6; color: #374151; font-weight: 700; text-align: left; padding: 0.4rem 0.8rem; border-bottom: 2px solid {SWINBURNE_RED}; }}
.cfg-table td   {{ padding: 0.35rem 0.8rem; border-bottom: 1px solid #e5e7eb; vertical-align: top; }}
.cfg-table tbody tr:nth-child(even) {{ background: #fafafa; }}
.cfg-table tbody tr:hover           {{ background: #fdf2f2; }}
.cfg-table .c   {{ text-align: center; }}
.cfg-table th.group {{ text-align: center; border-bottom: 1px solid #d1d5db; }}
.cfg-table .icon {{ width: 2rem; text-align: center; }}
.cfg-url        {{ margin: 0 0 0.5rem 0.25rem; }}
.cfg-list       {{ list-style: disc; margin: 0 0 0 1.5rem; line-height: 1.6; }}
.cfg-list ul    {{ list-style: circle; margin-left: 1.5rem; }}
.cfg-note       {{ font-style: italic; color: #4b5563; }}
.cfg-info       {{ cursor: help; }}
.cfg-tip        {{ font-size: 0.9rem; line-height: 1.45; max-width: 24rem; }}
.cfg-tip .hl    {{ font-weight: 700; color: #fde68a; }}
.cfg-tip .hl-pos {{ font-weight: 700; color: #86efac; }}
.b    {{ font-weight: 700; }}
.blue {{ font-weight: 700; color: var(--q-primary); }}
.pos  {{ font-weight: 700; color: #15803d; }}
.neg  {{ font-weight: 700; color: #b91c1c; }}
.muted {{ color: #9ca3af; }}
'''


# ── HTML helpers ────────────────────────────────────────────────────────────────────────
# Rich markup is replaced by small HTML fragments. All configuration values are escaped, the helpers below return pre-built (safe) HTML
def e(value: object) -> str:
    """Escape a configuration value for HTML, forcing text (not emoji) presentation of symbols so they follow the CSS text colour"""
    text = str(value).replace('\ufe0f', '')
    return html.escape(''.join(c if c.isascii() else c + '\ufe0e' for c in text))


def span(cls: str, value: object) -> str:
    return f'<span class="{cls}">{e(value)}</span>'


def blue(value: object) -> str: return span('blue', value)
def bold(value: object) -> str: return span('b', value)
def pos(value: object) -> str: return span('pos', value)
def neg(value: object) -> str: return span('neg', value)
def hl(value: object) -> str: return span('hl', value)
"""Highlight within a (dark background) hover tooltip"""
def hl_pos(value: object) -> str: return span('hl-pos', value)


def show_html(content: str) -> None:
    """ui.html requires an explicit ``sanitize`` argument from NiceGUI 3.0, earlier versions do not accept it. Content here is built from escaped values"""
    try:
        ui.html(content, sanitize=False)
    except TypeError:
        ui.html(content)


def info(tip_html: str) -> None:
    """Hover (i) icon displaying the provided HTML in a tooltip"""
    with ui.icon('info_outline', size='1.2rem', color='primary').classes('cfg-info'):
        with ui.tooltip().classes('cfg-tip').props('max-width="24rem"'):
            show_html(tip_html)


def title(icon: str, text: str, tip: str | None = None) -> None:
    """Section title, optionally followed by a hover (i) icon"""
    if tip is None:
        show_html(f'<div class="cfg-title">{icon} {e(text)}</div>')
        return
    with ui.row().classes('items-center gap-1 no-wrap'):
        show_html(f'<div class="cfg-title">{icon} {e(text)}</div>')
        info(tip)


def heading(text: str, colour: str, tip: str | None = None) -> None:
    if tip is None:
        show_html(f'<div class="cfg-heading" style="color: {colour}">{e(text)}</div>')
        return
    with ui.row().classes('items-center gap-2 no-wrap'):
        show_html(f'<div class="cfg-heading" style="color: {colour}">{e(text)}</div>')
        info(tip)


def bullets(items: Iterable[str | tuple[str, list]]) -> str:
    """Nested bullet list. Each item is HTML, or a tuple of (HTML, child items)"""
    parts = []
    for item in items:
        if isinstance(item, tuple):
            parts.append(f'<li>{item[0]}{bullets(item[1])}</li>')
        else:
            parts.append(f'<li>{item}</li>')
    return f'<ul class="cfg-list">{"".join(parts)}</ul>'


def bullet_section(icon: str, text: str, items: Iterable[str | tuple[str, list]]) -> None:
    title(icon, text)
    show_html(bullets(items))


def table(headers: list[str], rows: Iterable[list[str]], *, centre: Iterable[int] = (), icon_col: bool = False, group: tuple[int, str] | None = None) -> None:
    """
    Display a formatted table. Cells are HTML
    :param headers: Column headers (plain text)
    :param rows: Table rows, each a list of HTML cells
    :param centre: Indexes of centred columns
    :param icon_col: First column is a narrow icon column
    :param group: Optional (first column index, label) - adds a grouping header spanning from that column to the last column (used for grade columns)
    """
    centre = set(centre)

    def cls(i: int) -> str:
        return ' class="icon"' if icon_col and i == 0 else ' class="c"' if i in centre else ''

    if group is None:
        head = '<tr>' + ''.join(f'<th{cls(i)}>{e(h)}</th>' for i, h in enumerate(headers)) + '</tr>'
    else:
        first, label = group
        head = ('<tr>' + ''.join(f'<th rowspan="2">{e(h)}</th>' for h in headers[:first]) +
                f'<th class="group" colspan="{len(headers) - first}">{e(label)}</th></tr>' +
                '<tr>' + ''.join(f'<th{cls(i + first)}>{e(h)}</th>' for i, h in enumerate(headers[first:])) + '</tr>')
    body = ''.join('<tr>' + ''.join(f'<td{cls(i)}>{c}</td>' for i, c in enumerate(row)) + '</tr>' for row in rows)
    show_html(f'<table class="cfg-table"><thead>{head}</thead><tbody>{body}</tbody></table>')


# ── Hover text ──────────────────────────────────────────────────────────────────────────
TIP_FREESPIN_COLUMN = (f'The {hl("Free Spin")} column indicates whether this assessment is {hl_pos("eligible")} '
                       f'to be considered when applying the {hl("Free Spin")}')
TIP_FREESPIN_REQUIREMENTS = (f'Assuming you have {hl("not used")} your {hl("Free Spin")} during semester, {hl("one")} '
                             f'{hl_pos("eligible")} Free Spin Assessment (see {hl("Canvas")} tab) may be {hl("excluded")} '
                             f'from the requirements listed in this table')
TIP_SPECIAL_CASES = (f'If a student gets the {hl("exact grades")} for each assessment as listed in the {hl("Required Assessment Grades")} table, '
                     f'the final {hl("Portfolio Base/Bonus marks")} will be awarded as per the {hl("Allocated Portfolio Grades")} table')
FREESPIN_NOTE = ('The Free Spin can be used to boost your base mark by allowing one non-fail result to be excluded from the calculation process')


# ── Grading helpers ─────────────────────────────────────────────────────────────────────
def result_label(grading: Grading, rubric: AssessmentRubric, result: int) -> str:
    """Binary assessments (exactly 2 eligibility entries) use binary labels, otherwise standard assessment labels"""
    return grading.binary_assessment_labels[result] if len(rubric.base_eligibility) == 2 else grading.assessment_grade_labels[result]


def column_labels(grading: Grading) -> dict[int, str]:
    """Grade column labels combining standard and binary labels for the same result value (eg. ``P/✔``)"""
    return {r: a if a == b else (a or b) if not (a and b) else f'{a}/{b}'
            for r, (a, b) in enumerate(zip_longest(grading.assessment_grade_labels, grading.binary_assessment_labels))}


def bonus_points(points: int) -> str:
    if points > 0: return pos(f'+{points}')
    if points < 0: return neg(points)
    return span('muted', '—')


# ── Tabs ────────────────────────────────────────────────────────────────────────────────
def overview_tab(portfolio: PortfolioConfig) -> None:
    unit, grading = portfolio.unit, portfolio.grading
    title('📝', 'Portfolio Summary Information')
    rows = [['🏷', blue('Unit Information'), e(f'{unit.code} — {unit.name}')],
            ['⭐', blue('Available Portfolio Base Grades'), e(', '.join(f'{g} ({l})' for g, l in zip(grading.grade_bands, grading.portfolio_grade_labels) if g > 0))],
            [neg('▼'), blue('Minimum Portfolio Bonus Marks'), e(grading.min_bonus_marks)],
            [pos('▲'), blue('Maximum Portfolio Bonus Marks'), e(grading.max_bonus_marks)],
            ['❌', f'{neg("FAILED")} {blue("Portfolio — Available Portfolio Base Grades")}', e(', '.join(str(m) for m in grading.fail_mark_bands))]]
    if portfolio.freespin.enabled:
        rows.append(['🎁', blue('Free Spin'), f'{pos("Available")} — if not already used<br><span class="cfg-note">{e(FREESPIN_NOTE)}</span>'])
    table(['', 'Property', 'Configuration'], rows, icon_col=True)


def canvas_tab(portfolio: PortfolioConfig) -> None:
    canvas, freespin, grading = portfolio.canvas, portfolio.freespin, portfolio.grading
    title('🌎', 'Canvas URL')
    show_html(f'<div class="cfg-url"><a href="{e(canvas.base_url)}" target="_blank">{e(canvas.base_url)}</a></div>')

    ui.element('div').classes('h-2')
    title('📊', 'Canvas — Portfolio Assessments', tip=TIP_FREESPIN_COLUMN if freespin.enabled else None)
    headers = ['Assessment Name', 'Display Name', 'Allowed Results'] + (['Free Spin?'] if freespin.enabled else [])
    rows = [[bold(name), e(rubric.display_name), e(', '.join(result_label(grading, rubric, x) for x in rubric.base_eligibility)),
             *([pos('✔') if rubric.freespin_eligible else neg('✖')] if freespin.enabled else [])]
            for name, rubric in portfolio.assessments.items()]
    table(headers, rows, centre=[3])

    ui.element('div').classes('h-2')
    title('📊', 'Canvas — Other Assessments')
    rows = []
    if freespin.enabled:
        rows.append(['Canvas assessment signifying whether student has used their Free Spin', blue(freespin.canvas_name)])
    rows.append([f'Canvas assessment as destination to upload Portfolio {bold("Base")} Marks', blue(canvas.portfolio_base_assignment)])
    rows.append([f'Canvas assessment as destination to upload Portfolio {bold("Bonus")} Marks', blue(canvas.portfolio_bonus_assignment)])
    table(['Purpose', 'Assessment Name'], rows)


def grade_tab(portfolio: PortfolioConfig, grade_band: int) -> None:
    grading, assessments = portfolio.grading, portfolio.assessments
    label = grading.portfolio_grade_labels[grade_band]
    heading(f'{label} (≥ {grading.grade_bands[grade_band]} marks) Portfolio Configuration', '#15803d')

    # ── Base grade ──
    bullet_section('📊', 'Portfolio Base Grade Information', [
        f'A {pos(f"{label} Portfolio")} will be awarded if {blue("ALL")} the requirements as set out in the {blue("Minimum Requirements Table")} below are met',
        f'A {pos(f"{label} Portfolio")} will result in a {blue("Portfolio Base Grade")} of {bold(grading.grade_bands[grade_band])}',
    ])
    # Free Spin hover only above the lowest passing grade (band 1) - Fail is a separate tab
    show_tip = portfolio.freespin.enabled and grade_band > 1
    title('✅', f'{label} Portfolio — Minimum Requirements Table', tip=TIP_FREESPIN_REQUIREMENTS if show_tip else None)
    rows = []
    for name, rubric in assessments.items():
        min_result = min(grade for grade, band in rubric.base_eligibility.items() if band >= grade_band)
        if min_result > 0:
            rows.append([bold(name), e(rubric.display_name), e(result_label(grading, rubric, min_result))])
    table(['Assessment', 'Display Name', 'Assessment Result'], rows, centre=[2])

    # ── Bonus marks ──
    sw, bm = blue('summed weight'), blue('Bonus Marks')
    if grade_band in grading.bonus_thresholds:
        threshold, jump, max_non_jump = grading.bonus_thresholds[grade_band], grading.grade_jumps[grade_band], grading.max_non_jump_bonus[grade_band]
        items: list = [
            f'Weightings will be allocated as per the {blue("Bonus Weights Table")} below',
            f'These weightings will be summed to determine a {sw}',
            f'{bold("Bonus Threshold:")} The {sw} must {bold(f"exceed {threshold}")} to earn a grade jump of {pos(f"+{jump}")} marks',
            (f'Mapping of {sw} to {bm}', [
                f'A {sw} ≤ {e(threshold)} is scaled linearly such that a {sw} of 0 maps to 0 {bm} and a {sw} of {e(threshold)} maps to {e(max_non_jump)} {bm}',
                f'A {sw} &gt; {e(threshold)} is scaled using the same linear scale, where a {sw} of {e(threshold + 1)} maps to {e(jump)} {bm}',
            ]),
        ]
    else:
        items = [f'Marks will be allocated as per the {blue("Bonus Weights Table")} below',
                 f'These marks will be summed to determine a {blue("raw Bonus mark")}']
    items.append(f'Bonus Marks will be capped/restricted to the range [{e(grading.min_bonus_marks)}, {e(grading.max_bonus_marks)}]')
    ui.element('div').classes('h-2')
    bullet_section('📊', 'Portfolio Bonus Marks Information', items)

    # Only assessments where at least one result earns/loses bonus points at this grade band
    has_bonus = {name: rubric for name, rubric in assessments.items() if any(v != 0 for v in rubric.bonus_weights.get(grade_band, {}).values())}
    title('💰', f'Bonus Weights Table ({label} Portfolio) — Points earnt per Assessment Result')
    if not has_bonus:
        show_html(f'<div class="muted">No assessments earn bonus points for a {e(label)} Portfolio</div>')
        return
    results = sorted({r for rubric in has_bonus.values() for r in rubric.bonus_weights.get(grade_band, {})})
    labels = column_labels(grading)
    rows = [[bold(name), e(rubric.display_name), *[bonus_points(rubric.bonus_weights[grade_band].get(r, 0)) for r in results]]
            for name, rubric in has_bonus.items()]
    table(['Assessment', 'Display Name'] + [labels[r] for r in results], rows, centre=range(2, 2 + len(results)), group=(2, 'Assessment Result'))


def fail_tab(portfolio: PortfolioConfig) -> None:
    grading, assessments = portfolio.grading, portfolio.assessments
    heading(f'Fail ({grading.portfolio_grade_labels[0]}) Portfolio Configuration', '#b91c1c')
    bullet_section('❌', 'Fail Portfolio Base Mark Calculation Rules', [
        f'A Portfolio {neg("FAIL")} occurs when not {pos("ALL")} mandatory assessments are passed',
        (f'The {blue("Portfolio Base Mark")} will be calculated as per the following rules', [
            f'Marks will be allocated as per the {neg("Fail Portfolio Base Grade Table")} below',
            f'These marks will be summed to determine a {neg("raw Fail mark")}',
            (f'The {blue("Portfolio Base Mark")} will be set to the {blue("highest")} value in the {blue("Fail Mark Bands")} list that does '
             f'{neg("NOT exceed")} the {neg("raw Fail mark")}', [f'Fail Mark Bands: {bold(", ".join(str(b) for b in grading.fail_mark_bands))}']),
        ]),
    ])
    title('❌', 'Fail Portfolio Base Grade Table — Marks earnt per Assessment Result')
    results = sorted({r for rubric in assessments.values() for r in rubric.fail_points})
    labels = column_labels(grading)
    rows = [[bold(name), e(rubric.display_name), *[e(rubric.fail_points.get(r, '')) for r in results]] for name, rubric in assessments.items()]
    table(['Assessment', 'Display Name'] + [labels[r] for r in results], rows, centre=range(2, 2 + len(results)), group=(2, 'Assessment Result'))


def special_cases_tab(portfolio: PortfolioConfig) -> None:
    grading, assessments = portfolio.grading, portfolio.assessments
    heading('Special Cases Configuration', '#0e7490', tip=TIP_SPECIAL_CASES)
    for case_name, values in grading.special_cases.items():
        with ui.card().classes('w-full'):
            title('🏷', f'Special Case: {case_name}')
            with ui.row().classes('w-full gap-8 items-start'):
                with ui.column().classes('gap-1'):
                    show_html('<div class="b">✅ Required Assessment Grades to achieve this Special Case</div>')
                    rows = []
                    for name, rubric in assessments.items():
                        grade = rubric.special_cases[case_name]
                        rows.append([bold(name), e(rubric.display_name), (neg if grade == 0 else pos)(result_label(grading, rubric, grade))])
                    table(['Assessment Name', 'Display Name', 'Required Grade'], rows, centre=[2])
                with ui.column().classes('gap-1'):
                    show_html('<div class="b">💯 Allocated Portfolio Grades</div>')
                    base = values['base']
                    base_label = f' ({grading.portfolio_grade_labels[grading.grade_bands.index(base)]})' if base in grading.grade_bands else ''
                    table(['', 'Portfolio Assessment', 'Allocated Marks'],
                          [['📊', 'Portfolio Base Mark', e(f'{base}{base_label}')], ['💰', 'Portfolio Bonus Marks', e(values['bonus'])]],
                          icon_col=True, centre=[2])


# ── Page layout ─────────────────────────────────────────────────────────────────────────
def header_bar(config_file: pathlib.Path, subtitle: str) -> None:
    """
    Construct the fixed HTML header bar at the top of the window containing the Swinburne logo, then a header block with a title/subtitle, a block containing
    the configuration file filename, and a Quit button

    :param config_file: ``pathlib.Path`` object to the configuration file being loaded
    :param subtitle: ``str`` object containing the subtitle to display
    """
    with ui.header().classes('bg-white text-black items-center no-wrap px-4 py-2').style(f'border-bottom: 3px solid {SWINBURNE_RED}'):
        if LOGO_PATH.is_file():
            ui.image(LOGO_PATH).props('fit=contain no-spinner').classes('h-16 w-32 shrink-0')    # Logo is twice as wide as it is high
        with ui.column().classes('gap-0'):
            ui.label(APP_TITLE).classes('text-h5 leading-tight')
            ui.label(subtitle).classes('text-grey-7')
        with ui.grid(columns='auto auto').classes('gap-x-3 gap-y-0 ml-8 text-body2'):
            ui.label('Filename:').classes('font-bold text-grey-8')
            ui.label(config_file.name)
        ui.space()
        ui.button('Quit', icon='close', on_click=app.shutdown).props('color=negative unelevated')


def build_viewer(portfolio: PortfolioConfig) -> None:
    """
    Build a HTML tabbed display with the contents of the provided Portfolio configuration

    Tab headers contain an icon and label, with contents built separately

    :param portfolio: Pydantic ``PortfolioConfig`` Model containing all the configuration from the TOML configuration file
    """
    grading = portfolio.grading
    tabs_spec: list[tuple[str, str, Callable[[], None]]] = [
        ('Overview', 'summarize', lambda: overview_tab(portfolio)),
        ('Canvas', 'language', lambda: canvas_tab(portfolio)),
        *[(f'{grading.portfolio_grade_labels[band]} Portfolio', 'grade', lambda band=band: grade_tab(portfolio, band))
          for band in reversed(range(1, len(grading.grade_bands)))],
        ('Fail Portfolio', 'cancel', lambda: fail_tab(portfolio)),
        *([('Special Cases', 'auto_awesome', lambda: special_cases_tab(portfolio))] if grading.special_cases is not None else []),
    ]
    with ui.tabs().props('align=left inline-label no-caps active-color=negative indicator-color=negative').classes('w-full text-grey-8') as tabs:
        tab_items = [ui.tab(label, icon=icon) for label, icon, _ in tabs_spec]
    ui.separator()
    with ui.tab_panels(tabs, value=tab_items[0]).props('animated=false').classes('w-full'):
        for tab, (_, _, build) in zip(tab_items, tabs_spec):
            with ui.tab_panel(tab).classes('gap-2'):
                build()


def build_error(config_file: pathlib.Path, error: Exception) -> None:
    """
    Build a HTML display to show any errors in parsing the Portfolio configuration file to the user

    :param config_file: ``pathlib.Path`` object to the configuration file being loaded
    :param error: Python ``Exception`` from parsing the configuration file
    """
    with ui.card().classes('w-full max-w-4xl mx-auto mt-6 gap-3'):
        with ui.row().classes('items-center gap-3'):
            ui.icon('error', size='2.5rem', color='negative')
            ui.label('Portfolio configuration is not valid').classes('text-h6 text-negative')
        ui.label(f'{config_file.name} could not be loaded. Correct the errors below and run the program again.')
        ui.code(str(error), language='text').classes('w-full')


# ── Entry point ─────────────────────────────────────────────────────────────────────────
def main():
    """The main application called on the installed script"""
    args = PortfolioCalcArgParser(description=__doc__,
                                  arglist=['Portfolio configuration:portfolio_config', 'Extra functionality:help', 'Extra functionality:version']).parse_args()
    config_file: pathlib.Path = args.portfolio_config

    # Load and validate once at startup - the page is rebuilt from the result on reload
    try:
        portfolio: PortfolioConfig | None = PortfolioConfig.from_file(config_file)
        error: Exception | None = None
    except Exception as ex:
        portfolio, error = None, ex

    @ui.page('/')
    def index() -> None:
        ui.add_css(CSS)
        header_bar(config_file, f'{portfolio.unit.code} — {portfolio.unit.name}' if portfolio else APP_SUBTITLE)
        if portfolio is not None:
            build_viewer(portfolio)
        else:
            build_error(config_file, error)

    # Application icon (title bar and taskbar) - see explorer.py
    icon_files = [ICON_ICO, ICON_PNG] if sys.platform == 'win32' else [ICON_PNG, ICON_ICO]
    icon = next((f for f in icon_files if f.is_file()), None)
    if icon is not None:
        app.native.start_args['icon'] = str(icon)

    ui.run(title=APP_TITLE, favicon=icon, native=True, window_size=(WINDOW_WIDTH, WINDOW_HEIGHT), reload=False, show_welcome_message=False)
