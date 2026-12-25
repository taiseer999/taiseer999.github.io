import os
import sys
import threading
import xbmc

# Built-in Account Manager / Account Viewer packages (acctmgr, acctvwr)
_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib')
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

# 4.5.0: AB Wizard + AB Tools brought up to date before anything else is imported
if __name__ == '__main__':
    try:
        from resources.lib import core_update
        core_update.run()
    except Exception as e:
        xbmc.log('[AB Wizard] core update skipped: %s' % e, xbmc.LOGERROR)

from resources.lib.modules._service import Startup


def _account_manager_service():
    """Former script.module.acctmgr service: one-time move of the old data,
    Trakt token refresh, account sync to add-ons, then the Trakt monitor loop
    (runs until Kodi exits)."""
    try:
        from acctmgr import migrate
        migrate.run()
    except Exception as e:
        xbmc.log('[AB Wizard] Account Manager migration error: %s' % e, xbmc.LOGERROR)
    try:
        from acctmgr import service as am_service
        am_service.run()
    except Exception as e:
        xbmc.log('[AB Wizard] Account Manager service error: %s' % e, xbmc.LOGERROR)


def _release_kodi_objects():
    """3.9.52: modules keep Addon / Dialog / DialogProgress objects as globals
    (addonvar.dialog, addonvar.dp, whitelist.dialog, quick_log.text_view ...).
    Still alive when the service ends, Kodi logs "has left several classes in
    memory that we couldn't clean up". Drop them before the interpreter exits."""
    import sys
    import xbmcaddon
    import xbmcgui
    kinds = (xbmcaddon.Addon, xbmcgui.Dialog, xbmcgui.DialogProgress)
    for name, mod in list(sys.modules.items()):
        if not name.startswith(('resources.', 'acctmgr', 'acctvwr')) or mod is None:
            continue
        for attr, val in list(vars(mod).items()):
            owner = getattr(val, '__self__', None)
            if isinstance(val, kinds) or isinstance(owner, kinds):
                try:
                    delattr(mod, attr)
                except Exception:
                    pass


if __name__ == '__main__':
    am_thread = threading.Thread(target=_account_manager_service, name='ABWizard-AccountManager')
    am_thread.daemon = True
    am_thread.start()
    s = Startup()
    try:
        s.run_startup()
    finally:
        del s
        am_thread.join()                     # keep the service alive for the Trakt monitor
        try:
            _release_kodi_objects()
        except Exception:
            pass
