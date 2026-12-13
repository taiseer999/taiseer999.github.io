# -*- coding: utf-8 -*-
"""Entry point when the add-on is launched (Programs menu, RunScript, hotkey)."""
import os
import sys
import time
import zipfile

import xbmc
import xbmcgui

from resources.lib import common as C


def service_alive():
    win = xbmcgui.Window(C.HOME_WINDOW)
    beat = win.getProperty(C.PROP_ALIVE)
    try:
        return bool(beat) and (time.time() - int(beat)) < 6
    except ValueError:
        return False


def send(cmd):
    if not service_alive():
        xbmcgui.Dialog().ok(C.ADDON_NAME, C.T(30410))
        return
    xbmcgui.Window(C.HOME_WINDOW).setProperty(C.PROP_CMD, cmd)


def send_report():
    """The service hosts the page (a script's own threads die with it); we show the QR."""
    from resources.lib import report
    win = xbmcgui.Window(C.HOME_WINDOW)
    url, local = '', None
    if service_alive():
        win.clearProperty(C.PROP_REPORT_URL)
        win.setProperty(C.PROP_CMD, 'report_start')
        deadline = time.time() + 8
        while time.time() < deadline and not url:
            xbmc.sleep(200)
            url = win.getProperty(C.PROP_REPORT_URL)
        if url == 'ERROR':
            url = ''
    if not url:                                   # service missing: serve from this script
        local, url = report.start_server()
    if not url:
        xbmcgui.Dialog().ok(C.ADDON_NAME, C.T(30431))
        return
    try:
        report.show_qr_dialog(url)
    finally:
        if local:
            local.shutdown()
            local.server_close()
        else:
            win.setProperty(C.PROP_CMD, 'report_stop')


def main():
    action = (sys.argv[1] if len(sys.argv) > 1 else 'toggle').strip().lower()
    if action in ('toggle', 'start', 'stop'):
        send(action)
    elif action == 'test':
        from resources.lib import tools
        tools.run_test()
    elif action == 'vdin_test':
        from resources.lib import tools
        tools.run_vdin_test()
    elif action == 'install_keymap':
        from resources.lib import keymap
        keymap.install()
    elif action == 'send_report':
        send_report()
    elif action == 'export_logs':
        from resources.lib import tools
        tools.export_logs()
    elif action == 'open_folder':
        path = C.save_dir().replace('\\', '/')
        if not path.endswith('/'):
            path += '/'
        xbmc.executebuiltin('Dialog.Close(all,true)')
        xbmc.executebuiltin('ActivateWindow(Videos,"%s",return)' % path)


if __name__ == '__main__':
    main()
