# 007 - Soft, print-friendly colours
**Problem:** dark colours (dark mode, solid blue buttons) turn black on a photocopy.
**Changes (CSS in `templates/base.html` only, no new libraries):**
- Removed automatic dark mode. The site is always light.
- Soft pastel palette: pale blue buttons with dark-blue text, light grey borders, softer green and red for money in/out, light bar chart.
- Added print rules: white background, black text, buttons and forms hidden, cards with thin grey borders, so printed pages stay clear.
**No logic changed.** Tests re-run and passing.
