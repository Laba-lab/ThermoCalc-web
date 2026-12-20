"""Program identity used in reports and exports."""

APP_NAME = "ThermoCalc"
APP_SUBTITLE = "Thermodynamic process calculator"
APP_VERSION = "2.3"
APP_AUTHOR = "Josip Labetic"
APP_YEAR = "2026"
APP_CREDITS = "Developed with the assistance of Perplexity AI"

# Single-line copyright notice used in About, diagrams and CSV files.
# \u00a9 is the copyright sign.
APP_COPYRIGHT = f"\u00a9 {APP_YEAR} {APP_AUTHOR}"

# Text printed at the bottom of every diagram image.
DIAGRAM_SIGNATURE = (
    f"{APP_NAME} v{APP_VERSION}  |  {APP_COPYRIGHT}  |  {APP_CREDITS}"
)
