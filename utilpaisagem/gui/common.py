from threading import Event
from numbers import Number
# format_status
import locale
from datetime import datetime
from babel.dates import LOCALTZ, format_datetime
from babel.core import UnknownLocaleError
from babel.numbers import parse_decimal, parse_number, NumberFormatError

# GUI defaults
PADDING = 6
HEADING_FONT = ('Helvetica', 14)

# Text formatting
LOCALE = locale.getlocale()[0] or 'en_US'
CODESET = locale.getlocale()[1] or 'UTF-8'
# Test locale
try:
    format_datetime(datetime.now(), format='short', locale=LOCALE)
except UnknownLocaleError:
    LOCALE = 'en_US'

def format_status(text:str, obj) -> str:
    return f'{format_datetime(datetime.now(), format='short', locale=LOCALE)} ({obj.__class__.__name__}): {text}'

# Input validation

def validate_float(text:str):
    """
    Validates a floating point number and returns it as a float.
    Raises error if not possible both using float() and using babel.numbers.parse_decimal().

    Arguments:
        text(str): text to validate and convert
    """
    try:
        return float(text)
    except ValueError:
        try:
            return float(parse_decimal(text, locale=LOCALE))
        except NumberFormatError:
            raise ValueError

def validate_int(text:str) -> int:
    """
    Validates an integer number and returns it as an integer.
    Raises error if not possible both using int() and using babel.numbers.parse_number().

    Arguments:
        text(str): text to validate and convert
    """
    try:
        return int(text)
    except ValueError:
        try:
            return parse_number(text, locale=LOCALE)
        except NumberFormatError:
            raise ValueError

# App-wide events

QUIT = Event()

# Map tiles

class TileColors:
        great_tile = 'hotpink4'
        degree_tile = 'hotpink2'
        good = 'green2'
        failed = 'yellow2'
        old = 'slategray3'
        protected_good = 'green4'
        protected_failed = 'darkgoldenrod1'
        protected_old = 'slategray4'
        selected = 'darkturquoise'
