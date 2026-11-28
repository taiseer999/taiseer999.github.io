import os
import json
from datetime import datetime
import time
import sqlite3
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from pathlib import Path
import shutil
import xbmc
import xbmcgui
import xbmcvfs
import xbmcaddon
from .downloader import Downloader
from .save_data import save_backup_restore
from .tools_backup import offer_tools_backup
from .maintenance import fresh_start, clean_backups, truncate_tables
from .addonvar import (dp, dialog, zippath, addon_name, addon_icon, addon_id,
                       home, setting, setting_set, local_string, addons_db)
from .colors import colors

COLOR1 = colors.color_text1
COLOR2 = colors.color_text2

addons_path = Path(xbmcvfs.translatePath('special://home/addons'))
user_data = Path(xbmcvfs.translatePath('special://userdata'))

def _blog(msg, level=xbmc.LOGINFO):
    xbmc.log('[AB Wizard BuildInstall] %s' % msg, level)


def build_install(name, name2, version, url):
    _blog('start: build=%r version=%r url=%r' % (name, version, url))
    # Ready to install, Cancel, Continue
    if not dialog.yesno(
        COLOR2(name),
        COLOR2(local_string(30028)),
        nolabel=local_string(30029),
        yeslabel=local_string(30030)
    ):
        _blog('cancelled at the first prompt')
        return

    # Optional ABUKARIM TOOLS backup (Back up / Skip backup / Cancel install).
    if not offer_tools_backup():
        _blog('cancelled at the backup prompt')
        return

    _blog('downloading')
    if not download_build(name, url):
        _blog('download failed - nothing changed', xbmc.LOGERROR)
        return          # nothing wiped - the box is untouched
    _blog('download ok (%d bytes) - saving user data' % os.path.getsize(zippath))
    save_backup_restore('backup')
    _blog('wiping')
    if not fresh_start():
        # Nothing was wiped: drop the download and the data backup and stop
        # BEFORE buildversion is touched, so the update is offered again.
        try:
            clean_backups()
        except Exception:
            pass
        dialog.ok(addon_name, local_string(30988))
        return
    _blog('extracting')
    if not extract_build():
        # Box is wiped but the build did not land: do NOT mark the new
        # version, so the next start offers the update again.
        dialog.ok(addon_name, local_string(30989))
        os._exit(1)
    _blog('extract ok - restoring user data')
    xbmcgui.Dialog().notification(addon_name, 'Finalizing installation, please wait…', addon_icon, 5000)
    if name2 == setting('buildname'):
        save_backup_restore('restore_gui')
    else:
        save_backup_restore('restore')
    clean_backups()
    setting_set('buildname', name2)
    setting_set('buildversion', version)
    _blog('buildversion saved: %s' % version)
    _mark_gui_current(name2)
    setting_set('update_passed', 'false')
    setting_set('firstrun', 'true')
    check_binary()
    enable_wizard()
    truncate_tables()
    xbmcgui.Dialog().notification(addon_name, 'Build Install Complete!', addon_icon, 3000) # Install Complete
    xbmc.sleep(4000)
    xbmcgui.Dialog().notification(addon_name, 'Force Closing Kodi!', addon_icon, 3000)
    xbmc.sleep(4000)
    try:
        dp.close()
    except Exception:
        pass
    _blog('done - force closing Kodi')
    os._exit(1)

def _mark_gui_current(build_name=None):
    # Box now has the latest no-wipe patch -> stop the push popup for it.
    try:
        from .addonvar import get_gui_update
        gv = get_gui_update(build_name)[0]
        if gv:
            setting_set('guiversion', str(gv))
    except Exception:
        pass

def patch_gui(url, confirm=True):
    """Option 1 (Patch GUI). 4.2.9: same safe path as Option 2.

    It used to extract every entry into special://home and then call
    ReloadSkin() while the wizard's own window was open. Two problems:
      * entries relative to userdata (addon_data/..., guisettings.xml)
        landed in home/addon_data/... - the wrong place;
      * Kodi writes the skin's in-memory settings back on a skin reload, and
        on macOS Kodi 22 RC2 died a second after that reload - so the
        patched settings never stuck.
    Now the target folder is taken from the zip itself and Kodi is
    force-closed; on the next start the skin and script.skinvariables load
    the patched files fresh."""
    _blog('patch_gui: url=%r' % url)
    if not url or url in ('', 'http://', 'https://', None):
        dialog.ok(addon_name, local_string(30116))  # No GUI Patch Available For This Build!
        return

    # Patch GUI, Cancel, Continue
    if confirm and not dialog.yesno(
        COLOR2(local_string(30113)),  # Patch GUI
        COLOR2(local_string(30115)),  # This will update your GUI/skin files in place...
        nolabel=local_string(30029),
        yeslabel=local_string(30030)
    ):
        _blog('patch_gui: cancelled')
        return

    if not download_build(local_string(30113), url):
        _blog('patch_gui: download failed', xbmc.LOGERROR)
        return
    _blog('patch_gui: download ok (%d bytes) - extracting' % os.path.getsize(zippath))
    if not extract_userdata_patch():
        _blog('patch_gui: extract failed - not marked as applied', xbmc.LOGERROR)
        dialog.ok(addon_name, local_string(30989))
        return
    _mark_gui_current()
    _blog('patch_gui: applied - force closing Kodi')
    dialog.ok(addon_name, local_string(30119))  # Update applied. Kodi will now close - reopen it to finish.
    os._exit(1)

def extract_gui_patch():
    # Kept for anything that still imports it; same safe extractor.
    return extract_userdata_patch()

def patch_gui_no_wipe(url, confirm=True):
    if not url or url in ('', 'http://', 'https://', None):
        dialog.ok(addon_name, local_string(30116))  # No GUI Patch Available For This Build!
        return

    # No Wipe (Option 2), Cancel, Continue
    if confirm and not dialog.yesno(
        COLOR2(local_string(30118)),  # No Wipe (Option 2)
        COLOR2(local_string(30115)),  # This will update your files in place without wiping. Continue?
        nolabel=local_string(30029),
        yeslabel=local_string(30030)
    ):
        return

    _blog('patch_gui_no_wipe: url=%r' % url)
    if not download_build(local_string(30118), url):
        _blog('patch_gui_no_wipe: download failed', xbmc.LOGERROR)
        return
    if not extract_userdata_patch():
        _blog('patch_gui_no_wipe: extract failed - not marked as applied', xbmc.LOGERROR)
        dialog.ok(addon_name, local_string(30989))
        return
    _mark_gui_current()

    # Option 2 patches both the skin/menu templates (addons/skin.../shortcuts/)
    # and userdata (guisettings.xml, Database, addon_data). Kodi holds userdata
    # in memory and writes it back on exit, which would overwrite the freshly
    # extracted files, and ReloadSkin() won't reload them. So force-close: on
    # next start Kodi loads the patched userdata fresh AND script.skinvariables
    # rebuilds the menu from the updated templates under addons/.
    dialog.ok(addon_name, local_string(30119))  # Update applied. Kodi will now close - reopen it to finish.
    os._exit(1)

def extract_userdata_patch():
    """Returns True when the patch landed."""
    ok = failed = 0
    changed = []          # 4.2.12: which files the patch really changed
    same = new = 0
    if not os.path.exists(zippath):
        _blog('extract_userdata_patch: %s missing' % zippath, xbmc.LOGERROR)
        return False
    if True:
        dp.create(addon_name, 'Updating')
        counter = 1
        with ZipFile(zippath, 'r') as z:
            files = z.infolist()

            # Decide the extract target from the zip's own structure so files
            # never land in the wrong place:
            #   - entries prefixed with 'userdata/'  -> extract to special://home
            #       (home + userdata/... = home/userdata/...)
            #   - entries already relative to userdata (addon_data/..., *.xml)
            #       -> extract to special://userdata
            names = [f.filename for f in files if f.filename and not f.filename.startswith('__MACOSX')]
            top_levels = sorted({ (n.split('/', 1)[0] if '/' in n else n) for n in names })

            # Option 2 now patches BOTH the skin/menu (addons/) and settings
            # (userdata/) so it can update menus too. Pick the target from the
            # zip's own top-level folders:
            #   - if entries are rooted at 'addons/' and/or 'userdata/', they are
            #     already relative to the Kodi home dir -> extract to
            #     special://home so addons/... and userdata/... both land right.
            #   - otherwise the entries are relative to userdata itself
            #     (addon_data/..., *.xml) -> extract to special://userdata.
            rooted_at_home = any(
                n == 'addons/' or n.startswith('addons/') or
                n == 'userdata/' or n.startswith('userdata/')
                for n in names
            )
            target = str(home) if rooted_at_home else str(user_data)
            xbmc.log(f'ABUKARIMwizard extract_userdata_patch: top_levels={top_levels} rooted_at_home={rooted_at_home} target={target}', xbmc.LOGINFO)

            for file in files:
                filename = file.filename
                if not filename or filename.startswith('__MACOSX'):
                    counter += 1
                    continue
                progress_percentage = int(counter/len(files)*100)
                dest = os.path.join(target, filename)
                if not filename.endswith('/'):
                    try:
                        if os.path.isfile(dest):
                            with open(dest, 'rb') as _f:
                                if _f.read() == z.read(file):
                                    same += 1
                                else:
                                    changed.append(filename)
                        else:
                            new += 1
                            changed.append(filename + ' (new)')
                    except Exception:
                        pass
                try:
                    z.extract(file, target)
                    ok += 1
                except Exception as e:
                    failed += 1
                    xbmc.log(f'Error extracting {filename} - {e}', xbmc.LOGERROR)
                dp.update(progress_percentage, f'Updating...\n{progress_percentage}%\n{filename}')
                counter += 1
        dp.update(100, local_string(30035))  # Done Extracting
        xbmc.sleep(500)
        dp.close()
        try:
            os.unlink(zippath)
        except Exception:
            pass
        _blog('patch extracted=%d failed=%d | changed=%d (new %d) identical=%d'
              % (ok, failed, len(changed), new, same))
        for n in changed[:60]:
            _blog('  changed: %s' % n)
        if len(changed) > 60:
            _blog('  ... and %d more' % (len(changed) - 60))
        return ok > 0 and failed <= max(5, ok // 50)

def download_build(name, url):
    """Download and VERIFY the zip. Returns True only for a complete, valid
    zip. Every caller must stop on False - build_install() wipes the box
    (fresh_start) right after this, so a broken zip must never get that far."""
    if os.path.exists(zippath):
        os.unlink(zippath)
    d = Downloader(url)
    if not d.download_build(name, zippath):
        dialog.ok(addon_name, local_string(30995))  # server stopped responding
        return False
    if not _zip_ok(zippath):
        try:
            os.unlink(zippath)
        except Exception:
            pass
        dialog.ok(addon_name, local_string(30994))  # incomplete / not a zip
        return False
    return True


def _zip_ok(path):
    """Fast integrity check: a truncated download has no central directory
    and an HTML error page is not a zip, so opening and listing catches both
    without reading the whole archive."""
    try:
        with ZipFile(path, 'r') as z:
            return len(z.infolist()) > 0
    except Exception as e:
        xbmc.log('AB Wizard: downloaded file is not a valid zip: %s' % e, xbmc.LOGERROR)
        return False

def _system_addon_ids():
    """Add-ons Kodi already ships (special://xbmc/addons). A copy of one of
    these inside a build is ignored by Kodi when the system copy is newer
    (peripheral.joystick 1.0.0, metadata.themoviedb.org.python 3.2.1...),
    so it is only dead weight - skip it."""
    try:
        return set(os.listdir(xbmcvfs.translatePath('special://xbmc/addons')))
    except Exception:
        return set()


def extract_build():
    """Extract the whole build over the wiped box. Returns True when the
    build landed. 4.2.8: existing files are overwritten (it used to skip
    every file that already existed, so anything fresh_start() left behind
    was never updated). Only the wizard itself and the user's whitelist /
    excludes are kept as they are."""
    if not os.path.exists(zippath):
        xbmc.log('AB Wizard: extract_build - %s missing' % zippath, xbmc.LOGERROR)
        return False
    from .whitelist import EXCLUDES_INSTALL
    keep = set(EXCLUDES_INSTALL) - {'Addons33.db'}
    system_ids = _system_addon_ids()
    extracted = skipped = 0
    failed = []
    dp.create(addon_name, local_string(30034))  # Extracting files
    with ZipFile(zippath, 'r') as z:
        files = z.infolist()
        total = len(files) or 1
        for counter, file in enumerate(files, 1):
            filename = file.filename
            parts = [x for x in filename.replace('\\', '/').split('/') if x]
            if (not parts or parts[0] == '__MACOSX' or any(x in keep for x in parts)
                    or (len(parts) > 1 and parts[0] == 'addons' and parts[1] in system_ids)):
                skipped += 1
                continue
            try:
                z.extract(file, home)
                extracted += 1
            except Exception as e:
                failed.append(filename)
                xbmc.log(f'Error extracting {filename} - {e}', xbmc.LOGERROR)
            if counter % 25 == 0 or counter == total:
                pct = int(counter / total * 100)
                dp.update(pct, f'{local_string(30034)}...\n{pct}%\n{filename}')
    dp.update(100, local_string(30035))  # Done Extracting
    xbmc.sleep(500)
    dp.close()
    try:
        os.unlink(zippath)
    except Exception:
        pass
    xbmc.log('AB Wizard: build extracted=%d skipped=%d failed=%d' % (extracted, skipped, len(failed)),
             xbmc.LOGINFO)
    # A few unwritable files (a locked font on Windows...) are not fatal; a
    # build where most files failed did not land.
    return extracted > 0 and len(failed) <= max(5, extracted // 50)

def check_binary():
    for folder in addons_path.iterdir():
        if not folder.is_dir():
            continue
        addon_xml = folder / 'addon.xml'
        if not addon_xml.exists():
            continue
        try:
            tree = ET.parse(addon_xml)
            root = tree.getroot()
            if 'kodi.binary' not in ET.tostring(root, encoding='unicode'): # Skip non-binaries
                    continue
            changed = False
            if root.attrib.get('version') != '1.0.0':
                    root.attrib['version'] = '1.0.0' # Rollback version
                    changed = True
            for extension in root.findall('extension'): # Convert extension point to xbmc.python.script entrypoint
                    if extension.attrib.get('point', '').startswith('kodi.'):
                            extension.attrib.clear()
                            extension.attrib['point'] = 'xbmc.python.script'
                            extension.attrib['library'] = 'default.py'
                            changed = True
            platform = root.find("./extension[@point='xbmc.addon.metadata']/platform")
            if platform is not None and platform.text != 'all':
                    platform.text = 'all' # Set platform to all
                    changed = True
            dummy_file = folder / 'default.py'
            if not dummy_file.exists():
                    with open(dummy_file, 'w', encoding='utf-8') as f:
                            f.write('# Dummy file used for binary addon update\n') # Create dummy file
                    changed = True
            if changed:
                    tree.write(addon_xml, encoding='utf-8', xml_declaration=True) # Write addon.xml
                    xbmc.log(f'Prepared binary addon for update: {folder.name}', xbmc.LOGINFO)
        except Exception as e:
                xbmc.log(f'Failed to prepare binary addon {folder.name}: {e}', xbmc.LOGINFO)

def enable_wizard():
    try:
        timestamp = str(datetime.now())[:-7]

        con = sqlite3.connect(addons_db)
        cursor = con.cursor()
        cursor.execute('INSERT or IGNORE into installed (addonID , enabled, installDate) VALUES (?,?,?)', (addon_id, 1, timestamp,))

        cursor.execute('UPDATE installed SET enabled = ? WHERE addonID = ? ', (1, addon_id,))
        con.commit()
    except sqlite3.Error as e:
        xbmc.log('There was an error writing to the database - %s' %e, xbmc.LOGINFO)
        return
    finally:
        try:
            if con:
                con.close()
        except UnboundLocalError as e:
            xbmc.log('%s: There was an error connecting to the database - %s' % (xbmcaddon.Addon().getAddonInfo('name'), e), xbmc.LOGINFO)
