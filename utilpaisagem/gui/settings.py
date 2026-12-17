import configparser, ast, appdirs
from pathlib import Path
from enum import Enum
from utilpaisagem.gui.common import CODESET
from utilpaisagem.scenery.common import DOWNLOAD_RES, MAX_RES, MIN_RES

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
        auto_clean:bool = False
        detail_degree:Number = 30
        detail_tile:Number = 3
        detail_zero:Number = 0
        zoom_selected:bool = True
        fill_tiles:bool = True
        download_translations:bool = True
    """
    _file:Path
    _settings:configparser.ConfigParser
    _failed:bool
    fgdata_folder:str = str(Path.home() / '.fgdata' / 'fgdata_2024_1')
    orthophotos_folder:str = str(Path('%(fgdata_folder)s') / 'utilpaisagem' / 'Orthophotos')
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
    auto_clean:bool = False
    detail_degree:Number = 30
    detail_tile:Number = 3
    detail_zero:Number = 0
    zoom_selected:bool = True
    fill_tiles:bool = True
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
        'fill_tiles': _Sections.INTERFACE.value,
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
        self._load()

    @classmethod
    def _load(cls):
        cls._file = Path(appdirs.user_config_dir(appname='utilpaisagem')) / 'utilpaisagem.ini'
        if not hasattr(cls, '_failed'):
            cls._failed = False
        if not hasattr(cls, '_settings'):
            create = not cls._file.exists()
            cls._settings = configparser.ConfigParser()
            # if create: # set default values
            for section in _Sections:
                if section.value != 'DEFAULT':
                    cls._settings.add_section(section.value)
            for k, v in cls.__dict__.items():
                try:
                    cls._settings[cls._key_section[k]][k] = str(v)
                except KeyError:
                    pass
            if create:
                if not cls._file.parent.exists():
                    cls._file.parent.mkdir(parents=True)
                with open(cls._file, 'w') as file:
                    cls._settings.write(file)
            else: # read exiting file (possibly with new values)
                try:
                    cls._settings.read(cls._file)
                except UnicodeDecodeError:
                    try:
                        cls._settings.read(cls._file, encoding=CODESET)
                    except UnicodeDecodeError:
                        cls._failed = True

    @classmethod
    def has_failed(cls):
        return cls._failed

    @classmethod
    def reload(cls):
        cls._settings.read(cls._file)

    @classmethod
    def save(cls):
        with open(cls._file, 'w') as file:
            cls._settings.write(file)
