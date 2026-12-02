"""Build a reproducible VSIX and complete source archive with Python stdlib."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def archive(path, entries):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)


def build(destination):
    package = json.loads((ROOT/'package.json').read_text(encoding='utf-8'))
    version, name = package['version'], package['name']
    ns = 'http://schemas.microsoft.com/developer/vsx-schema/2011'
    ET.register_namespace('', ns)
    def sub(parent, tag, attributes=None, text=None):
        e = ET.SubElement(parent, '{'+ns+'}'+tag, attributes or {})
        e.text = text
        return e
    manifest = ET.Element('{'+ns+'}PackageManifest', {'Version': '2.0.0'})
    meta = sub(manifest, 'Metadata')
    sub(meta, 'Identity', {'Language': 'en-US', 'Id': name, 'Version': version, 'Publisher': package['publisher']})
    sub(meta, 'DisplayName', text=package['displayName'])
    sub(meta, 'Description', {'{http://www.w3.org/XML/1998/namespace}space': 'preserve'}, package['description'])
    sub(meta, 'Tags', text='dad,الضاد,Dad,__ext_dad')
    sub(meta, 'Categories', text=','.join(package['categories']))
    sub(meta, 'GalleryFlags', text='Public')
    props = sub(meta, 'Properties')
    for prop, value in {
        'Microsoft.VisualStudio.Code.Engine': package['engines']['vscode'],
        'Microsoft.VisualStudio.Code.ExtensionKind': 'workspace',
        'Microsoft.VisualStudio.Code.ExecutesCode': 'true',
        'Microsoft.VisualStudio.Services.GitHubFlavoredMarkdown': 'true',
        'Microsoft.VisualStudio.Services.Content.Pricing': 'Free',
    }.items():
        sub(props, 'Property', {'Id': prop, 'Value': value})
    sub(meta, 'License', text='extension/LICENSE.txt')
    sub(sub(manifest, 'Installation'), 'InstallationTarget', {'Id': 'Microsoft.VisualStudio.Code'})
    sub(manifest, 'Dependencies')
    assets = sub(manifest, 'Assets')
    for kind, filename in [('Microsoft.VisualStudio.Code.Manifest', 'package.json'),
                           ('Microsoft.VisualStudio.Services.Content.Details', 'README.md'),
                           ('Microsoft.VisualStudio.Services.Content.License', 'LICENSE.txt')]:
        sub(assets, 'Asset', {'Type': kind, 'Path': 'extension/'+filename, 'Addressable': 'true'})
    files = {}
    for folder, directories, names in os.walk(ROOT):
        directories[:] = [d for d in directories if d not in ('__pycache__', '.git', '.pytest_cache', 'work', 'dist')
                          and not (Path(folder) == ROOT/'tests' and (d.startswith('tmp') or d.startswith('runtime-')))]
        for filename in names:
            p = Path(folder)/filename
            if p.suffix not in ('.pyc', '.vsix', '.zip'):
                files[p.relative_to(ROOT).as_posix()] = p.read_bytes()
    types = ET.Element('Types', {'xmlns': 'http://schemas.openxmlformats.org/package/2006/content-types'})
    mime = {'.json': 'application/json', '.md': 'text/markdown', '.txt': 'text/plain',
            '.js': 'application/javascript', '.vsixmanifest': 'text/xml'}
    for suffix in sorted({Path(p).suffix for p in files} | {'.vsixmanifest'}):
        if suffix:
            ET.SubElement(types, 'Default', {'Extension': suffix, 'ContentType': mime.get(suffix, 'application/octet-stream')})
    entries = {'extension/'+p: data for p, data in files.items()}
    entries['extension.vsixmanifest'] = ET.tostring(manifest, encoding='utf-8', xml_declaration=True)
    entries['[Content_Types].xml'] = ET.tostring(types, encoding='utf-8', xml_declaration=True)
    destination.mkdir(parents=True, exist_ok=True)
    vsix = destination/f'{name}-{version}.vsix'
    source = destination/f'{name}-{version}-source.zip'
    archive(vsix, entries)
    archive(source, {f'{name}-{version}-source/'+p: data for p, data in files.items()})
    for p in (vsix, source):
        print(f'{p.name}  {hashlib.sha256(p.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    build(parser.parse_args().output.resolve())
