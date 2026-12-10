"""Edit PowerPoint deck: replace text and fix typo.

This script loads `deck.pptx`, replaces all occurrences of the word
"Acme" with "Zenith" in titles and body text across all slides, fixes the
typo "Strategey" to "Strategy" on the third slide's title, and saves the
result as `deck_edited.pptx`.
"""

from pathlib import Path

from pptx import Presentation

def replace_text_in_shape(shape, old, new):
    """Replace text in a shape if it has a text frame."""
    if not shape.has_text_frame:
        return
    for paragraph in shape.text_frame.paragraphs:
        for run in paragraph.runs:
            if old in run.text:
                run.text = run.text.replace(old, new)

def main():
    src = Path(__file__).with_name("deck.pptx")
    dst = Path(__file__).with_name("deck_edited.pptx")

    prs = Presentation(src)

    # Global replacements
    for slide in prs.slides:
        for shape in slide.shapes:
            replace_text_in_shape(shape, "Acme", "Zenith")

    # Specific typo fix on third slide (index 2)
    if len(prs.slides) >= 3:
        third = prs.slides[2]
        for shape in third.shapes:
            # Usually titles are placeholders with is_placeholder and placeholder_format.type == TITLE
            if shape.is_placeholder and shape.placeholder_format.type == 1:  # TITLE placeholder type
                replace_text_in_shape(shape, "Strategey", "Strategy")
                break

    prs.save(dst)


if __name__ == "__main__":
    main()

