from pathlib import Path
from string import Template
from utilpaisagem import app_info

class File(object):
    app_name:str
    rc_suffix:str
    destination:Path

    def __init__(self, app_name:str, rc_suffix:str, destination:Path):
        self.app_name, self.rc_suffix, self.destination = \
            app_name, rc_suffix, destination

    def info(self):
        return {
            'app_name': self.app_name,
            'rc_suffix': self.rc_suffix if app_info.RC else '',
            'app_version': app_info.string_version(),
        }

files = {
    'extractmessages': File('Útil paisagem', ' release candidate', Path('scripts')).info(),
    'utilpaisagem.nsi': File('Util paisagem', ' release candidate', Path()).info(),
    'create_rc_appimage.sh': File('Útil paisagem', '_release_candidate', Path('scripts')).info(),
}

for file, info in files.items():
    with open(Path('dist_templates') / file, 'r') as template_file:
        template = Template(template_file.read())
        contents = template.safe_substitute(info)
    with open(Path(dest) / file, 'w') as destination:
        destination.write(contents)

print('Change AppImage/usr/share/metainfo to reflect Changelog.md.')
