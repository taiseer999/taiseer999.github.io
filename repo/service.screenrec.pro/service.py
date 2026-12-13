# -*- coding: utf-8 -*-
"""Background service: owns the recorder so recording is independent of any window,
plugin or video that is opened while it runs."""
import time

import xbmc
import xbmcgui

from resources.lib import common as C
from resources.lib import recorder as R
from resources.lib import report as RP

REPORT_TTL = 20 * 60          # the report page closes itself after 20 minutes


class Service:
    def __init__(self):
        self.monitor = xbmc.Monitor()
        self.win = xbmcgui.Window(C.HOME_WINDOW)
        self.rec = None
        self.report = None            # (server, url, started)

    def _busy(self):
        return self.rec is not None and self.rec.is_alive()

    def start(self):
        if self._busy():
            C.notify(C.T(30405), error=True)
            return
        cfg = R.Config()
        ffmpeg, err = R.preflight(cfg)
        if err:
            C.notify(err, ms=5000, error=True)
            return
        C.log('start: %dx%d@%d crf-index=%d hw=%s nice=%d dir=%s', cfg.w, cfg.h, cfg.fps,
              cfg.quality, cfg.want_hw, cfg.nice, cfg.save_dir)
        self.rec = R.Recorder(cfg, ffmpeg)
        self.rec.start()

    def stop(self):
        if self._busy() and self.rec.phase in ('countdown', 'recording'):
            C.log('stop requested')
            self.rec.request_stop()
        elif self._busy():
            C.notify(C.T(30405), error=True)      # already finalizing
        else:
            C.notify(C.T(30404))

    def report_start(self):
        self.report_stop()
        try:
            server, url = RP.start_server()
        except Exception:
            C.log_exc('report server failed')
            server = url = None
        if server:
            self.report = (server, url, time.time())
            self.win.setProperty(C.PROP_REPORT_URL, url)
            C.log('report page up: %s', url)
        else:
            self.win.setProperty(C.PROP_REPORT_URL, 'ERROR')

    def report_stop(self):
        if self.report:
            try:
                self.report[0].shutdown()
                self.report[0].server_close()
            except Exception:
                C.log_exc('report server stop')
            C.log('report page closed')
        self.report = None
        self.win.clearProperty(C.PROP_REPORT_URL)

    def handle(self, cmd):
        cmd = cmd.strip().lower()
        C.dlog('command: %s', cmd)
        if cmd == 'start':
            self.start()
        elif cmd == 'stop':
            self.stop()
        elif cmd == 'report_start':
            self.report_start()
        elif cmd == 'report_stop':
            self.report_stop()
        elif cmd == 'toggle':
            if self._busy() and self.rec.phase in ('countdown', 'recording'):
                self.stop()
            else:
                self.start()

    def run(self):
        if C.apply_recommended_once():
            C.log('recommended settings applied (profile %d): 960x540, 2 readers', C.PROFILE_VERSION)
        C.log('service started')
        self.win.setProperty(C.PROP_STATE, 'idle')
        last_beat = 0.0
        while not self.monitor.abortRequested():
            now = time.time()
            if now - last_beat >= 1.0:
                self.win.setProperty(C.PROP_ALIVE, str(int(now)))
                last_beat = now
            cmd = self.win.getProperty(C.PROP_CMD)
            if cmd:
                self.win.clearProperty(C.PROP_CMD)
                try:
                    self.handle(cmd)
                except Exception:
                    C.log_exc('command failed')
            self.win.setProperty(C.PROP_STATE, self.rec.phase if self._busy() else 'idle')
            if self.report and time.time() - self.report[2] > REPORT_TTL:
                self.report_stop()
            if self.monitor.waitForAbort(0.2):
                break
        self.shutdown()

    def shutdown(self):
        C.log('service stopping')
        self.report_stop()
        if self._busy():
            self.rec.request_stop()
            self.rec.join(60)             # let ffmpeg finish the file before Kodi exits
        self.win.clearProperty(C.PROP_ALIVE)
        self.win.setProperty(C.PROP_STATE, 'idle')


if __name__ == '__main__':
    Service().run()
