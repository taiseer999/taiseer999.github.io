import os
import sys

# Built-in Account Manager / Account Viewer packages (acctmgr, acctvwr)
_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib')
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

if __name__ == '__main__':
    _params = sys.argv[2][1:] if len(sys.argv) > 2 else ''
    if 'avmode=' in _params:
        # Account Viewer (formerly plugin://script.module.acctvwr/?mode=...)
        from acctvwr.common import router as av_router
        av_router.Router().dispatch(int(sys.argv[1]), _params)
    else:
        from resources.lib.modules.plugin import router
        router(_params)
