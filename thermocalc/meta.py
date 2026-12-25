"""Program identity used in reports and exports."""

APP_NAME = "ThermoCalc"
APP_SUBTITLE = "Thermodynamic process calculator"
APP_VERSION = "2.4"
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


# Cycle calculator identity (ThermoCycleCalc v1.6)
CYCLE_APP_NAME = "ThermoCycles"
CYCLE_APP_SUBTITLE = "Thermodynamic cycles calculator"
CYCLE_APP_VERSION = "1.0"
CYCLE_DIAGRAM_SIGNATURE = (
    f"{CYCLE_APP_NAME} v{CYCLE_APP_VERSION}  |  {APP_COPYRIGHT}  |  {APP_CREDITS}"
)

# Rankine calculator identity
RANKINE_APP_NAME = "ThermoRankine"
RANKINE_APP_SUBTITLE = "Rankine cycle calculator for water and steam"
RANKINE_APP_VERSION = "1.0"
RANKINE_DIAGRAM_SIGNATURE = (
    f"{RANKINE_APP_NAME} v{RANKINE_APP_VERSION}  |  {APP_COPYRIGHT}  |  {APP_CREDITS}"
)
