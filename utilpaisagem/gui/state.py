import configparser, ast, appdirs, os
from pathlib import Path
from enum import Enum
from utilpaisagem.scenery.common import DOWNLOAD_RES, MAX_RES, MIN_RES

class _Sections(Enum):
    DEFAULT = 'DEFAULT'
    PATHS = 'PATHS'
    BEHAVIOR = 'BEHAVIOR'
    UI = 'UI'

class State(object):
    """
    Application state parsing and storage singleton. The state file is saved at the user's config folder
    ("~/.config/utilpaisagem/state.ini" on Linux) and only one `configparser` instance is
    shared app-wide.

    *ATTENTION:* changes must be saved in order to be restored in the next session!

    Attributes and default values, if any:
        center_aircraft:bool = True
    """
    _file:Path
    _state:configparser.ConfigParser
    center_aircraft:bool = True
    last_route_dir:Path = os.path.expanduser('~')
    window_width:int = 1200
    window_height:int = 650
    map_lat:float = 0.0
    map_lon:float = 0.0
    map_zoom:int = 0
        
    _key_section = {
        'center_aircraft': _Sections.BEHAVIOR.value,
        'last_route_dir': _Sections.PATHS.value,
        'window_width': _Sections.UI.value,
        'window_height': _Sections.UI.value,
        'map_lat': _Sections.UI.value,
        'map_lon': _Sections.UI.value,
        'map_zoom': _Sections.UI.value,
    }

    def __getattribute__(self, name):
        if name in __class__._key_section:
            try:
                value = __class__._state[__class__._key_section[name]][name]
                if not isinstance(__class__.__dict__[name], str):
                    return ast.literal_eval(value)
                return value
            except KeyError:
                pass
        return super().__getattribute__(name)

    def __setattr__(self, name, value):
        if name in __class__._key_section:
            __class__._state[__class__._key_section[name]][name] = str(value)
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
        self.__class__._file = Path(appdirs.user_config_dir(appname='utilpaisagem')) / 'state.ini'
        if not hasattr(self.__class__, '_state'):
            create = not self.__class__._file.exists()
            self.__class__._state = configparser.ConfigParser()
            for section in _Sections:
                if section.value != 'DEFAULT':
                    self.__class__._state.add_section(section.value)
            for k, v in self.__class__.__dict__.items():
                try:
                    self.__class__._state[self.__class__._key_section[k]][k] = str(v)
                except KeyError:
                    pass
            if create:
                if not self.__class__._file.parent.exists():
                    self.__class__._file.parent.mkdir(parents=True)
                with open(self.__class__._file, 'w') as file:
                    self.__class__._state.write(file)
            else: # read exiting file (possibly with new values)
                self.__class__._state.read(self.__class__._file)

    @classmethod
    def reload(cls):
        cls._state.read(cls._file)

    @classmethod
    def save(cls):
        with open(cls._file, 'w') as file:
            cls._state.write(file)
