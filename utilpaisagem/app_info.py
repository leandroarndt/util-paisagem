import appdirs
from pathlib import Path

VERSION = 1
SUBVERSION = 0
REVISION = 0
RC = -1

base_path = Path(__file__).parent.parent
resources_path = base_path / 'resources'
translations_path = Path(appdirs.user_data_dir('utilpaisagem')) / 'locale'
world_data_dir = Path(appdirs.user_data_dir('utilpaisagem')) / 'world_data'

def string_version():
    return f'{VERSION}.{SUBVERSION}.{REVISION}{"rc" + str(RC) if RC else ""}'
