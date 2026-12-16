import os
import sys

# Built-in Account Manager / Account Viewer packages (acctmgr, acctvwr)
_ROOT = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.join(_ROOT, 'resources', 'lib')
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)


def _account_manager(params):
    """plugin://plugin.program.ABUKARIMwizard/?action=... -> am.py, with the
    argv it has always read ('action=X', 'query=Y', ...)."""
    import runpy
    from urllib.parse import parse_qsl
    # argv[0] stays the plugin:// URL: xbmcaddon.Addon() with no id finds the
    # add-on from it (4.3.5 set it to am.py's path -> "No valid addon id",
    # kodi.log 2026-12-16 18:00:31).
    sys.argv = [sys.argv[0]] + ['%s=%s' % (k, v) for k, v in parse_qsl(params) if '=' not in v]
    try:
        runpy.run_path(os.path.join(_ROOT, 'am.py'), run_name='__main__')
    except SystemExit:
        pass


if __name__ == '__main__':
    _params = sys.argv[2][1:] if len(sys.argv) > 2 else ''
    if 'avmode=' in _params:
        # Account Viewer (formerly plugin://script.module.acctvwr/?mode=...)
        from acctvwr.common import router as av_router
        av_router.Router().dispatch(int(sys.argv[1]), _params)
    elif _params.startswith('action=') or '&action=' in _params:
        # Account Manager (formerly RunScript(script.module.acctmgr, action=...))
        _account_manager(_params)
    else:
        from resources.lib.modules.plugin import router
        router(_params)
