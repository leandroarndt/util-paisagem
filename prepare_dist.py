import os, stat
from pathlib import Path
from string import Template
from utilpaisagem import app_info

class File(object):
    app_name:str
    rc_suffix:str
    destination:Path
    executable:bool

    def __init__(self, app_name:str, rc_suffix:str, destination:Path, executable:bool=False):
        self.app_name, self.rc_suffix, self.destination, self.executable = \
            app_name, rc_suffix, destination, executable

    def info(self):
        return {
            'app_name': self.app_name,
            'rc_suffix': self.rc_suffix if app_info.RC else '',
            'app_version': app_info.string_version(),
        }

files = {
    'extractmessages.sh': File('Útil paisagem', ' release candidate', Path('scripts'), executable=True),
    'extractmessages.bat': File('Útil paisagem', ' release candidate', Path('scripts'), executable=True),
    'utilpaisagem.nsi': File('Util paisagem', ' release candidate', Path()),
    'create_rc_appimage.sh': File('Útil paisagem', '_release_candidate', Path('scripts'), executable=True),
}

for file, info in files.items():
    with open(Path('dist_templates') / file, 'r') as template_file:
        template = Template(template_file.read())
        contents = template.safe_substitute(info.info())
    with open(info.destination / file, 'w') as destination:
        destination.write(contents)
    if info.executable:
        st = os.stat(info.destination / file)
        os.chmod(info.destination / file, st.st_mode | stat.S_IEXEC)

print('Change AppImage/usr/share/metainfo to reflect Changelog.md.')
