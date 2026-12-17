import shutil
import os
import zipfile
from zipfile import ZipFile
from pathlib import Path
import xbmc
import xbmcgui
from .addonvar import (home, addon_profile, addon_path, setting,
                       setting_set, translatePath, xbmcPath, addon_id,
                       dp, local_string, addon_name, addon_icon, addon_fanart)
from .utils import add_dir

p = Path(home)
# 4.2.13: an empty setting gave Path('.') - fall back to the default folder
backup_path = Path(translatePath(setting('backupfolder') or 'special://home/backups'))
backups = p / 'backups'
addons = p / 'addons'
media = p / 'media'
userdata = p / 'userdata'
wizard_path = Path(addon_path)
data_path = Path(addon_profile)
compression = zipfile.ZIP_DEFLATED

def log(_text, _var):
    xbmc.log(f'{_text} = {str(_var)}', xbmc.LOGINFO)

excludes = [p / 'addons/packages', p / 'addons/temp', p / 'userdata/Thumbnails', p / 'userdata/Database/Textures13.db', p / 'userdata/Database/Textures14.db', p / wizard_path]

def from_keyboard():
    kb = xbmc.Keyboard('', 'Enter Backup Name', False)
    kb.doModal()
    if (kb.isConfirmed()):
        return kb.getText()
    else:
        return False

def backup_build():
    backup_path.mkdir(parents=True, exist_ok=True)
    k = from_keyboard()
    if k is False:
        return xbmcgui.Dialog().ok('Backup', 'Backup Cancelled')
    else:
        backup_name = backup_path / f'{k}.zip'
        
    addons_dirs, addons_files = ([x for x in addons.iterdir() if x.is_dir() and x not in excludes]), ([x for x in addons.iterdir() if x.is_file() and x not in excludes])

    media_dirs, media_files = ([x for x in media.iterdir() if x.is_dir() and x not in excludes]), ([x for x in media.iterdir() if x.is_file() and x not in excludes])

    userdata_dirs, userdata_files = ([x for x in userdata.iterdir() if x.is_dir() and x not in excludes]), ([x for x in userdata.iterdir() if x.is_file() and x not in excludes])
    
    zip_file = ZipFile(backup_name, 'w')
    xbmcgui.Dialog().notification(addon_name, 'Backup in progress, please wait!', addon_icon, 3000)
    for x in sorted(addons_dirs):
        for z in sorted([y for y in x.rglob('*') if y not in excludes]):
            try:
                if '__pycache__' not in str(z):
                    zip_file.write(z, str(z.relative_to(p)), compress_type=compression)
            except Exception as e:
                xbmc.log(f'Unable to compress file {str(z)}: {e}', xbmc.LOGINFO)
    for x in sorted(addons_files):
        try:
            zip_file.write(x, str(x.relative_to(p)), compress_type=compression)
        except Exception as e:
            xbmc.log(f'Unable to compress file {str(x)}: {e}', xbmc.LOGINFO)
    
    for x in sorted(media_dirs):
        for z in sorted([y for y in x.rglob('*') if y not in excludes]):
            try:
                zip_file.write(z, str(z.relative_to(p)), compress_type=compression)
            except Exception as e:
                xbmc.log(f'Unable to compress file {str(z)}: {e}', xbmc.LOGINFO)
    for x in sorted(media_files):
        try:
            zip_file.write(x, str(x.relative_to(p)), compress_type=compression)
        except Exception as e:
            xbmc.log(f'Unable to compress file {str(x)}: {e}', xbmc.LOGINFO)

    for x in sorted(userdata_dirs):
        for z in sorted([y for y in x.rglob('*') if y not in excludes]):
            try:
                zip_file.write(z, str(z.relative_to(p)), compress_type=compression)
            except Exception as e:
                xbmc.log(f'Unable to compress file {str(z)}: {e}', xbmc.LOGINFO)
    for x in sorted(userdata_files):
        try:
            zip_file.write(x, str(x.relative_to(p)), compress_type=compression)
        except Exception as e:
            xbmc.log(f'Unable to compress file {str(x)}: {e}', xbmc.LOGINFO)
    
    zip_file.close()
    xbmcgui.Dialog().ok('Backup', 'Backup Complete')

excludes_freshstart = [addon_id, 'backups',  'Addons33.db', 'kodi.log']

def fresh_start_restore():
    for root, dirs, files in os.walk(xbmcPath, topdown=True):
        dirs[:] = [d for d in dirs if d not in excludes_freshstart]
        for name in files:
            if name not in excludes_freshstart:
                try:
                    os.unlink(os.path.join(root, name))
                except:
                    log('Error Deleting', name)
                    
    for root, dirs, files in os.walk(xbmcPath,topdown=True):
        dirs[:] = [d for d in dirs if d not in excludes_freshstart]
        for name in dirs:
            if name not in ['addons', 'userdata', 'Database', 'addon_data', 'backups', 'temp']:
                try:
                    shutil.rmtree(os.path.join(root,name),ignore_errors=True, onerror=None)
                except:
                    log('Error Deleting', name)

def get_backup_folder():
    dialog = xbmcgui.Dialog()
    fn = dialog.browseSingle(0, 'Kodi', 'local', '', False, False)
    setting_set('backupfolder', fn)

def reset_backup_folder():
    setting_set('backupfolder', 'special://home/backups')
    xbmcgui.Dialog().ok('Backup Folder', 'Backup Folder Location\nSet to Default')

def restore_menu():
    # 4.2.13: the folder does not exist until the first backup (log 2026-12-03,
    # NVIDIA Shield: FileNotFoundError on .kodi/backups) - say it is empty instead
    try:
        build_backups = sorted(x for x in backup_path.iterdir() if x.is_file() and x.suffix.lower() == '.zip')
    except OSError:
        build_backups = []
    if not build_backups:
        xbmcgui.Dialog().notification(addon_name, local_string(30365), addon_icon, 4000)  # Backup folder is empty
        return
    for build in build_backups:
        add_dir(str(build.stem), str(build), 15, addon_icon, addon_fanart, str(build.name), isFolder=False)

def restore_build(zippath):
    restore = xbmcgui.Dialog().yesno('Restore', 'Are you sure you wish to wipe \ncurrent data and restore from backup?')
    if restore is True:
        fresh_start_restore()
        if os.path.exists(zippath):
            dp.create('Restore', local_string(30034))  # Extracting files
            counter = 1
            with ZipFile(zippath, 'r') as z:
                files = z.infolist()
                for file in files:
                    filename = file.filename
                    filename_path = os.path.join(home, filename)
                    progress_percentage = int(counter/len(files)*100)
                    try:
                        if not os.path.exists(filename_path) or 'Addons33.db' in filename:
                            z.extract(file, home)
                    except Exception as e:
                        xbmc.log(f'Error extracting {filename} - {e}', xbmc.LOGINFO)
                    dp.update(progress_percentage, f'{local_string(30034)}...\n{progress_percentage}%\n{filename}')
                    counter += 1
                try:
                    _restore_accounts(z)
                except Exception as e:
                    xbmc.log(f'[AB Wizard] Restore accounts failed: {e}', xbmc.LOGERROR)
                dp.update(100, local_string(30035))  # Done Extracting
                xbmcgui.Dialog().ok('Restore', 'Restore Complete')
                setting_set('firstrun', 'true')
                os._exit(1)
        else:
            xbmcgui.Dialog().ok('Restore', 'Backup Not Found')
    else:
        return False


def _restore_accounts(z):
    """4.3.9: bring the saved accounts back from the backup.

    The wizard's own data folder is never wiped before a restore and the
    extract skips files that exist, so the backup's
    addon_data/plugin.program.ABUKARIMwizard/settings.xml - where the
    Account Manager keeps every account since 4.3.0 - was never restored.
    Older backups keep them in addon_data/script.module.acctmgr instead.
    Only account settings are taken; the wizard's own (build, backup folder
    ...) stay as they are."""
    import tempfile
    try:
        from acctmgr import migrate
    except Exception as e:
        xbmc.log(f'[AB Wizard] Restore accounts: {e}', xbmc.LOGERROR)
        return 0
    names = set(z.namelist())
    new_xml = f'userdata/addon_data/{addon_id}/settings.xml'
    old_dir = f'userdata/addon_data/{migrate.OLD_AM}/'
    own = migrate._wizard_ids()
    values = {}
    tmp = tempfile.mkdtemp()
    try:
        if old_dir + 'settings.xml' in names:          # backup made before 4.3.0
            z.extract(old_dir + 'settings.xml', tmp)
            for k, v in migrate._read_old_settings(os.path.join(tmp, old_dir, 'settings.xml')).items():
                if k not in own and k not in migrate._SKIP:
                    values[k] = v
        if new_xml in names:                            # 4.3.0 and newer - wins
            z.extract(new_xml, tmp)
            for k, v in migrate._read_old_settings(os.path.join(tmp, new_xml)).items():
                if k not in own:
                    values[k] = v
    except Exception as e:
        xbmc.log(f'[AB Wizard] Restore accounts: reading backup failed: {e}', xbmc.LOGERROR)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not values:
        return 0
    import xbmcaddon
    wiz = xbmcaddon.Addon(addon_id)
    n = 0
    for k, v in values.items():
        try:
            if wiz.getSetting(k) != v:
                wiz.setSetting(k, v)
                n += 1
        except Exception as e:
            xbmc.log(f'[AB Wizard] Restore accounts: {k}: {e}', xbmc.LOGWARNING)
    wiz.setSetting(migrate.FLAG, 'true')
    # the old Account Manager's extra files (trakt_sync_list.json ...) too
    for name in names:
        if name.startswith(old_dir) and not name.endswith('/') and not name.endswith('settings.xml'):
            dst = os.path.join(home, 'userdata', 'addon_data', addon_id, name[len(old_dir):])
            if not os.path.exists(dst):
                try:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with z.open(name) as src, open(dst, 'wb') as out:
                        shutil.copyfileobj(src, out)
                except Exception as e:
                    xbmc.log(f'[AB Wizard] Restore accounts: {name}: {e}', xbmc.LOGWARNING)
    xbmc.log(f'[AB Wizard] Restore accounts: {n} setting(s) restored', xbmc.LOGINFO)
    return n
