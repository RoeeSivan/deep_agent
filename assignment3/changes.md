# Changes made by hand

Slides are never edited by hand. This file lists manual changes to the generator between runs.

## 2026-12-24 - builder, after rendering the sample deck
- Inline code inside Hebrew broke across lines (`{"messages": [...]}`): it now uses non-breaking spaces and direction marks.
- The loop arrow in flow diagrams always returned to the first node: added `loop_to`.
- Removed theme shadows; tables now use the free height of the slide.
