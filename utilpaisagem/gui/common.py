from threading import Event
from numbers import Number
# format_status
import locale
from datetime import datetime
from babel.dates import LOCALTZ, format_datetime
from babel.core import UnknownLocaleError
from babel.numbers import parse_decimal, parse_number
# Settings
import configparser, ast, appdirs
from pathlib import Path
from enum import Enum
from tkinter import font
from utilpaisagem.scenery.common import DOWNLOAD_RES, MAX_RES, MIN_RES

# GUI defaults
PADDING = 6

# Text formatting
LOCALE = locale.getlocale()[0] or 'en_US'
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
        return float(parse_decimal(text, locale=LOCALE))

def validate_int(text:str):
    """
    Validates an integer number and returns it as an integer.
    Raises error if not possible both using int() and using babel.numbers.parse_number().

    Arguments:
        text(str): text to validate and convert
    """
    try:
        return int(text)
    except ValueError:
        return parse_number(text, locale=LOCALE)

# App-wide events

QUIT = Event()

# Map tiles

class TileColors:
        great_tile = 'hotpink4'
        degree_tile = 'hotpink2'
        good = 'green2'
        failed = 'yellow2'
        old = 'slategray3'
        selected = 'darkturquoise'

# Preferences

class _Sections(Enum):
    DEFAULT = 'DEFAULT'
    PATH = 'PATH'
    DOWNLOAD = 'DOWNLOAD'
    RANGE = 'RANGE'
    CONNECTION = 'CONNECTION'
    TILE_MANAGEMENT = 'TILE_MANAGEMENT'
    INTERFACE = 'INTERFACE'

class Settings(object):
    """
    Settings parsing and storage singleton. The settings file is saved at the user's config folder
    ("~/.config/utilpaisagem/utilpaisagem.ini" on Linux) and only one `configparser` instance is
    shared app-wide.

    *ATTENTION:* changes must be saved in order to be restored in the next session!

    Attributes and default values, if any:
        fgdata_folder:str = str(Path.home() / '.fgdata')
        orthophotos_folder:str = str(Path('%(fgdata_folder)s') / 'utilpaisagem' / 'Orthophotos')
        tile_threads:int = 4
        image_threads:int = 4
        radius:int = 50
        download_res:int = DOWNLOAD_RES
        image_format:str = 'smart'
        download_ocean:bool = False
        force_single_tile = True
        distances = {
            8: DOWNLOAD_RES + 2,
            20: DOWNLOAD_RES + 1,
            40100: DOWNLOAD_RES,
        }
        host:str = 'localhost'
        port:int = 5999
        following_interval:int = 10000
        connection_timeout:float = 1.0
        renewal_age:int = 365
        deletion_age:int = 90
        max_disk_usage:int = 5 GB
        auto_clean:bool = True
        detail_degree:Number = 30
        detail_tile:Number = 3
        detail_zero:Number = 0
        zoom_selected:bool = True
        download_translations:bool = True
    """
    _file:Path
    _settings:configparser.ConfigParser
    fgdata_folder:str = str(Path.home() / '.fgdata' / 'fgdata_2024_1')
    orthophotos_folder:str = str(Path('%(fgdata_folder)s') / 'utilpais agem' / 'Orthophotos')
    image_service:str = 'ArcGIS'
    tile_threads:int = 4
    image_threads:int = 4
    radius:int = 50
    download_res:int = DOWNLOAD_RES
    image_format:str = 'smart'
    download_ocean = False
    force_single_tile = True
    distances = {
        8: DOWNLOAD_RES + 2,
        20: DOWNLOAD_RES + 1,
        40100: DOWNLOAD_RES,
    }
    host:str = 'localhost'
    port:int = 5999
    following_interval:int = 10000
    connection_timeout:float = 1.0
    renewal_age:int = 365
    deletion_age:int = 90
    max_disk_usage:int = 5 * 1024 ** 3 # 5 GB
    auto_clean:bool = True
    detail_degree:Number = 30
    detail_tile:Number = 3
    detail_zero:Number = 0
    zoom_selected:bool = True
    download_translations:bool = True
        
    _key_section = {
        'fgdata_folder': _Sections.PATH.value,
        'orthophotos_folder': _Sections.PATH.value,
        'image_service': _Sections.DOWNLOAD.value,
        'tile_threads': _Sections.DOWNLOAD.value,
        'image_threads': _Sections.DOWNLOAD.value,
        'download_res': _Sections.DOWNLOAD.value,
        'image_format': _Sections.DOWNLOAD.value,
        'download_ocean': _Sections.DOWNLOAD.value,
        'force_single_tile': _Sections.DOWNLOAD.value,
        'radius': _Sections.RANGE.value,
        'distances': _Sections.RANGE.value,
        'host': _Sections.CONNECTION.value,
        'port': _Sections.CONNECTION.value,
        'following_interval': _Sections.CONNECTION.value,
        'connection_timeout': _Sections.CONNECTION.value,
        'renewal_age': _Sections.TILE_MANAGEMENT.value,
        'deletion_age': _Sections.TILE_MANAGEMENT.value,
        'max_disk_usage': _Sections.TILE_MANAGEMENT.value,
        'auto_clean': _Sections.TILE_MANAGEMENT.value,
        'detail_degree': _Sections.INTERFACE.value,
        'detail_tile': _Sections.INTERFACE.value,
        'zoom_selected': _Sections.INTERFACE.value,
        'download_translations': _Sections.INTERFACE.value,
    }

    def __getattribute__(self, name):
        if name in __class__._key_section:
            try:
                value = __class__._settings[__class__._key_section[name]][name]
                if not isinstance(__class__.__dict__[name], str):
                    return ast.literal_eval(value)
                return value
            except KeyError:
                pass
        return super().__getattribute__(name)

    def __setattr__(self, name, value):
        if name in __class__._key_section:
            __class__._settings[__class__._key_section[name]][name] = str(value)
        else:
            super().__setattr__(name, value)
    
    def __delattr__(self, name):
        if name in self._key_section:
            pass
        else:
            super().__delattr__(name)
    
    def __init__(self):
        # Static values
        self.detail_zero = 0

        # Everything else
        self.__class__._file = Path(appdirs.user_config_dir(appname='utilpaisagem')) / 'utilpaisagem.ini'
        if not hasattr(self.__class__, '_settings'):
            create = not self.__class__._file.exists()
            self.__class__._settings = configparser.ConfigParser()
            # if create: # set default values
            for section in _Sections:
                if section.value != 'DEFAULT':
                    self.__class__._settings.add_section(section.value)
            for k, v in self.__class__.__dict__.items():
                try:
                    self.__class__._settings[self.__class__._key_section[k]][k] = str(v)
                except KeyError:
                    pass
            if create:
                if not self.__class__._file.parent.exists():
                    self.__class__._file.parent.mkdir(parents=True)
                with open(self.__class__._file, 'w') as file:
                    self.__class__._settings.write(file)
            else: # read exiting file (possibly with new values)
                self.__class__._settings.read(self.__class__._file)

    @classmethod
    def reload(cls):
        cls._settings.read(cls._file)

    @classmethod
    def save(cls):
        with open(cls._file, 'w') as file:
            cls._settings.write(file)
