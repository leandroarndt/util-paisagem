from pathlib import Path
from string import Template
from utilpaisagem import app_info

info = {
    'app_version': app_info.string_version(),
}
if app_info.RC:
    info['app_name'] = 'Útil paisagem release candidate'
else:
    info['app_name'] = 'Útil paisagem'

files = {
    'extractmessages': 'scripts',
    'utilpaisagem.nsi': '.',
}

for file, dest in files.items():
    with open(Path('dist_templates') / file, 'r') as template_file:
        template = Template(template_file.read())
        contents = template.safe_substitute(info)
    with open(Path(dest) / file, 'w') as destination:
        destination.write(contents)

print('Change AppImage/usr/share/metainfo to reflect Changelog.md.')
