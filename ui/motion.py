"""Markup for motion that CSS alone cannot build. Pure: no Streamlit, no network."""
from html import escape

_STRIP = "".join(f"{d}<br>" for d in range(10))


def reel(text) -> str:
    """A number whose digits roll up to their value, like a tote board changing.

    Each digit is a clipped strip of 0 to 9 resting on its own value, so with
    no animation at all it still shows the number. Signs, points, commas and
    currency marks stay where they are. A screen reader is given the plain
    number once; the strips are hidden from it. Text with no digit comes back
    escaped and unwrapped.
    """
    s = str(text)
    if not any(c.isdigit() for c in s):
        return escape(s)
    parts = [
        f'<span class="reel"><span style="transform:translateY(-{c}em)">{_STRIP}</span></span>'
        if c.isdigit() and c.isascii() else escape(c)
        for c in s
    ]
    return (f'<span class="rollnum"><span class="rn-sr">{escape(s)}</span>'
            f'<span class="rn-vis" aria-hidden="true">{"".join(parts)}</span></span>')
