"""Reorder slides in a PowerPoint file.

The script loads ``deck.pptx`` from the current directory, moves the last slide
with the title "Q&A" to become the second slide, deletes the slide titled
"Appendix", and saves the resulting presentation as ``deck_reordered.pptx``.

It uses the ``python-pptx`` library which is available in the execution
environment.
"""

from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation


def find_slide_index_by_title(presentation: Presentation, title_text: str) -> int | None:
    """Return the index of the first slide whose title matches *title_text*.

    If a slide does not contain a title placeholder the function returns ``None``.
    """
    for idx, slide in enumerate(presentation.slides):
        # ``slide.shapes.title`` may be ``None`` if the slide lacks a title.
        if slide.shapes.title and slide.shapes.title.text == title_text:
            return idx
    return None


def main() -> None:
    src_path = Path("deck.pptx")
    if not src_path.is_file():
        sys.stderr.write(f"Source file {src_path} not found.\n")
        sys.exit(1)

    prs = Presentation(src_path)

    # Identify the required slides.
    qna_idx = find_slide_index_by_title(prs, "Q&A")
    appendix_idx = find_slide_index_by_title(prs, "Appendix")

    if qna_idx is None:
        sys.stderr.write("Slide titled 'Q&A' not found.\n")
        sys.exit(1)
    if appendix_idx is None:
        sys.stderr.write("Slide titled 'Appendix' not found.\n")
        sys.exit(1)

    # Remove the Appendix slide first.
    slides_elem = prs.slides._sldIdLst
    appendix_elem = slides_elem[appendix_idx]
    slides_elem.remove(appendix_elem)

    # Adjust Q&A index if it came after the removed slide.
    if appendix_idx < qna_idx:
        qna_idx -= 1

    # Move Q&A slide to position 1 (second slide).
    qna_elem = slides_elem[qna_idx]
    slides_elem.remove(qna_elem)
    slides_elem.insert(1, qna_elem)

    # Save the reordered presentation.
    out_path = Path("deck_reordered.pptx")
    prs.save(out_path)
    print(f"Reordered presentation saved to {out_path}")


if __name__ == "__main__":
    main()

