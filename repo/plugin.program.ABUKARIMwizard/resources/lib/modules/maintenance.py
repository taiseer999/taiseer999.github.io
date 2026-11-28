import os
import shutil
import sqlite3
import xbmc
import xbmcaddon
import xbmcgui
from .skinSwitch import swapSkins
from .addonvar import (currSkin, user_path, db_path, addon_name, addon_icon,
                       addons_db, textures_db, advancedsettings_xml, dialog,
                       dp, xbmcPath, packages, setting_set, setting, local_string)
from .whitelist import EXCLUDES_INSTALL, EXCLUDES_FRESH

def purge_db(db):
    if os.path.exists(db):
        try:
            conn = sqlite3.connect(db)
            cur = conn.cursor()
        except Exception as e:
            xbmc.log("DB Connection Error: %s" % str(e), xbmc.LOGDEBUG)
            return False
    else: 
        xbmc.log('%s not found.' % db, xbmc.LOGINFO)
        return False
    cur.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    for table in cur.fetchall():
        if table[0] == 'version': 
            xbmc.log('Data from table `%s` skipped.' % table[0], xbmc.LOGDEBUG)
        else:
            try:
                cur.execute("DELETE FROM %s" % table[0])
                conn.commit()
                xbmc.log('Data from table `%s` cleared.' % table[0], xbmc.LOGDEBUG)
            except Exception as e:
                xbmc.log("DB Remove Table `%s` Error: %s" % (table[0], str(e)), xbmc.LOGERROR)
    conn.execute('VACUUM')
    conn.close()
    xbmc.log('%s DB Purging Complete.' % db, xbmc.LOGINFO)

def clear_thumbnails():
    try:
        if os.path.exists(os.path.join(user_path, 'Thumbnails')):
            shutil.rmtree(os.path.join(user_path, 'Thumbnails'))
    except Exception as e:
            xbmc.log('Failed to delete %s. Reason: %s' % (os.path.join(user_path, 'Thumbnails'), e), xbmc.LOGINFO)
            return
    try:
        purge_db(textures_db)
    except:
        xbmc.log('%s DB Purging Failed.' % textures_db, xbmc.LOGINFO)
    xbmc.sleep(1000)
    xbmcgui.Dialog().ok(addon_name, local_string(30037))  # Thumbnails Deleted

def advanced_settings(advancedsettings_folder):
    selection = xbmcgui.Dialog().select(local_string(30038), ['1GB Devices (E.g. 1st-3rd gen Firestick/Firestick Lite)','1.5GB Devices (E.g. 4k Firestick)','2GB+ Devices (E.g. Shield Pro/Shield Tube/FireTV Cube)','Default (Reset to Default)',local_string(30039)])  # Select Ram Size, Delete
    if selection==0:
        xml = os.path.join(advancedsettings_folder, '1_gb.xml')
    elif selection==1:
        xml = os.path.join(advancedsettings_folder, '1_5gb.xml')
    elif selection==2:
        xml = os.path.join(advancedsettings_folder, '2_gb.xml')
    elif selection==3:
        xml = os.path.join(advancedsettings_folder, 'default.xml')
        if os.path.exists(advancedsettings_xml):
            os.unlink(advancedsettings_xml)
        xbmc.sleep(1000)
        dialog.ok(addon_name, local_string(30040))  # Advanced Settings Deleted
        os._exit(1)
    elif selection==4:
        if os.path.exists(advancedsettings_xml):
            os.unlink(advancedsettings_xml)
        xbmc.sleep(1000)
        dialog.ok(addon_name, local_string(30107))  # Advanced Settings Set
        os._exit(1)
    else:
        return
    if os.path.exists(advancedsettings_xml):
        os.unlink(advancedsettings_xml)
    shutil.copyfile(xml, advancedsettings_xml)
    xbmc.sleep(1000)
    dialog.ok(addon_name, local_string(30041))  # Advanced Settings Set
    os._exit(1)

def fresh_start(standalone=False):
    if standalone:
        yesFresh = dialog.yesno(local_string(30012), local_string(30042), nolabel=local_string(30032), yeslabel=local_string(30012))  # Are you sure?
        if not yesFresh:
            quit()
    if xbmc.getCondVisibility('System.Platform.Windows'):
        # Windows locks the live skin's fonts/textures, so it must switch to
        # Estuary before the wipe.
        if not _swap_to_estuary():
            xbmc.log('Fresh Install: skin swap failed on Windows - aborting.', xbmc.LOGERROR)
            return False
    else:
        # 4.2.8: no live skin swap on Linux/macOS/Android. Changing the skin
        # from a script while the wizard's own window is open reloaded AF3
        # and Kodi died a second later, before anything was wiped or
        # extracted. These systems let the files of the loaded skin be
        # replaced (Kodi holds the XML in memory) and Kodi is force-closed
        # right after the extract, so the swap is not needed.
        xbmc.log('Fresh Install: wiping without a skin swap (skin=%s)' % currSkin(), xbmc.LOGINFO)
    dp.create(addon_name, local_string(30043))  # Deleting files and folders...
    xbmc.sleep(100)
    dp.update(30, local_string(30043))
    xbmc.sleep(1000)
    dp.close()
    xbmc.sleep(500)
    if standalone:
        for root, dirs, files in os.walk(xbmcPath, topdown=True):
            dirs[:] = [d for d in dirs if d not in EXCLUDES_FRESH]
            for name in files:
                if name not in EXCLUDES_FRESH:
                    try:
                        os.remove(os.path.join(root, name))
                    except:
                        xbmc.log('Unable to delete ' + name, xbmc.LOGINFO)
        dp.update(60, local_string(30043))
        xbmc.sleep(100)    
        for root, dirs, files in os.walk(xbmcPath,topdown=True):
            dirs[:] = [d for d in dirs if d not in EXCLUDES_FRESH]
            for name in dirs:
                if name not in ['addons', 'userdata', 'Database', 'addon_data', 'backups', 'temp']:
                    try:
                        shutil.rmtree(os.path.join(root,name),ignore_errors=True, onerror=None)
                    except:
                        xbmc.log('Unable to delete ' + name, xbmc.LOGINFO)

    if not standalone:
        for root, dirs, files in os.walk(xbmcPath, topdown=True):
            dirs[:] = [d for d in dirs if d not in EXCLUDES_INSTALL]
            for name in files:
                if name not in EXCLUDES_INSTALL:
                    try:
                        os.remove(os.path.join(root, name))
                    except:
                        xbmc.log('Unable to delete ' + name, xbmc.LOGINFO)
        dp.update(60, local_string(30043))
        xbmc.sleep(100)
        for root, dirs, files in os.walk(xbmcPath,topdown=True):
            dirs[:] = [d for d in dirs if d not in EXCLUDES_INSTALL]
            for name in dirs:
                if name not in ['addons', 'userdata', 'Database', 'addon_data', 'backups', 'temp']:
                    try:
                        shutil.rmtree(os.path.join(root,name),ignore_errors=True, onerror=None)
                    except:
                        xbmc.log('Unable to delete ' + name, xbmc.LOGINFO)
    dp.update(60, local_string(30043))
    xbmc.sleep(100)
    if not os.path.exists(packages):
        os.mkdir(packages)
    dp.update(100, local_string(30044))  # Done Deleting Files
    xbmc.sleep(1000)
    if standalone is True:
        setting_set('firstrun', 'true')
        setting_set('buildname', 'No Build Installed')
        setting_set('buildversion', '0')
        truncate_tables(Fresh=True)
        xbmcgui.Dialog().notification(addon_name, 'Fresh Start Complete!', addon_icon, 3000) # Fresh Start Complete
        xbmc.sleep(4000)
        xbmcgui.Dialog().notification(addon_name, 'Force Closing Kodi!', addon_icon, 3000)
        xbmc.sleep(4000)
        os._exit(1)
    return True

def _swap_to_estuary():
    """Switch to Estuary and wait until Kodi really runs it.

    The old loop sent SendAction(Select) up to 150 times while waiting for
    the keep-skin dialog; those presses landed on whatever had focus and
    could answer that dialog with 'No' (revert)."""
    if currSkin() == 'skin.estuary':
        return True
    swapSkins('skin.estuary')
    for _ in range(150):                       # up to 15 s for the dialog
        if xbmc.getCondVisibility('Window.IsVisible(yesnodialog)'):
            xbmc.sleep(300)
            xbmc.executebuiltin('SendClick(yesnodialog,11)')   # 11 = Yes, keep
            break
        if currSkin() == 'skin.estuary' and not xbmc.getCondVisibility('Window.IsActive(busydialog)'):
            break
        xbmc.sleep(100)
    for _ in range(100):                       # up to 10 s for the reload
        if currSkin() == 'skin.estuary' and not xbmc.getCondVisibility('Window.IsVisible(yesnodialog)'):
            xbmc.log('Fresh Install: now running skin.estuary', xbmc.LOGINFO)
            return True
        xbmc.sleep(100)
    xbmc.log('Fresh Install: skin swap timed out (skin=%s)' % currSkin(), xbmc.LOGERROR)
    return False

def clean_backups():
    for filename in os.listdir(packages):
        file_path = os.path.join(packages, filename)
        try:
            os.unlink(file_path)
        except OSError:
            shutil.rmtree(file_path)

def clear_packages_startup():
    if not os.path.exists(packages):
        return

    count = len(os.listdir(packages))
    user_setting = int(setting('autoclearpackages'))

    if ((user_setting == 1 and count >= 1) or (user_setting == 2 and count >= 10) or (user_setting == 3 and count >= 20)):
        clear_packages()
        
def clear_packages():
    file_count = len([name for name in os.listdir(packages)])
    for filename in os.listdir(packages):
        file_path = os.path.join(packages, filename)
        try:
               if os.path.isfile(file_path) or os.path.islink(file_path):
                   os.unlink(file_path)
               elif os.path.isdir(file_path):
                   shutil.rmtree(file_path)
        except Exception as e:
            xbmc.log('Failed to delete %s. Reason: %s' % (file_path, e), xbmc.LOGINFO)
    xbmcgui.Dialog().notification(addon_name, str(file_count)+' ' + local_string(30046), addon_icon, 5000, sound=False)  # Packages Cleared

def truncate_tables(Fresh=False):
    try:
        con = sqlite3.connect(addons_db)
        cursor = con.cursor()
        cursor.execute('UPDATE repo SET version = ?, checksum = ?, lastcheck = ? WHERE addonID = ?',('', '', '', 'repository.xbmc.org'))
        if Fresh:
            cursor.execute('DELETE FROM addonlinkrepo;',)
            cursor.execute('DELETE FROM addons;',)
            cursor.execute('DELETE FROM package;',)
            cursor.execute('DELETE FROM repo;',)
            cursor.execute('DELETE FROM version;',)
            cursor.execute('DELETE FROM update_rules;',)
        con.commit()
    except sqlite3.Error as e:
        xbmc.log('There was an error reading the database - %s' %e, xbmc.LOGINFO)
        return ''
    finally:
        try:
            if con:
                con.close()
        except UnboundLocalError as e:
            xbmc.log('%s: There was an error connecting to the database - %s' % (xbmcaddon.Addon().getAddonInfo('name'), e), xbmc.LOGINFO)
    try:
        con = sqlite3.connect(addons_db)
        cursor = con.cursor()
        cursor.execute('VACUUM;',)
        con.commit()
    except sqlite3.Error as e:
        xbmc.log(f"Failed to vacuum data from the sqlite table: {e}", xbmc.LOGINFO)
    finally:
        if con:
            con.close()
