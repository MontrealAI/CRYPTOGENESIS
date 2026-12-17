"""Disposable test of the package's graphical entry, ordinary HOME and xdg-open.
Usage: python -I -B launcher_check.py <extraction-root-or-/> <chromium>
The GIO HTTP handler passes the launch to a fresh headless Chromium context.
This exercises desktop dispatch, not human interaction or desktop certification.
"""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

APP = 'sovereign-node-test-mirror'
PROFILE = '.' + APP
HANDLER = 'node-fixture-browser.desktop'
SCOPE = 'isolated GIO desktop entry and xdg-open, test HTTP handler, headless Chromium'
phase = 'setup'


def prepare(root, home):
    applications = home/'.local/share/applications'
    applications.mkdir(parents=True)
    (home/'.config').mkdir()
    (home/'runtime').mkdir()
    (home/'.config/mimeapps.list').write_text(
        f'[Default Applications]\nx-scheme-handler/http={HANDLER};\n')
    # Send the fragment in memory through a private FIFO. Never persist a URL.
    (home/'handoff.py').write_text("""import sys
from pathlib import Path
with (Path.home()/'handoff').open('wb') as client:
    client.write(sys.argv[1].encode('ascii'))
""")
    (applications/HANDLER).write_text(f"""[Desktop Entry]
Type=Application
Name=NODE fixture browser
Exec=/usr/bin/python3 -I -B "{home}/handoff.py" %u
Terminal=false
MimeType=x-scheme-handler/http;
""")
    entry = root/'usr/share/applications'/(APP+'.desktop')
    text = entry.read_text()
    original = f'Exec=/opt/{APP}/run'
    assert text.splitlines().count(original)==1 and 'Terminal=false' in text.splitlines()
    if root != Path('/'):
        # Extracted files only. Leave installed launchers untouched.
        assert re.fullmatch(r'[/a-zA-Z0-9_.~-]+',str(root))
        entry = applications/entry.name
        entry.write_text(text.replace(original,f'Exec={root}/opt/{APP}/run'))
    env = dict(HOME=str(home),LANG='C.UTF-8',PATH='/usr/bin:/bin',TMPDIR=str(home),
               XDG_CURRENT_DESKTOP='GNOME',XDG_RUNTIME_DIR=str(home/'runtime'))
    subprocess.run(['update-desktop-database',applications],env=env,check=True,timeout=10)
    answer = subprocess.check_output(['gio','mime','x-scheme-handler/http'],text=True,
                                     env=env,timeout=10)
    assert answer.splitlines()[0].endswith(HANDLER)
    return entry,env


def await_shutdown(profile,port):
    end = time.monotonic()+15
    fd = os.open(profile, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        while True:
            try:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                assert time.monotonic()<end
                time.sleep(.05)
        with socket.socket() as probe:
            assert probe.connect_ex(('127.0.0.1',port))!=0
    finally:
        os.close(fd)


def exercise(root,home,chrome):
    global phase
    entry,env = prepare(root,home)
    profile = home/PROFILE
    assert not profile.exists()
    try:
        with socket.socket(socket.AF_UNIX) as probe:
            probe.bind(str(home/'probe'))
        dbus=['dbus-run-session','--']
    except PermissionError:
        # Some managed builders have no Unix socket facility at all.
        # Keep desktop lookup inside the disposable HOME without a session bus.
        dbus=[]
        env['DBUS_SESSION_BUS_ADDRESS']='unix:path='+str(home/'absent-bus')
    os.mkfifo(home/'handoff',0o600)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=str(chrome),headless=True,env=env)
        try:
            for attempt,language in enumerate(('en','fr','en')):
                # Keep system locale English. Persisted choices must override it.
                phase='desktop dispatch'
                context=browser.new_context(locale='en-CA',service_workers='block',
                                            viewport={'width':320,'height':800})
                start=time.monotonic()
                session=subprocess.Popen(dbus+['/usr/bin/python3','-I','-B','-c',
                    "import subprocess,sys;subprocess.run(['gio','launch',sys.argv[1]],check=True);sys.stdin.read()",
                    entry],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                    cwd=home,env=env,start_new_session=True)
                try:
                    fd=os.open(home/'handoff',os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
                    try:
                        if not select.select([fd],[],[],30)[0]:
                            raise TimeoutError()
                        launch=os.read(fd,256).decode('ascii')
                    finally:
                        os.close(fd)
                    matched=re.fullmatch(r'(http://127\.0\.0\.1:(\d{1,5}))/#[a-zA-Z0-9_-]{43}',launch)
                    assert matched and 0<int(matched[2])<65536
                    origin=matched[1]
                    port=int(matched[2])
                    assert (profile/'settings.sqlite').is_file()
                    phase='browser'
                    blocked=[]
                    def local(route):
                        if route.request.url.startswith(origin+'/'):
                            return route.continue_()
                        blocked.append(True)
                        route.abort()
                    context.route('**/*',local)
                    page=context.new_page()
                    page.set_default_timeout(130000)
                    page.goto(launch)
                    page.locator('#verified[data-state="idle"]').wait_for()
                    assert page.url==origin+'/'
                    assert page.locator('html').get_attribute('lang').split('-')[0]==language
                    assert page.locator('#sharing').get_attribute('data-sharing')=='off'
                    verify=page.locator('#verify')
                    assert verify.inner_text() in ('Verify history','Vérifier l’historique')
                    assert page.locator('#result').is_hidden()
                    opened=time.monotonic()
                    result=dict(launch=attempt+1,language=language,open_s=round(opened-start,3))
                    if attempt<2:
                        phase='verify'
                        if attempt:
                            verify.press('Enter')
                        else:
                            verify.click()
                        page.locator('#result').wait_for()
                        done=time.monotonic()
                        assert page.locator('#block').text_content()=='7'
                        assert page.locator('#verified').get_attribute('data-state')=='ready'
                        assert page.locator('#sharing').get_attribute('data-sharing')=='off'
                        assert not (profile/'proofs').exists()
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                        result.update(action='Enter' if attempt else 'click',action_s=round(done-opened,3),
                                      launch_to_verified_s=round(done-start,3),within_60s=done-opened<=60)
                        phase='language'
                        switch=page.locator('#en' if attempt else '#fr')
                        switch.click()
                        page.locator('#quit:enabled').wait_for()
                    phase='quit'
                    page.locator('#quit').click()
                    await_shutdown(profile,port)
                    assert not blocked
                    print(json.dumps(dict(scope=SCOPE,chromium=browser.version,
                                          private_dbus=bool(dbus),installed=root==Path('/'),quit=True,**result)),flush=True)
                finally:
                    session.stdin.close()
                    try:
                        session.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        with contextlib.suppress(ProcessLookupError):
                            os.killpg(session.pid,signal.SIGTERM)
                        session.wait(timeout=5)
                    context.close()
        finally:
            browser.close()


if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and os.getuid()!=0):
        raise SystemExit('Run under an unprivileged account with python -I -B')
    os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='gui-') as tmp:
            exercise(Path(sys.argv[1]).resolve(),Path(tmp).resolve(),Path(sys.argv[2]).resolve())
    except Exception as exc:
        import traceback; print([(Path(x.filename).name, x.lineno) for x in traceback.extract_tb(exc.__traceback__)],getattr(exc,"errno",None))
        # Browser and desktop errors may contain launch capabilities.
        raise SystemExit(f'Launcher check failed during {phase} ({type(exc).__name__})') from None
