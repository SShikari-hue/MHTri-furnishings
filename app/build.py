#!/usr/bin/env python3
"""Builds the executable for the system and architecture it runs on (PyInstaller).

  python -m pip install pyinstaller
  python build.py      Windows ->  dist/MHTri-furnishings-windows-<arch>.exe
                       Linux   ->  dist/MHTri-furnishings-linux-<arch>.AppImage   (downloads appimagetool if missing)
                       macOS   ->  dist/MHTri-furnishings-macos-<arch>.zip        (not distributed, not tested)

PyInstaller does not cross-compile: run it on each system, or use the workflow
.github/workflows/build-app.yml, which does it for Windows and Linux, x86-64 and ARM64.
"""
import os, platform, shutil, stat, subprocess, sys, urllib.request

NAME = 'MHTri-furnishings'
ENTRY = 'furnishings_app.py'
TITLE = 'Tri Furnishings'
COMMENT = 'Monster Hunter Tri: next furnishing per Decor Center genre, new or duplicate'
DATA = [os.path.join('..', 'data', 'furnishings.json'), 'icon.png']   # files bundled next to the executable
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_URL = 'https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-%s.AppImage'


def arch():
    a = platform.machine().lower()
    return {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(a, a)


def tag():
    osn = {'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'linux')
    return '%s-%s-%s' % (NAME, osn, arch())


def pyinstaller(name, onefile):
    args = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--windowed', '--name', name,
            '--distpath', 'dist', '--workpath', os.path.join('build', name), '--specpath', 'build',
            '--icon', os.path.join(HERE, 'icon.ico')]
    if onefile:
        args.append('--onefile')
    for d in DATA:
        args += ['--add-data', '%s%s.' % (os.path.join(HERE, d), os.pathsep)]
    args.append(ENTRY)
    subprocess.check_call(args)


def appimagetool():
    """appimagetool from PATH, from $APPIMAGETOOL or downloaded into build/"""
    tool = os.environ.get('APPIMAGETOOL') or shutil.which('appimagetool')
    if tool:
        return tool
    m = {'x64': 'x86_64', 'arm64': 'aarch64'}[arch()]
    tool = os.path.join(HERE, 'build', 'appimagetool-%s.AppImage' % m)
    if not os.path.exists(tool):
        os.makedirs(os.path.dirname(tool), exist_ok=True)
        print('downloading', TOOL_URL % m)
        urllib.request.urlretrieve(TOOL_URL % m, tool)
        os.chmod(tool, os.stat(tool).st_mode | stat.S_IEXEC)
    return tool


def appimage(name):
    """PyInstaller one-folder build -> AppDir -> .AppImage"""
    pyinstaller(name, onefile=False)
    appdir = os.path.join('build', name + '.AppDir')
    shutil.rmtree(appdir, ignore_errors=True)
    shutil.copytree(os.path.join('dist', name), os.path.join(appdir, 'usr', 'bin', NAME))
    shutil.rmtree(os.path.join('dist', name))
    low = NAME.lower()
    shutil.copy('icon.png', os.path.join(appdir, low + '.png'))
    shutil.copy('icon.png', os.path.join(appdir, '.DirIcon'))
    with open(os.path.join(appdir, low + '.desktop'), 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=%s\nIcon=%s\n'
                'Categories=Game;Utility;\nTerminal=false\n' % (TITLE, COMMENT, NAME, low))
    run = os.path.join(appdir, 'AppRun')
    with open(run, 'w') as f:
        f.write('#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\n'
                'exec "$HERE/usr/bin/%s/%s" "$@"\n' % (NAME, name))
    os.chmod(run, 0o755)
    out = os.path.join('dist', name + '.AppImage')
    env = dict(os.environ, ARCH={'x64': 'x86_64', 'arm64': 'aarch64'}[arch()], APPIMAGE_EXTRACT_AND_RUN='1')
    subprocess.check_call([appimagetool(), '--no-appstream', appdir, out], env=env)
    return out


def main():
    os.chdir(HERE)
    name = tag()
    if sys.platform == 'darwin':          # zipped .app bundle
        pyinstaller(name, onefile=False)
        shutil.make_archive(os.path.join('dist', name), 'zip', 'dist', name + '.app')
    elif sys.platform == 'win32':
        pyinstaller(name, onefile=True)
    else:
        appimage(name)
    print('done:', os.path.join(HERE, 'dist'))


if __name__ == '__main__':
    main()
