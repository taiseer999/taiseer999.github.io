import xbmc, xbmcgui, xbmcplugin
import sys
from urllib.parse import quote_plus
from acctvwr.common.config import CONFIG

# 4.3.4: viewer_ui.py collects the rows here instead of a Kodi file list
CAPTURE = None

def set_view():
    auto_view = CONFIG.get_setting('auto-view')

    if auto_view == 'true':
        view_type = CONFIG.get_setting('viewType')

        xbmc.executebuiltin("Container.SetViewMode({0})".format(view_type))

def add_separator(middle='',icon=CONFIG.ADDON_SEP_ICON, description='View Your Authorizations'):
    if CONFIG.HIDESPACERS == 'No':
        char = CONFIG.SPACER
        ret = char * 40
        if not middle == '':
            middle = '[ {0} ]'.format(middle)
            fluff = int((40 - len(middle)) / 2)
            ret = "{0}{1}{2}".format(ret[:fluff], middle, ret[:fluff + 2])

        if CAPTURE is not None:
            CAPTURE.append({'sep': True})
            return
        add_file(ret[:40],icon=CONFIG.ADDON_SEP_ICON, description='View Your Authorizations')

def add_file(display, params=None, menu=None, description=CONFIG.ADDONTITLE, overwrite=True,
             fanart=CONFIG.ADDON_FANART, icon=CONFIG.ADDON_ICON, themeit=None, isFolder=False):

    _add_menu_item(display, params, menu, description, overwrite, fanart, icon, themeit, isFolder)

def add_dir(display, params=None, menu=None, description=CONFIG.ADDONTITLE, overwrite=True,
            fanart=CONFIG.ADDON_FANART, icon=CONFIG.ADDON_ICON, themeit=None, isFolder=True):

    _add_menu_item(display, params, menu, description, overwrite, fanart, icon, themeit, isFolder)

def _add_menu_item(display, params, menu, description, overwrite, fanart, icon, themeit, isFolder):
    if CAPTURE is not None:
        CAPTURE.append({'display': themeit.format(display) if themeit else display, 'params': params or {},
                        'menu': menu, 'icon': icon, 'description': description})
        return True
    u = sys.argv[0]

    if params is not None:
        u += "?{0}={1}".format('avmode', quote_plus(params.get('mode', "")))   # AB Wizard: viewer routes use avmode
        
        for param in params:
            if param == 'mode':
                continue
                
            u += "&{0}={1}".format(param, quote_plus(params.get(param, "")))

    if themeit is not None:
        display = themeit.format(display)

    liz = xbmcgui.ListItem(display)
    liz.setArt({'thumb': icon, 'fanart': fanart})
    liz.setInfo(type="Video", infoLabels={"Title": display, "Plot": description})
    liz.setProperty("Fanart_Image", fanart)

    ok = xbmcplugin.addDirectoryItem(handle=int(sys.argv[1]), url=u, listitem=liz, isFolder=isFolder)
    return ok
