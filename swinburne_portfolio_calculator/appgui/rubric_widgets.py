"""
Code to generate common HTML combinations including section titles, tab headings and hover information icons
"""
# Import System Libraries
from enum import StrEnum

from nicegui import ui

# Import submodule HTML formatting functions
from .rubric_html import BulletItem, bullet_list_html, escape_html, show_html


class HeadingStyle(StrEnum):
    """Colour scheme of a tab heading. The value is the CSS class applied with ``cfg-heading`` (see ``assets/appgui.css``)"""
    DEFAULT = 'default'
    PASS = 'pass'
    FAIL = 'fail'
    SPECIAL = 'special'


def info_tooltip_icon(tip_html: str) -> None:
    """
    Add an (i) icon that displays the provided HTML in a tooltip when hovered

    :param tip_html: Tooltip content (safe HTML, see :mod:`.rubric_html`)
    """
    with ui.icon('info_outline', size='1.2rem', color='primary').classes('cfg-info'):
        with ui.tooltip().classes('cfg-tip').props('max-width="24rem"'):
            show_html(tip_html)


def _show_with_optional_tip(content_html: str, tip_html: str | None, gap: str) -> None:
    """
    Display HTML, followed on the same row by a hover (i) icon if a tip is provided

    :param content_html: HTML to display
    :param tip_html: Tooltip content (safe HTML), or ``None`` for no icon
    :param gap: Tailwind gap class between the content and the icon
    """
    if tip_html is None:
        show_html(content_html)
        return
    with ui.row().classes(f'items-center {gap} no-wrap'):
        show_html(content_html)
        info_tooltip_icon(tip_html)


def section_title(icon: str, text: str, tip_html: str | None = None) -> None:
    """
    Add a section title, optionally followed by a hover (i) icon

    :param icon: Emoji displayed before the title (not escaped)
    :param text: Title text (escaped)
    :param tip_html: Optional tooltip content (safe HTML)
    """
    _show_with_optional_tip(f'<div class="cfg-title">{icon} {escape_html(text)}</div>', tip_html, 'gap-1')


def tab_heading(text: str, style: HeadingStyle = HeadingStyle.DEFAULT, tip_html: str | None = None) -> None:
    """
    Add an underlined heading at the top of a tab, optionally followed by a hover (i) icon

    :param text: Heading text (escaped)
    :param style: Colour scheme of the heading text and underline
    :param tip_html: Optional tooltip content (safe HTML)
    """
    _show_with_optional_tip(f'<div class="cfg-heading {style}">{escape_html(text)}</div>', tip_html, 'gap-2')


def bullet_section(icon: str, text: str, items: list[BulletItem]) -> None:
    """
    Add a section title followed by a (possibly nested) bullet list

    :param icon: Emoji displayed before the title (not escaped)
    :param text: Title text (escaped)
    :param items: List items. Each item is HTML, or a tuple of (HTML, child items) for a nested list
    """
    section_title(icon, text)
    show_html(bullet_list_html(items))


def vertical_spacer() -> None:
    """Add a small vertical gap between sections"""
    ui.element('div').classes('h-2')
