"""
Helper functions to format and clean up strings into HTML fragments to add. Allows escaping configuration values and return safer HTML fragments that can be
passed to show_html() to display

Stylesheet classes are defined in: ``assets/appgui.css``
"""
# Import System Libraries
import html
from collections.abc import Iterable, Mapping

from nicegui import ui

# Import submodule text formatting function
from .text import text_presentation

BulletItem = str | tuple[str, list['BulletItem']]
"""A bullet list item: HTML, or a tuple of (HTML, child items) for a nested list"""


def escape_html(value: object) -> str:
    """
    Escape a value for HTML, forcing text (not emoji) presentation of symbols so they follow the CSS text colour

    :param value: Value to escape. Non-string values are converted with ``str()``
    :return: HTML-safe text
    """
    return html.escape(text_presentation(value))


def styled(css_class: str, value: object) -> str:
    """
    Wrap an escaped value in a ``<span>`` with the given CSS class

    :param css_class: CSS class(es) applied to the span
    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return f'<span class="{css_class}">{escape_html(value)}</span>'


def bold(value: object) -> str:
    """
    Style the provided object as bold

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('b', value)


def primary(value: object) -> str:
    """
    Style the provided object as blue (primary colour)

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('blue', value)


def positive(value: object) -> str:
    """
    Style the provided value as bold green for displaying a positive or passing value

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('pos', value)


def negative(value: object) -> str:
    """
    Style the provided value as bold green for displaying a negative or failing value

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('neg', value)


def muted(value: object) -> str:
    """
    Style the provided value as grey for displaying an empty or placeholder value

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('muted', value)


def tip_highlight(value: object) -> str:
    """
    Highlighted (yellow) text within a dark background hover tooltip

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('hl', value)


def tip_positive(value: object) -> str:
    """
    Highlighted (green) text within a dark background hover tooltip

    :param value: Value to display. It is escaped
    :return: HTML fragment
    """
    return styled('hl-pos', value)


def show_html(content: str) -> None:
    """
    Add an HTML element to the current NiceGUI context

    Don't need to sanitise the content as we are already escaping any troublesome strings

    :param content: HTML to display. Must already be safe (built with the helpers in this module)
    """
    ui.html(content, sanitize=False)


def bullet_list_html(items: Iterable[BulletItem]) -> str:
    """
    Build a bullet list from a potentially nested list of items

    :param items: List items. Each item is HTML, or a tuple of (HTML, child items) for a nested list
    :return: HTML ``<ul>`` fragment
    """
    parts = []
    for item in items:
        if isinstance(item, tuple):
            text, children = item
            parts.append(f'<li>{text}{bullet_list_html(children)}</li>')
        else:
            parts.append(f'<li>{item}</li>')
    return f'<ul class="cfg-list">{"".join(parts)}</ul>'


def info_tip_html(tip_html: str) -> str:
    """
    Build an inline (i) icon that displays the provided HTML in a tooltip when hovered or focused within the header of a table where ``ui.tooltip`` does not work

    :param tip_html: Tooltip content (safe HTML)
    :return: HTML fragment
    """
    print('aa')
    return ('<span class="cfg-th-tip" tabindex="0">'
            '<i class="q-icon notranslate material-icons text-primary" aria-hidden="true">info_outline</i>'
            f'<span class="cfg-tip cfg-th-tip-popup" role="tooltip">{tip_html}</span></span>')


def show_table(headers: list[str], rows: Iterable[list[str]], *, centre: Iterable[int] = (), icon_column: bool = False,
               group: tuple[int, str] | None = None, header_tips: Mapping[int, str] | None = None) -> None:
    """
    Add a formatted table to the current NiceGUI context

    :param headers: Column headers (plain text - they are escaped)
    :param rows: Table rows, each a list of HTML cells
    :param centre: Indexes of centred columns
    :param icon_column: If ``True``, the first column is a narrow icon column
    :param group: Optional (first column index, label) - adds a grouping header spanning from that column to the last column (used for
                  grade columns). Headers before the first grouped column span both header rows
    :param header_tips: Optional mapping of column index -> tooltip content (safe HTML). A hover (i) icon is added after the header text
    """
    centred = set(centre)
    tips = header_tips or {}

    def cell_class(column: int) -> str:
        """
        HTML class attribute for a cell

        :param column: Column index
        :return: ``class`` attribute (with leading space), or an empty string
        """
        if icon_column and column == 0:
            return ' class="icon"'
        return ' class="c"' if column in centred else ''

    def header_html(column: int, text: str) -> str:
        """
        Content of a header cell: the escaped header text, followed by an (i) tooltip icon if a tip is defined for the column

        :param column: Column index
        :param text: Header text (plain text)
        :return: HTML fragment
        """
        return escape_html(text) + (f' {info_tip_html(tips[column])}' if column in tips else '')

    if group is None:
        head = '<tr>' + ''.join(f'<th{cell_class(i)}>{header_html(i, h)}</th>' for i, h in enumerate(headers)) + '</tr>'
    else:
        first, label = group
        head = ('<tr>' + ''.join(f'<th rowspan="2">{header_html(i, h)}</th>' for i, h in enumerate(headers[:first])) +
                f'<th class="group" colspan="{len(headers) - first}">{escape_html(label)}</th></tr>' +
                '<tr>' + ''.join(f'<th{cell_class(i + first)}>{header_html(i + first, h)}</th>'
                                 for i, h in enumerate(headers[first:])) + '</tr>')
    body = ''.join('<tr>' + ''.join(f'<td{cell_class(i)}>{c}</td>' for i, c in enumerate(row)) + '</tr>' for row in rows)
    show_html(f'<table class="cfg-table"><thead>{head}</thead><tbody>{body}</tbody></table>')
