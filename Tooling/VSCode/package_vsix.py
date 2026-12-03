"""Build an unsigned local VSIX using only Python's standard library.

No publish or install action. Deterministic archive paths, fixed timestamps.
"""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = ["package.json", "extension.js", "language-configuration.json",
         "syntaxes/noeql.tmLanguage.json", "README.md"]

def package(destination=None):
    p = json.loads((HERE / "package.json").read_text())
    assert not p.get("dependencies"), "package dependencies must be bundled"
    manifest = '''<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata><Identity Language="en-US" Id=%s Version=%s Publisher=%s />
<DisplayName>%s</DisplayName><Description xml:space="preserve">%s</Description>
<Categories>Programming Languages</Categories><Tags>noeql,database,lsp</Tags>
<Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value=%s /></Properties></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code" /></Installation>
<Dependencies /><Assets>
<Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" />
<Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true" />
<Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE" Addressable="true" />
</Assets></PackageManifest>''' % (quoteattr(p["name"]), quoteattr(p["version"]),
        quoteattr(p["publisher"]), escape(p["displayName"]), escape(p["description"]),
        quoteattr(p["engines"]["vscode"]))
    types = '''<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="json" ContentType="application/json"/>
<Default Extension="js" ContentType="application/javascript"/>
<Default Extension="md" ContentType="text/markdown"/>
<Default Extension="vsixmanifest" ContentType="text/xml"/>
<Override PartName="/extension/LICENSE" ContentType="text/plain"/>
</Types>'''
    target = Path(destination) if destination else HERE / ("noeql-" + p["version"] + ".vsix")
    files = {"extension.vsixmanifest": manifest.encode(), "[Content_Types].xml": types.encode()}
    for name in FILES:
        files["extension/" + name] = (HERE / name).read_bytes()
    files["extension/LICENSE"] = (ROOT / "LICENSE").read_bytes()
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as z:
        for name, contents in sorted(files.items()):
            info = ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, contents)
    print(target)
    return target

if __name__ == "__main__":
    package()
