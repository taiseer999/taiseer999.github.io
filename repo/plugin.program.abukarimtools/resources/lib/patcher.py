# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
patcher.py  –  ABUKARIM TOOLS
Applies patches to installed Kodi addons.
"""

import base64
import os
import re
import time
import xbmc
import xbmcvfs
import xbmcgui



# ── Composite for Plex QR Auth blobs (by ABUKARIM TOOLS) ──
# ── TMDbHelper Trakt QR Auth blobs (by ABUKARIM TOOLS) ──
_TMDBH_QR_UTILS_B64 = 'IyAtKi0gY29kaW5nOiB1dGYtOCAtKi0KIiIiClFSIENvZGUgdXRpbGl0aWVzIGZvciBUTURiSGVscGVyIChUcmFrdCBkZXZpY2UgYXV0aCkK2YrZiNmE2ZHYryBRUiBQTkcg2YHZiiBhZGRvbl9kYXRhINmI2YrYsdis2Lkgc3BlY2lhbDovLyBwYXRoCkluamVjdGVkIGJ5IEFCVUtBUklNIFRPT0xTCiIiIgppbXBvcnQgb3MKaW1wb3J0IHN5cwppbXBvcnQgeGJtYwppbXBvcnQgeGJtY2FkZG9uCmltcG9ydCB4Ym1jdmZzCgoKZGVmIF9pbmplY3RfcXJfcGF0aHMoKToKICAgIHRyeToKICAgICAgICBvdXJfcGF0aCAgICA9IHhibWNhZGRvbi5BZGRvbigncGx1Z2luLnZpZGVvLnRoZW1vdmllZGIuaGVscGVyJykuZ2V0QWRkb25JbmZvKCdwYXRoJykKICAgICAgICBhZGRvbnNfcm9vdCA9IG9zLnBhdGguZGlybmFtZShvdXJfcGF0aCkKICAgICAgICBmb3IgbW9kdWxlIGluICgnc2NyaXB0Lm1vZHVsZS5xcmNvZGUnLCAnc2NyaXB0Lm1vZHVsZS5waWwnKToKICAgICAgICAgICAgbGliX3BhdGggPSBvcy5wYXRoLmpvaW4oYWRkb25zX3Jvb3QsIG1vZHVsZSwgJ2xpYicpCiAgICAgICAgICAgIGlmIG9zLnBhdGguaXNkaXIobGliX3BhdGgpIGFuZCBsaWJfcGF0aCBub3QgaW4gc3lzLnBhdGg6CiAgICAgICAgICAgICAgICBzeXMucGF0aC5pbnNlcnQoMCwgbGliX3BhdGgpCiAgICBleGNlcHQgRXhjZXB0aW9uOgogICAgICAgIHBhc3MKCgpkZWYgX2dldF9xcl9zcGVjaWFsX3BhdGgoKToKICAgICIiItmF2LPYp9ixINir2KfYqNiqINmB2YogYWRkb25fZGF0YSDZiti22YXZhiDZiNi12YjZhCBLb2RpINil2YTZitmHIiIiCiAgICByZXR1cm4gJ3NwZWNpYWw6Ly9wcm9maWxlL2FkZG9uX2RhdGEvcGx1Z2luLnZpZGVvLnRoZW1vdmllZGIuaGVscGVyL3RyYWt0X2F1dGhfcXIucG5nJwoKCmRlZiBfbWFrZV9xcl9sb2NhbCh1cmwsIG9zX3BhdGgpOgogICAgaW1wb3J0IHFyY29kZQogICAgaW1nID0gcXJjb2RlLm1ha2UodXJsKQogICAgaW1nLnNhdmUob3NfcGF0aCkKICAgIHJldHVybiBUcnVlCgoKZGVmIF9tYWtlX3FyX3JlbW90ZSh1cmwsIG9zX3BhdGgpOgogICAgZnJvbSB1cmxsaWIucmVxdWVzdCBpbXBvcnQgdXJsb3BlbgogICAgZnJvbSB1cmxsaWIucGFyc2UgICBpbXBvcnQgcXVvdGUKICAgIGFwaV91cmwgPSAnaHR0cHM6Ly9hcGkucXJzZXJ2ZXIuY29tL3YxL2NyZWF0ZS1xci1jb2RlLz9zaXplPTQwMHg0MDAmZGF0YT0nICsgcXVvdGUodXJsLCBzYWZlPScnKQogICAgd2l0aCB1cmxvcGVuKGFwaV91cmwsIHRpbWVvdXQ9MTApIGFzIHJlc3A6CiAgICAgICAgZGF0YSA9IHJlc3AucmVhZCgpCiAgICBpZiBsZW4oZGF0YSkgPCAxMDA6CiAgICAgICAgcmFpc2UgVmFsdWVFcnJvcignRW1wdHkgUVIgcmVzcG9uc2UnKQogICAgd2l0aCBvcGVuKG9zX3BhdGgsICd3YicpIGFzIGY6CiAgICAgICAgZi53cml0ZShkYXRhKQogICAgcmV0dXJuIFRydWUKCgpkZWYgbWFrZV9xcih1cmwpOgogICAgIiIiCiAgICDZitmI2YTZkdivIFFSIFBORyDZgdmKIGFkZG9uX2RhdGEg2YjZitix2KzYuSBzcGVjaWFsOi8vIHBhdGgKICAgIGFkZG9uX2RhdGEg2YXYttmF2YjZhiDYo9mGIEtvZGkg2YrYrdmF2ZHZhCDZhdmG2Ycg2KfZhNi12YjYsSDZhdio2KfYtNix2KkKICAgICIiIgogICAgX2luamVjdF9xcl9wYXRocygpCgogICAgc3BlY2lhbF9wYXRoID0gX2dldF9xcl9zcGVjaWFsX3BhdGgoKQogICAgb3NfcGF0aCAgICAgID0geGJtY3Zmcy50cmFuc2xhdGVQYXRoKHNwZWNpYWxfcGF0aCkKCiAgICBvcy5tYWtlZGlycyhvcy5wYXRoLmRpcm5hbWUob3NfcGF0aCksIGV4aXN0X29rPVRydWUpCgogICAgIyDZhdit2KfZiNmE2KkgMTog2YXYrdmE2YoKICAgIHRyeToKICAgICAgICBfbWFrZV9xcl9sb2NhbCh1cmwsIG9zX3BhdGgpCiAgICAgICAgeGJtYy5sb2coZidUTURiSGVscGVyIFFSIGxvY2FsIE9LOiB7c3BlY2lhbF9wYXRofScsIHhibWMuTE9HSU5GTykKICAgICAgICByZXR1cm4gc3BlY2lhbF9wYXRoCiAgICBleGNlcHQgRXhjZXB0aW9uIGFzIGU6CiAgICAgICAgeGJtYy5sb2coZidUTURiSGVscGVyIFFSIGxvY2FsIGZhaWxlZDoge2V9IOKAlCB0cnlpbmcgcmVtb3RlJywgeGJtYy5MT0dJTkZPKQoKICAgICMg2YXYrdin2YjZhNipIDI6IEFQSQogICAgdHJ5OgogICAgICAgIF9tYWtlX3FyX3JlbW90ZSh1cmwsIG9zX3BhdGgpCiAgICAgICAgeGJtYy5sb2coZidUTURiSGVscGVyIFFSIHJlbW90ZSBPSzoge3NwZWNpYWxfcGF0aH0nLCB4Ym1jLkxPR0lORk8pCiAgICAgICAgcmV0dXJuIHNwZWNpYWxfcGF0aAogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgIHhibWMubG9nKGYnVE1EYkhlbHBlciBRUiByZW1vdGUgZmFpbGVkOiB7ZX0nLCB4Ym1jLkxPR1dBUk5JTkcpCgogICAgcmV0dXJuICcnCgoKZGVmIHJlbW92ZV9xcihwYXRoKToKICAgIHRyeToKICAgICAgICBpZiBwYXRoOgogICAgICAgICAgICBvc19wYXRoID0geGJtY3Zmcy50cmFuc2xhdGVQYXRoKHBhdGgpIGlmIHBhdGguc3RhcnRzd2l0aCgnc3BlY2lhbDovLycpIGVsc2UgcGF0aAogICAgICAgICAgICBpZiBvcy5wYXRoLmV4aXN0cyhvc19wYXRoKToKICAgICAgICAgICAgICAgIG9zLnJlbW92ZShvc19wYXRoKQogICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICBwYXNzCgoKIyAtLSBUcmFrdCBRUiBkaWFsb2cgd2luZG93IChCYWNrIHRvIGNhbmNlbCkgLSBBQlVLQVJJTSBUT09MUyAtLQpkZWYgZ2V0X3FyX2RpYWxvZyhhZGRvbl9wYXRoKToKICAgICIiIlJldHVybnMgYW4gaW5zdGFuY2Ugb2YgYSBXaW5kb3dYTUxEaWFsb2cgc3ViY2xhc3MgdGhhdCB0cmFja3MgY2FuY2VsLiIiIgogICAgaW1wb3J0IHhibWNndWkKCiAgICBjbGFzcyBfVHJha3RRUkRpYWxvZyh4Ym1jZ3VpLldpbmRvd1hNTERpYWxvZyk6CiAgICAgICAgZGVmIF9faW5pdF9fKHNlbGYsICphcmdzLCAqKmt3YXJncyk6CiAgICAgICAgICAgIHN1cGVyKCkuX19pbml0X18oKQogICAgICAgICAgICBzZWxmLmlzX2NhbmNlbGVkID0gRmFsc2UKCiAgICAgICAgZGVmIG9uQWN0aW9uKHNlbGYsIGFjdGlvbik6CiAgICAgICAgICAgICMgMTAgPSBQUkVWSU9VU19NRU5VIChFU0MpLCA5MiA9IE5BVl9CQUNLLCAxMTAgPSBCQUNLU1BBQ0UKICAgICAgICAgICAgaWYgYWN0aW9uLmdldElkKCkgaW4gKDEwLCA5MiwgMTEwKToKICAgICAgICAgICAgICAgIHNlbGYuaXNfY2FuY2VsZWQgPSBUcnVlCiAgICAgICAgICAgICAgICBzZWxmLmNsb3NlKCkKCiAgICByZXR1cm4gX1RyYWt0UVJEaWFsb2coJ3RyYWt0X2F1dGhfcXIueG1sJywgYWRkb25fcGF0aCwgJ0RlZmF1bHQnLCAnMTA4MGknKQo='
_TMDBH_POLLER_OLD_B64 = 'ICAgIGRlZiBwb2xsZXIoc2VsZik6CgogICAgICAgIHdoaWxlIFRydWU6CgogICAgICAgICAgICBpZiBzZWxmLnhibWNfbW9uaXRvci5hYm9ydFJlcXVlc3RlZCgpOgogICAgICAgICAgICAgICAgc2VsZi5zdGF0ZSA9ICdhYm9ydGVkJwogICAgICAgICAgICAgICAgYnJlYWsKCiAgICAgICAgICAgIGlmIHNlbGYuYXV0aF9kaWFsb2cuaXNjYW5jZWxlZCgpOgogICAgICAgICAgICAgICAgc2VsZi5zdGF0ZSA9ICdhYm9ydGVkJwogICAgICAgICAgICAgICAgYnJlYWsKCiAgICAgICAgICAgIHNlbGYuYXV0aF9kaWFsb2dfdXBkYXRlKCkKCiAgICAgICAgICAgIGlmIHNlbGYuZXhwaXJlc19pbiA8PSBzZWxmLnByb2dyZXNzOgogICAgICAgICAgICAgICAgc2VsZi5zdGF0ZSA9ICdleHBpcmVkJwogICAgICAgICAgICAgICAgYnJlYWsKCiAgICAgICAgICAgIHNlbGYuYXV0aG9yaXphdGlvbiA9IHNlbGYudHJha3RfYXBpLmdldF9hdXRob3Jpc2F0aW9uX3Rva2VuKHNlbGYuZGV2aWNlX2NvZGUpCgogICAgICAgICAgICBpZiBzZWxmLmF1dGhvcml6YXRpb246CiAgICAgICAgICAgICAgICBzZWxmLnN0YXRlID0gJ3N1Y2Nlc3MnCiAgICAgICAgICAgICAgICBicmVhawoKICAgICAgICAgICAgc2VsZi54Ym1jX21vbml0b3Iud2FpdEZvckFib3J0KHNlbGYuaW50ZXJ2YWwpCgogICAgICAgIHNlbGYuYXV0aF9kaWFsb2dfY2xvc2UoKQo='
_TMDBH_POLLER_NEW_B64 = 'ICAgIGRlZiBwb2xsZXIoc2VsZik6CgogICAgICAgICMgLS0gVE1EYkhlbHBlciBUcmFrdCBRUiBBdXRoIHBhdGNoIChieSBBQlVLQVJJTSBUT09MUykgLS0KICAgICAgICBpbXBvcnQgeGJtY2FkZG9uIGFzIF94Ym1jYWRkb24KICAgICAgICBmcm9tIHRtZGJoZWxwZXIubGliLmFwaS50cmFrdC5xcl91dGlscyBpbXBvcnQgbWFrZV9xciwgcmVtb3ZlX3FyLCBnZXRfcXJfZGlhbG9nCgogICAgICAgIHFyX3VybCAgPSAnaHR0cHM6Ly90cmFrdC50di9hY3RpdmF0ZS8nICsgc3RyKHNlbGYudXNlcl9jb2RlKQogICAgICAgIHFyX3BhdGggPSBtYWtlX3FyKHFyX3VybCkKICAgICAgICBhZGRvbl9wYXRoID0gX3hibWNhZGRvbi5BZGRvbigncGx1Z2luLnZpZGVvLnRoZW1vdmllZGIuaGVscGVyJykuZ2V0QWRkb25JbmZvKCdwYXRoJykKCiAgICAgICAgcXJfZGlhbG9nID0gZ2V0X3FyX2RpYWxvZyhhZGRvbl9wYXRoKQogICAgICAgIHFyX2RpYWxvZy5zaG93KCkKICAgICAgICBxcl9kaWFsb2cuc2V0UHJvcGVydHkoJ3VzZXJfY29kZScsICAgICAgc3RyKHNlbGYudXNlcl9jb2RlKSkKICAgICAgICBxcl9kaWFsb2cuc2V0UHJvcGVydHkoJ3FyX2ltYWdlJywgICAgICAgcXJfcGF0aCkKICAgICAgICBxcl9kaWFsb2cuc2V0UHJvcGVydHkoJ3Byb2dyZXNzX3dpZHRoJywgJzUzMCcpCiAgICAgICAgcXJfZGlhbG9nLnNldFByb3BlcnR5KCdleHBpcmVzX2xhYmVsJywgICdFeHBpcmVzIGluICVzcycgJSBpbnQoc2VsZi5leHBpcmVzX2luKSkKCiAgICAgICAgdHJ5OgogICAgICAgICAgICB3aGlsZSBUcnVlOgoKICAgICAgICAgICAgICAgIGlmIHNlbGYueGJtY19tb25pdG9yLmFib3J0UmVxdWVzdGVkKCk6CiAgICAgICAgICAgICAgICAgICAgc2VsZi5zdGF0ZSA9ICdhYm9ydGVkJwogICAgICAgICAgICAgICAgICAgIGJyZWFrCgogICAgICAgICAgICAgICAgaWYgZ2V0YXR0cihxcl9kaWFsb2csICdpc19jYW5jZWxlZCcsIEZhbHNlKToKICAgICAgICAgICAgICAgICAgICBzZWxmLnN0YXRlID0gJ2Fib3J0ZWQnCiAgICAgICAgICAgICAgICAgICAgYnJlYWsKCiAgICAgICAgICAgICAgICBzZWxmLnByb2dyZXNzICs9IHNlbGYuaW50ZXJ2YWwKICAgICAgICAgICAgICAgIF9yZW1haW5pbmcgPSBtYXgoaW50KHNlbGYuZXhwaXJlc19pbikgLSBzZWxmLnByb2dyZXNzLCAwKQogICAgICAgICAgICAgICAgX3dpZHRoID0gaW50KGZsb2F0KF9yZW1haW5pbmcgKiA1MzApIC8gc2VsZi5leHBpcmVzX2luKSBpZiBzZWxmLmV4cGlyZXNfaW4gZWxzZSAwCiAgICAgICAgICAgICAgICBxcl9kaWFsb2cuc2V0UHJvcGVydHkoJ3Byb2dyZXNzX3dpZHRoJywgc3RyKF93aWR0aCkpCiAgICAgICAgICAgICAgICBxcl9kaWFsb2cuc2V0UHJvcGVydHkoJ2V4cGlyZXNfbGFiZWwnLCAgJ0V4cGlyZXMgaW4gJXNzJyAlIF9yZW1haW5pbmcpCgogICAgICAgICAgICAgICAgaWYgc2VsZi5leHBpcmVzX2luIDw9IHNlbGYucHJvZ3Jlc3M6CiAgICAgICAgICAgICAgICAgICAgc2VsZi5zdGF0ZSA9ICdleHBpcmVkJwogICAgICAgICAgICAgICAgICAgIGJyZWFrCgogICAgICAgICAgICAgICAgc2VsZi5hdXRob3JpemF0aW9uID0gc2VsZi50cmFrdF9hcGkuZ2V0X2F1dGhvcmlzYXRpb25fdG9rZW4oc2VsZi5kZXZpY2VfY29kZSkKCiAgICAgICAgICAgICAgICBpZiBzZWxmLmF1dGhvcml6YXRpb246CiAgICAgICAgICAgICAgICAgICAgc2VsZi5zdGF0ZSA9ICdzdWNjZXNzJwogICAgICAgICAgICAgICAgICAgIGJyZWFrCgogICAgICAgICAgICAgICAgc2VsZi54Ym1jX21vbml0b3Iud2FpdEZvckFib3J0KHNlbGYuaW50ZXJ2YWwpCiAgICAgICAgZmluYWxseToKICAgICAgICAgICAgdHJ5OgogICAgICAgICAgICAgICAgcXJfZGlhbG9nLmNsb3NlKCkKICAgICAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICAgICAgICAgIHBhc3MKICAgICAgICAgICAgZGVsIHFyX2RpYWxvZwogICAgICAgICAgICByZW1vdmVfcXIocXJfcGF0aCkKCiAgICAgICAgc2VsZi5hdXRoX2RpYWxvZ19yb3V0ZSgpCiAgICAgICAgIyAtLSBlbmQgVE1EYkhlbHBlciBUcmFrdCBRUiBBdXRoIHBhdGNoIC0tCg=='


# TMDbHelper info.py - the Certification row is selected with iso_country=? where
# iso_country is the last 2 chars of the TMDbHelper language setting. With ar-SA that
# is 'SA', and TMDb carries almost no Saudi certifications, so mpaa came back empty for
# nearly every movie and show. TMDbHelper already caches EVERY country's certification
# in the same table, so the US value is present locally - only the WHERE clause hid it.
_TMDBH_CERTFALLBACK_OLD_B64 = 'Y2xhc3MgQ2VydGlmaWNhdGlvbihJdGVtRGV0YWlsc0xpc3QpOgogICAgdGFibGUgPSAnY2VydGlmaWNhdGlvbicKICAgIGtleXMgPSB0dXBsZShDRVJUSUZJQ0FUSU9OX0NPTFVNTlMua2V5cygpKQogICAgY29uZGl0aW9ucyA9ICdwYXJlbnRfaWQ9PyBBTkQgaXNvX2NvdW50cnk9PyBBTkQgbmFtZSBJUyBOT1QgTlVMTCBBTkQgbmFtZSAhPSAiIiBPUkRFUiBCWSBJRk5VTEwocmVsZWFzZV9kYXRlLCAiOTk5OS05OS05OSIpIEFTQyBMSU1JVCAxJyAgIyBXSEVSRSBjb25kaXRpb25zCiAgICBjb25mbGljdF9jb25zdHJhaW50ID0gJ2lzb19jb3VudHJ5LCBpc29fbGFuZ3VhZ2UsIHJlbGVhc2VfZGF0ZSwgcmVsZWFzZV90eXBlLCBwYXJlbnRfaWQnCgogICAgQHByb3BlcnR5CiAgICBkZWYgdmFsdWVzKHNlbGYpOiAgIyBXSEVSRSBjb25kaXRpb25zIHZhbHVlcyBmb3IgPwogICAgICAgIHJldHVybiAoc2VsZi5wYXJlbnRfaWQsIHNlbGYuY29tbW9uX2FwaXMudG1kYl9hcGkuaXNvX2NvdW50cnkpCg=='
_TMDBH_CERTFALLBACK_NEW_B64 = 'Y2xhc3MgQ2VydGlmaWNhdGlvbihJdGVtRGV0YWlsc0xpc3QpOgogICAgIyAtLSBVU0EgY2VydGlmaWNhdGlvbiBmYWxsYmFjayAoYnkgQUJVS0FSSU0gVE9PTFMpIC0tCiAgICB0YWJsZSA9ICdjZXJ0aWZpY2F0aW9uJwogICAga2V5cyA9IHR1cGxlKENFUlRJRklDQVRJT05fQ09MVU1OUy5rZXlzKCkpCiAgICBjb25kaXRpb25zID0gJ3BhcmVudF9pZD0/IEFORCBpc29fY291bnRyeSBJTiAoPywgIlVTIikgQU5EIG5hbWUgSVMgTk9UIE5VTEwgQU5EIG5hbWUgIT0gIiIgT1JERVIgQlkgaXNvX2NvdW50cnk9PyBERVNDLCBJRk5VTEwocmVsZWFzZV9kYXRlLCAiOTk5OS05OS05OSIpIEFTQyBMSU1JVCAxJyAgIyBXSEVSRSBjb25kaXRpb25zCiAgICBjb25mbGljdF9jb25zdHJhaW50ID0gJ2lzb19jb3VudHJ5LCBpc29fbGFuZ3VhZ2UsIHJlbGVhc2VfZGF0ZSwgcmVsZWFzZV90eXBlLCBwYXJlbnRfaWQnCgogICAgQHByb3BlcnR5CiAgICBkZWYgdmFsdWVzKHNlbGYpOiAgIyBXSEVSRSBjb25kaXRpb25zIHZhbHVlcyBmb3IgPwogICAgICAgIGlzb19jb3VudHJ5ID0gc2VsZi5jb21tb25fYXBpcy50bWRiX2FwaS5pc29fY291bnRyeQogICAgICAgIHJldHVybiAoc2VsZi5wYXJlbnRfaWQsIGlzb19jb3VudHJ5LCBpc29fY291bnRyeSkK'


# TMDbHelper ItemDetailsDatabase - genre language refresh (see the PATCHES entry).
_TMDBH_GENRE_LANG_BLOCK_V1 = (
    "\n"
    "    # -- TMDbHelper genre language refresh (by ABUKARIM TOOLS) --\n"
    "    # Genre rows carry no language and are never overwritten, so after a\n"
    "    # language change they stay in the old language. Clear them once and\n"
    "    # expire their items so they are refetched in the current language.\n"
    "    def create_database(self):\n"
    "        connection = super().create_database()\n"
    "        try:\n"
    "            self._abk_genre_language_refresh()\n"
    "        except Exception as error:\n"
    "            self.kodi_log(f'CACHE: ABK genre language refresh failed: {error}', 1)\n"
    "        return connection\n"
    "\n"
    "    def _abk_genre_language_refresh(self):\n"
    "        import sqlite3\n"
    "        from tmdbhelper.lib.addon.plugin import get_language\n"
    "        language = get_language() or 'en-US'\n"
    "        con = sqlite3.connect(self._db_file, timeout=self._db_timeout)\n"
    "        try:\n"
    "            with con:\n"
    "                con.execute('CREATE TABLE IF NOT EXISTS abk_meta(key TEXT PRIMARY KEY, value TEXT)')\n"
    "                row = con.execute(\"SELECT value FROM abk_meta WHERE key='genre_language'\").fetchone()\n"
    "                if row and row[0] == language:\n"
    "                    return\n"
    "                con.execute('UPDATE baseitem SET expiry=0 WHERE id IN (SELECT parent_id FROM genre)')\n"
    "                cleared = con.execute('DELETE FROM genre').rowcount\n"
    "                con.execute(\"INSERT OR REPLACE INTO abk_meta(key, value) VALUES ('genre_language', ?)\", (language, ))\n"
    "        finally:\n"
    "            con.close()\n"
    "        self.kodi_log(f'CACHE: ABK genre language refresh -> {language} ({cleared} genre rows cleared)', 1)\n"
)


# v2 (3.4.5): new sentinel + stamp key 'genre_language_v2' so boxes that ran v1
# while the global genre list (ItemQueries.db) was still English flush once more.
_TMDBH_GENRE_LANG_BLOCK = (
    _TMDBH_GENRE_LANG_BLOCK_V1
    .replace('# -- TMDbHelper genre language refresh (by ABUKARIM TOOLS) --',
             '# -- TMDbHelper genre language refresh v2 (by ABUKARIM TOOLS) --')
    .replace("key='genre_language'", "key='genre_language_v2'")
    .replace("VALUES ('genre_language', ?)", "VALUES ('genre_language_v2', ?)")
)

# TMDbHelper FindQueriesDatabase (ItemQueries.db) - the global genre list that
# every item's genre NAMES are mapped from. It has no language column either and
# is reused until its expiry, so it can sit in English under ar-SA.
_TMDBH_GENRE_LIST_LANG_BLOCK = (
    "\n"
    "    # -- TMDbHelper genre list language refresh (by ABUKARIM TOOLS) --\n"
    "    # The global genre list is cached without a language. When the language\n"
    "    # changes (or no stamp yet) drop it so it is refetched in the current one.\n"
    "    def create_database(self):\n"
    "        connection = super().create_database()\n"
    "        try:\n"
    "            self._abk_genre_list_language_refresh()\n"
    "        except Exception as error:\n"
    "            self.kodi_log(f'CACHE: ABK genre list language refresh failed: {error}', 1)\n"
    "        return connection\n"
    "\n"
    "    def _abk_genre_list_language_refresh(self):\n"
    "        import sqlite3\n"
    "        from tmdbhelper.lib.addon.plugin import get_language\n"
    "        language = get_language() or 'en-US'\n"
    "        con = sqlite3.connect(self._db_file, timeout=self._db_timeout)\n"
    "        try:\n"
    "            with con:\n"
    "                con.execute('CREATE TABLE IF NOT EXISTS abk_meta(key TEXT PRIMARY KEY, value TEXT)')\n"
    "                row = con.execute(\"SELECT value FROM abk_meta WHERE key='genre_list_language'\").fetchone()\n"
    "                if row and row[0] == language:\n"
    "                    return\n"
    "                cleared = con.execute('DELETE FROM genres').rowcount\n"
    "                con.execute(\"DELETE FROM expiry WHERE id='genres'\")\n"
    "                con.execute(\"INSERT OR REPLACE INTO abk_meta(key, value) VALUES ('genre_list_language', ?)\", (language, ))\n"
    "        finally:\n"
    "            con.close()\n"
    "        self.kodi_log(f'CACHE: ABK genre list language refresh -> {language} ({cleared} genres cleared)', 1)\n"
)


# v3 (4.8.43) of both 6.x genre refreshes. kodi.log 2026-11-12 (AM6B, TMDbHelper
# 6.21.5): home widgets waited ~90 s at boot. FindQueriesDatabase (ItemQueries.db)
# never commits its init connection, so its schema step (DELETE FROM expiry ...,
# PRAGMA user_version) leaves a write transaction open on the connection that
# create_database() returns. v1 then opened a SECOND connection with the 60 s
# timeout and waited on that lock - its own - inside TMDbHelper's init mutex:
# 60 s per process, the stamp was never written, and every widget process
# tried again. v3: commit the init connection first, do the refresh on that same
# connection with a 2 s busy timeout, and only once per Kodi session and
# language (Home window property). A locked database is skipped, not waited on.
_TMDBH_GENRE_REFRESH_V3_TMPL = """
    # -- TMDbHelper __TITLE__ v3 (by ABUKARIM TOOLS) --
    # Genres are cached without a language, so after a language change they
    # stay in the old one. Once per Kodi session and language, drop them so
    # they are refetched. Runs on TMDbHelper's own init connection (committed
    # first) with a 2 s lock timeout: a busy database is skipped, never waited on.
    def create_database(self):
        connection = super().create_database()
        if connection is None:
            return connection
        try:
            connection.commit()
            self.__METHOD__(connection)
        except Exception as error:
            self.kodi_log(f'CACHE: ABK __TITLE__ skipped: {error}', 1)
        return connection

    def __METHOD__(self, connection):
        from tmdbhelper.lib.addon.plugin import get_language
        language = get_language() or 'en-US'
        prop = '__PROP__'
        if self.get_window_property(prop) == language:
            return
        self.set_window_property(prop, language)
        cleared = 0
        connection.execute('PRAGMA busy_timeout = 2000')
        try:
            with connection:
                connection.execute('CREATE TABLE IF NOT EXISTS abk_meta(key TEXT PRIMARY KEY, value TEXT)')
                row = connection.execute("SELECT value FROM abk_meta WHERE key='__KEY__'").fetchone()
                if not row or row[0] != language:
__WORK__                    connection.execute("INSERT OR REPLACE INTO abk_meta(key, value) VALUES ('__KEY__', ?)", (language, ))
        finally:
            connection.execute(f'PRAGMA busy_timeout = {int(self._db_timeout * 1000)}')
        if cleared:
            self.kodi_log(f'CACHE: ABK __TITLE__ -> {language} ({cleared} rows cleared)', 1)
"""

_TMDBH_GENRE_LANG_BLOCK_V3 = (
    _TMDBH_GENRE_REFRESH_V3_TMPL
    .replace('__TITLE__', 'genre language refresh')
    .replace('__METHOD__', '_abk_genre_language_refresh')
    .replace('__PROP__', 'ABK.GenreLanguage6.Checked')
    .replace('__KEY__', 'genre_language_v2')   # keep the v2 stamp: no extra flush
    .replace('__WORK__',
             "                    connection.execute('UPDATE baseitem SET expiry=0 WHERE id IN (SELECT parent_id FROM genre)')\n"
             "                    cleared = connection.execute('DELETE FROM genre').rowcount\n")
)

_TMDBH_GENRE_LIST_LANG_BLOCK_V3 = (
    _TMDBH_GENRE_REFRESH_V3_TMPL
    .replace('__TITLE__', 'genre list language refresh')
    .replace('__METHOD__', '_abk_genre_list_language_refresh')
    .replace('__PROP__', 'ABK.GenreListLanguage6.Checked')
    .replace('__KEY__', 'genre_list_language')  # keep the v1 stamp: no extra flush
    .replace('__WORK__',
             "                    cleared = connection.execute('DELETE FROM genres').rowcount\n"
             "                    connection.execute(\"DELETE FROM expiry WHERE id='genres'\")\n")
)

# v4 (4.12.45): same code as v3, NEW stamp keys, so every box flushes once more.
# 2026-11-24 AM9 kodi.log + screenshot: plot/title Arabic but genres English
# ("Thriller / Mystery / Comedy"). Item genre names are mapped from the global
# genre list (ItemQueries.db) at fetch time. On boxes where the v1/v2 list
# refresh hung on its own lock (4.8.43), the item refresh had already stamped
# ar-SA and refilled its genre rows from the still-English list; v3 then fixed
# the list but kept the old stamps, so those English rows were never flushed.
_TMDBH_GENRE_LANG_BLOCK_V4 = (
    _TMDBH_GENRE_LANG_BLOCK_V3
    .replace('genre language refresh v3 (by', 'genre language refresh v4 (by')
    .replace("'genre_language_v2'", "'genre_language_v3'")
    .replace('ABK.GenreLanguage6.Checked', 'ABK.GenreLanguage6v4.Checked')
)
_TMDBH_GENRE_LIST_LANG_BLOCK_V4 = (
    _TMDBH_GENRE_LIST_LANG_BLOCK_V3
    .replace('genre list language refresh v3 (by', 'genre list language refresh v4 (by')
    .replace("'genre_list_language'", "'genre_list_language_v2'")
    .replace('ABK.GenreListLanguage6.Checked', 'ABK.GenreListLanguage6v4.Checked')
)

# v5 (4.12.46): v3/v4 NEVER RAN on TMDbHelper 6.22.x. There, Database.create_database()
# opens its connection in `with closing(...)` (autocommit) and returns None, so
# the v3 body hit `if connection is None: return` every time. kodi.log
# 2026-11-25 (Mac, 6.22.7, AB Tools 4.12.45): v4 in place, genres still English.
# v5 does not use the return value: after TMDbHelper's own init (its connection
# already closed, nothing left open) it opens its own connection with a 2 s
# busy timeout. Runs once per Kodi session and language; stamps stay v4's keys,
# which were never written, so every box flushes exactly once.
_TMDBH_GENRE_REFRESH_V5_TMPL = """
    # -- TMDbHelper __TITLE__ v5 (by ABUKARIM TOOLS) --
    # Genres are cached without a language, so after a language change they
    # stay in the old one. Once per Kodi session and language, drop them so
    # they are refetched. Own connection, 2 s lock timeout: a busy database is
    # skipped until the next session, never waited on.
    def create_database(self):
        connection = super().create_database()
        try:
            self.__METHOD__()
        except Exception as error:
            self.kodi_log(f'CACHE: ABK __TITLE__ skipped: {error}', 1)
        return connection

    def __METHOD__(self):
        import sqlite3
        from tmdbhelper.lib.addon.plugin import get_language
        language = get_language() or 'en-US'
        prop = '__PROP__'
        if self.get_window_property(prop) == language:
            return
        self.set_window_property(prop, language)
        cleared = 0
        con = sqlite3.connect(self._db_file, timeout=2)
        try:
            with con:
                con.execute('CREATE TABLE IF NOT EXISTS abk_meta(key TEXT PRIMARY KEY, value TEXT)')
                row = con.execute("SELECT value FROM abk_meta WHERE key='__KEY__'").fetchone()
                if not row or row[0] != language:
__WORK__                    con.execute("INSERT OR REPLACE INTO abk_meta(key, value) VALUES ('__KEY__', ?)", (language, ))
        finally:
            con.close()
        if cleared:
            self.kodi_log(f'CACHE: ABK __TITLE__ -> {language} ({cleared} rows cleared)', 1)
"""

_TMDBH_GENRE_LANG_BLOCK_V5 = (
    _TMDBH_GENRE_REFRESH_V5_TMPL
    .replace('__TITLE__', 'genre language refresh')
    .replace('__METHOD__', '_abk_genre_language_refresh')
    .replace('__PROP__', 'ABK.GenreLanguage6v5.Checked')
    .replace('__KEY__', 'genre_language_v3')
    .replace('__WORK__',
             "                    con.execute('UPDATE baseitem SET expiry=0 WHERE id IN (SELECT parent_id FROM genre)')\n"
             "                    cleared = con.execute('DELETE FROM genre').rowcount\n")
)

_TMDBH_GENRE_LIST_LANG_BLOCK_V5 = (
    _TMDBH_GENRE_REFRESH_V5_TMPL
    .replace('__TITLE__', 'genre list language refresh')
    .replace('__METHOD__', '_abk_genre_list_language_refresh')
    .replace('__PROP__', 'ABK.GenreListLanguage6v5.Checked')
    .replace('__KEY__', 'genre_list_language_v2')
    .replace('__WORK__',
             "                    cleared = con.execute('DELETE FROM genres').rowcount\n"
             "                    con.execute(\"DELETE FROM expiry WHERE id='genres'\")\n")
)

# Stock file, or one carrying any earlier ABK block (v1 / v2): the class line
# plus the old block, up to its success log line, is replaced by v3.
_TMDBH_GENRE_V3_PATTERN = (
    r"(    cache_filename = [\"']__DB__\.db[\"'][ \t]*\r?\n)"
    r"(?:\r?\n    # -- TMDbHelper __TITLE__(?: v[234])? \(by ABUKARIM TOOLS\) --\r?\n"
    r"[\s\S]*?ABK __TITLE__ -> [^\n]*\n)?"
)







# AF3 50.11.x: the Trailer button's include, restored (3.4.15). See the PATCHES
# entry for Includes_Actions.xml. Link: the item's own trailer, else
# TMDbHelper's, else 'abk://lookup' (trailer_play.py then searches by id).
_AF3_SELECT_TRAILER_BLOCK = (
    '    <!-- ABUKARIM: trailer source (AF3 50.11 dropped this include) -->\n'
    '    <variable name="ABK_Trailer_Link">\n'
    '        <value condition="!String.IsEmpty(ListItem.Trailer)">$INFO[ListItem.Trailer]</value>\n'
    '        <value condition="!String.IsEmpty(Container.ListItem.Trailer)">$INFO[Container.ListItem.Trailer]</value>\n'
    '        <value condition="!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.Trailer))">$INFO[Window(Home).Property(TMDbHelper.ListItem.Trailer)]</value>\n'
    '        <value condition="!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.base_trailer))">$INFO[Window(Home).Property(TMDbHelper.ListItem.base_trailer)]</value>\n'
    '        <value>abk://lookup</value>\n'
    '    </variable>\n'
    '    <variable name="ABK_Trailer_Title">\n'
    '        <value condition="!String.IsEmpty(ListItem.TVShowTitle)">$INFO[ListItem.TVShowTitle]</value>\n'
    '        <value condition="!String.IsEmpty(ListItem.Title)">$INFO[ListItem.Title]</value>\n'
    '        <value condition="!String.IsEmpty(Container.ListItem.TVShowTitle)">$INFO[Container.ListItem.TVShowTitle]</value>\n'
    '        <value condition="!String.IsEmpty(Container.ListItem.Title)">$INFO[Container.ListItem.Title]</value>\n'
    '        <value condition="!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.TVShowTitle))">$INFO[Window(Home).Property(TMDbHelper.ListItem.TVShowTitle)]</value>\n'
    '        <value>$INFO[Window(Home).Property(TMDbHelper.ListItem.Title)]</value>\n'
    '    </variable>\n'
    '    <include name="Action_SelectTrailerSource_OnClick">\n'
    '        <onclick>SetProperty(PlayTrailerItems,$VAR[Path_VideoInfo_Trailers],Home)</onclick>\n'
    '        <onclick>SetProperty(PlayTrailerTitle,$ESCVAR[ABK_Trailer_Title],Home)</onclick>\n'
    '        <onclick>SetProperty(PlayTrailer,$ESCVAR[ABK_Trailer_Link],Home)</onclick>\n'
    '        <onclick>ActivateWindow(1123)</onclick>\n'
    '    </include>\n'
    '\n'
)

# ---------------------------------------------------------------------------
ADDON_NAME  = 'ABUKARIM TOOLS'
HOME        = xbmcvfs.translatePath('special://home/')
ADDONS_DIR  = os.path.join(HOME, 'addons')


def _resolve_addon_dir(addon_id):
    """Folder of an installed add-on, filesystem FIRST.

    3.1.0.12: every sweep used to call xbmcaddon.Addon(<other id>) once per
    patch entry. On Kodi 22 / Python 3.14 (with a broken Addons33.db) that call
    can block inside Kodi's addon manager while holding the Python GIL, which
    freezes every Python add-on at once - the sweep stopped dead after the
    first dexworld entry and the ABUKARIM menu never opened. The standard
    addons/ folder answers in almost every case without touching Kodi; the
    registry is only asked when the folder is absent (portable/non-default
    installs), and a miss is cached for the session.
    """
    local = os.path.join(ADDONS_DIR, addon_id)
    if os.path.isdir(local):
        return local
    if addon_id in _REGISTRY_MISSES:
        return None
    # Silent pre-check: never ask the registry about an id Kodi doesn't know
    # (that call logs "EXCEPTION: Unknown addon id" C++-side).
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % addon_id):
        _REGISTRY_MISSES.add(addon_id)
        return None
    try:
        import xbmcaddon
        path = xbmcvfs.translatePath(xbmcaddon.Addon(addon_id).getAddonInfo('path'))
        if path and os.path.isdir(path):
            return path
    except Exception:
        pass
    _REGISTRY_MISSES.add(addon_id)
    return None


_REGISTRY_MISSES = set()
ADDON_DATA  = xbmcvfs.translatePath('special://profile/addon_data/')

DIALOG      = xbmcgui.Dialog()

# ---------------------------------------------------------------------------
# Patch definitions
# Each entry:
#   addon_id   – folder name under kodi/addons/
#   rel_path   – path to target file relative to addon root
#   old        – exact string to replace
#   new        – replacement string
#   description – shown to user in notifications
# ---------------------------------------------------------------------------

# ── RedLight volume auto-drop kill (by ABUKARIM TOOLS) ──
# RedLight's volume_checker() runs on every playback start and clamps Kodi's player
# volume to redlight.playback.volumecheck_percent (default '50').  On Kodi's
# 0 dB .. -60 dB scale SetVolume(50) lands on -30 dB, so every title starts half
# volume.  The only opt-out is an internal property (volumecheck_enabled) with no
# settings-screen exposure.  Replace the body with an immediate `return`.
_REDLIGHT_VOLCHECKER_OLD_B64 = 'ZGVmIHZvbHVtZV9jaGVja2VyKCk6DQoJIyAwJSA9PSAtNjBkYiwgMTAwJSA9PSAwZGINCgl0cnk6DQoJCWlmIGdldF9wcm9wZXJ0eSgncmVkbGlnaHQucGxheWJhY2sudm9sdW1lY2hlY2tfZW5hYmxlZCcpID09ICdmYWxzZScgb3IgZ2V0X3Zpc2liaWxpdHkoJ1BsYXllci5NdXRlZCcpOiByZXR1cm4NCgkJZnJvbSBtb2R1bGVzLnV0aWxzIGltcG9ydCBzdHJpbmdfYWxwaGFudW1fdG9fbnVtDQoJCW1heF92b2x1bWUgPSBtaW4oaW50KGdldF9wcm9wZXJ0eSgncmVkbGlnaHQucGxheWJhY2sudm9sdW1lY2hlY2tfcGVyY2VudCcpIG9yICc1MCcpLCAxMDApDQoJCWlmIGludCgxMDAgLSAoZmxvYXQoc3RyaW5nX2FscGhhbnVtX3RvX251bShnZXRfaW5mb2xhYmVsKCdQbGF5ZXIuVm9sdW1lJykuc3BsaXQoJy4nKVswXSkpLzYwKSoxMDApID4gbWF4X3ZvbHVtZTogZXhlY3V0ZV9idWlsdGluKCdTZXRWb2x1bWUoJWQpJyAlIG1heF92b2x1bWUpDQoJZXhjZXB0OiBwYXNzDQo='
_REDLIGHT_VOLCHECKER_NEW_B64 = 'ZGVmIHZvbHVtZV9jaGVja2VyKCk6DQoJIyAtLSBSZWRMaWdodCB2b2x1bWUgYXV0by1kcm9wIGRpc2FibGVkIChieSBBQlVLQVJJTSBUT09MUykgLS0NCglyZXR1cm4NCg=='

# ── TMDbHelper Fenlight player (3.2.55) ──
# 3.4.48: "Search All" - one stream list from every add-on (resources/lib/ab_search.py)
_AB_SEARCH_PLAYER_JSON = '{\n    "name": "AB Search All",\n    "plugin": "plugin.program.abukarimtools",\n    "priority": 30,\n    "is_resolvable": false,\n    "play_movie": "executebuiltin://RunPlugin(\\"plugin://plugin.program.abukarimtools/?mode=ab_search&media_type=movie&tmdb_id={id}&imdb={imdb}&year={year}&premiered={premiered}&title={title}\\")",\n    "play_episode": "executebuiltin://RunPlugin(\\"plugin://plugin.program.abukarimtools/?mode=ab_search&media_type=episode&tmdb_id={tmdb}&imdb={imdb}&tvdb={tvdb}&season={season}&episode={episode}&year={year}&premiered={firstaired}&showname={showname}&title={title}\\")"\n}\n'
AB_SEARCH_PLAYER = os.path.join('players', 'abukarim.search_all.json')
_FENLIGHT_PLAYER_JSON = '{\n    "name": "Fenlight",\n    "plugin": "plugin.video.fenlight",\n    "priority": 40,\n    "is_resolvable": false,\n    "play_movie": "executebuiltin://RunPlugin(\\"plugin://plugin.video.fenlight/?mode=playback.media&media_type=movie&query={name}&year={year}&poster={poster}&title={title}&tmdb_id={id}&autoplay=false\\")",\n    "play_episode": "executebuiltin://RunPlugin(\\"plugin://plugin.video.fenlight/?mode=playback.media&media_type=episode&query={showname}&year={year}&season={season}&episode={episode}&ep_name={title}&tmdb_id={tmdb}&premiered={firstaired}&autoplay=false\\")"\n}\n'
# 4.6.29: AB Scrapers' own TMDbHelper player (script.module.abscrapers
# resources/abscrapers.select.json, 1.1.2): AIOStreams via action=MediaPlay.
_ABSCRAPERS_PLAYER_JSON = (
    '{\n'
    '  "name": "AB Scrapers (AIOStreams)",\n'
    '  "plugin": "script.module.abscrapers",\n'
    '  "api_language": "en-US",\n'
    '  "priority": 100,\n'
    '  "is_resolvable": "false",\n'
    '  "assert": {\n'
    '    "search_movie": ["imdb"],\n'
    '    "search_episode": ["imdb", "season", "episode"]\n'
    '  },\n'
    '  "play_movie": "executebuiltin://RunPlugin(plugin://script.module.abscrapers/?action=MediaPlay&mediatype=movie&imdb_id={imdb})",\n'
    '  "play_episode": "executebuiltin://RunPlugin(plugin://script.module.abscrapers/?action=MediaPlay&mediatype=episode&imdb_id={imdb}&season={season}&episode={episode})"\n'
    '}\n'
)

# 4.6.32: plugin.video.aiostreams' own TMDbHelper player (resources/players/
# aiostreams.json, 1.0.0) - same file name its "Install TMDbHelper players"
# button writes, plus "disabled": "false" so TMDbHelper lists it even after it
# was switched off in "Configure players" (activated).
_AIOSTREAMS_PLAYER_JSON = (
    '{\n'
    '    "name": "AIOStreams",\n'
    '    "plugin": "plugin.video.aiostreams",\n'
    '    "priority": 200,\n'
    '    "is_resolvable": "true",\n'
    '    "disabled": "false",\n'
    '    "assert": {\n'
    '        "play_movie": ["imdb"],\n'
    '        "play_episode": ["imdb", "season", "episode"]\n'
    '    },\n'
    '    "play_movie": "plugin://plugin.video.aiostreams/?action=play&type=movie&id={imdb}&title={title_url}",\n'
    '    "play_episode": "plugin://plugin.video.aiostreams/?action=play&type=series&id={imdb}:{season}:{episode}&title={showname_url}"\n'
    '}\n'
)

# ── Fenlight resolve handoff block (3.2.54, v2) ──
# The "already resolved" set lives in the player module's globals: Kodi's
# xbmc.Player subclasses do not accept class attributes.
_FENLIGHT_HANDOFF_V2 = (
    "\t\t# -- Fenlight resolve handoff v2 (by ABUKARIM TOOLS) --\r\n"
    "\t\t_abk_handed = False\r\n"
    "\t\ttry:\r\n"
    "\t\t\timport sys as _abk_sys, xbmcplugin as _abk_xp\r\n"
    "\t\t\t_abk_h = int(_abk_sys.argv[1]) if len(_abk_sys.argv) > 1 else -1\r\n"
    "\t\t\t_abk_done = globals().setdefault('_ABK_RESOLVED', set())\r\n"
    "\t\t\tif _abk_h >= 0 and _abk_h not in _abk_done:\r\n"
    "\t\t\t\t_abk_done.add(_abk_h)\r\n"
    "\t\t\t\t_abk_xp.setResolvedUrl(_abk_h, True, listing)\r\n"
    "\t\t\t\t_abk_handed = True\r\n"
    "\t\texcept Exception as _abk_e:\r\n"
    "\t\t\t_abk_handed = False\r\n"
    "\t\t\ttry: __import__('xbmc').log('[AbukarimTools] Fenlight handoff failed: %r' % (_abk_e,), 2)\r\n"
    "\t\t\texcept Exception: pass\r\n"
    "\t\tif not _abk_handed: self.play(self.url)\r\n"
)

# ── Fenlight volume auto-drop kill (by ABUKARIM TOOLS) ──
# Fenlight ships the same volume_checker() as RedLight: it runs on every playback
# start and clamps Kodi's player volume to fenlight.playback.volumecheck_percent
# (default '50').  On Kodi's 0 dB .. -60 dB scale SetVolume(50) lands on -30 dB, so
# every title starts at half volume.  Same treatment: replace the body with `return`.
_FENLIGHT_VOLCHECKER_OLD_B64 = 'ZGVmIHZvbHVtZV9jaGVja2VyKCk6DQoJIyAwJSA9PSAtNjBkYiwgMTAwJSA9PSAwZGINCgl0cnk6DQoJCWlmIGdldF9wcm9wZXJ0eSgnZmVubGlnaHQucGxheWJhY2sudm9sdW1lY2hlY2tfZW5hYmxlZCcpID09ICdmYWxzZScgb3IgZ2V0X3Zpc2liaWxpdHkoJ1BsYXllci5NdXRlZCcpOiByZXR1cm4NCgkJZnJvbSBtb2R1bGVzLnV0aWxzIGltcG9ydCBzdHJpbmdfYWxwaGFudW1fdG9fbnVtDQoJCW1heF92b2x1bWUgPSBtaW4oaW50KGdldF9wcm9wZXJ0eSgnZmVubGlnaHQucGxheWJhY2sudm9sdW1lY2hlY2tfcGVyY2VudCcpIG9yICc1MCcpLCAxMDApDQoJCWlmIGludCgxMDAgLSAoZmxvYXQoc3RyaW5nX2FscGhhbnVtX3RvX251bShnZXRfaW5mb2xhYmVsKCdQbGF5ZXIuVm9sdW1lJykuc3BsaXQoJy4nKVswXSkpLzYwKSoxMDApID4gbWF4X3ZvbHVtZTogZXhlY3V0ZV9idWlsdGluKCdTZXRWb2x1bWUoJWQpJyAlIG1heF92b2x1bWUpDQoJZXhjZXB0OiBwYXNzDQo='
_FENLIGHT_VOLCHECKER_NEW_B64 = 'ZGVmIHZvbHVtZV9jaGVja2VyKCk6DQoJIyAtLSBGZW5saWdodCB2b2x1bWUgYXV0by1kcm9wIGRpc2FibGVkIChieSBBQlVLQVJJTSBUT09MUykgLS0NCglyZXR1cm4NCg=='


# ── a4kSubtitles: UTF-8-first decode (by ABUKARIM TOOLS) ──
# a4kSubtitles' download.py __postprocess() re-decodes every subtitle. With
# general.use_chardet ON (the default), an Arabic sub rarely chardet-detects at
# confidence 1.0 / matching lang, so `encoding` stays empty and the code falls
# back to the hardcoded code_pages table -> cp1256 for 'ar'/'ara'. But
# OpenSubtitles.com serves Arabic subs ALREADY as UTF-8, so decoding those bytes
# as cp1256 turns every Arabic glyph into mojibake, then re-saves it as UTF-8 —
# baking in the corruption. (The standalone OpenSubtitles.com addon just writes
# the raw bytes, which is why the same sub looks correct there.) Fix: try UTF-8
# first and only fall back to the legacy code page when UTF-8 actually fails, so
# genuinely-legacy cp1256 files still convert while UTF-8 files are left intact.
_A4KSUBS_DECODE_OLD_B64 = 'ICAgICAgICAgICAgaWYgbm90IGVuY29kaW5nOgogICAgICAgICAgICAgICAgZW5jb2RpbmcgPSBjb3JlLnV0aWxzLmNvZGVfcGFnZXMuZ2V0KGxhbmdfY29kZSwgY29yZS51dGlscy5kZWZhdWx0X2VuY29kaW5nKQoKICAgICAgICAgICAgdGV4dCA9IHRleHRfYnl0ZXMuZGVjb2RlKGVuY29kaW5nKQ=='
_A4KSUBS_DECODE_NEW_B64 = 'ICAgICAgICAgICAgaWYgbm90IGVuY29kaW5nOgogICAgICAgICAgICAgICAgZW5jb2RpbmcgPSBjb3JlLnV0aWxzLmNvZGVfcGFnZXMuZ2V0KGxhbmdfY29kZSwgY29yZS51dGlscy5kZWZhdWx0X2VuY29kaW5nKQoKICAgICAgICAgICAgIyAtLSBhNGtTdWJ0aXRsZXMgVVRGLTgtZmlyc3QgZGVjb2RlIChieSBBQlVLQVJJTSBUT09MUykgLS0KICAgICAgICAgICAgIyBPcGVuU3VidGl0bGVzLmNvbSBzZXJ2ZXMgQXJhYmljIHN1YnMgYWxyZWFkeSBhcyBVVEYtODsgdGhlIG9sZCBjb2RlCiAgICAgICAgICAgICMgZm9yY2VkIHRoZSBsZWdhY3kgY29kZSBwYWdlIChjcDEyNTYgZm9yIGFyKSBhbmQgbWFuZ2xlZCB0aGVtLiBUcnkKICAgICAgICAgICAgIyBVVEYtOCBmaXJzdCBhbmQgb25seSBmYWxsIGJhY2sgdG8gdGhlIGNvZGUgcGFnZSB3aGVuIFVURi04IGZhaWxzLgogICAgICAgICAgICBpZiBlbmNvZGluZyBhbmQgZW5jb2RpbmcubG93ZXIoKS5yZXBsYWNlKCctJywgJycpIG5vdCBpbiAoJ3V0ZjgnLCAndXRmXzgnKToKICAgICAgICAgICAgICAgIHRyeToKICAgICAgICAgICAgICAgICAgICB0ZXh0ID0gdGV4dF9ieXRlcy5kZWNvZGUoJ3V0Zi04JykKICAgICAgICAgICAgICAgICAgICBlbmNvZGluZyA9ICd1dGYtOCcKICAgICAgICAgICAgICAgIGV4Y2VwdCAoVW5pY29kZURlY29kZUVycm9yLCBMb29rdXBFcnJvcik6CiAgICAgICAgICAgICAgICAgICAgdGV4dCA9IHRleHRfYnl0ZXMuZGVjb2RlKGVuY29kaW5nLCBlcnJvcnM9J3JlcGxhY2UnKQogICAgICAgICAgICBlbHNlOgogICAgICAgICAgICAgICAgdGV4dCA9IHRleHRfYnl0ZXMuZGVjb2RlKGVuY29kaW5nIG9yICd1dGYtOCcsIGVycm9ycz0ncmVwbGFjZScp'




# 5.2.86: in the Glass Player the Hades PPI button (6017, next to Statistics)
# takes the place of the subtitle sync button. Where Hades PPI is not there (it
# is CoreELEC 22 only) and in the other players, the sync button stays.
_AF3_HADES_VIS = 'Skin.HasSetting(abk.lucentplayer) + System.AddonIsEnabled(script.hades.ppi.ce)'
_AF3_SYNC_VIS_OLD = 'System.AddonIsEnabled(service.subtitles.dexworld)'
_AF3_SYNC_VIS = _AF3_SYNC_VIS_OLD + ' + ![' + _AF3_HADES_VIS + ']'

# ── AF3: Subtitle Buttons - OSD XML (inserted after the Subtitles button) ──
_AF3_SUBTOOLS_ANCHOR = (
    '                            <param name="groupid">6107</param>\n'
    '                            <param name="itemgap">osd_itemgap</param>\n'
    '                            <param name="iconoffset_condition">[VideoPlayer.SubtitlesEnabled + '
    '!String.IsEmpty(VideoPlayer.SubtitlesLanguage)]</param>\n'
    '                        </include>'
)
_AF3_SUBTOOLS_XML = (
    '\n\n\n'
    '                        <!-- ABUKARIM: AF3 subtitle buttons -->\n'
    '                        <!-- DexSubtitles AutoSync: sync the playing subtitle (autosync.py) -->\n'
    '                        <control type="button" id="6010">\n'
    '                            <include>Defs_OSD_Button</include>\n'
    '                            <visible>' + _AF3_SYNC_VIS + '</visible>\n'
    '                            <onclick>CancelAlarm(osd_timeout,true)</onclick>\n'
    '                            <onclick>RunScript(special://home/addons/service.subtitles.dexworld/abk_osd_sync.py)</onclick>\n'
    '                        </control>\n'
    '                        <include content="OSD_Button_Icon_Overlay" condition="' + _AF3_SYNC_VIS + '">\n'
    '                            <param name="icon">$VAR[ABK_LucentIcon_dexsync]</param>\n'
    '                            <param name="id">6010</param>\n'
    '                            <param name="groupid">6110</param>\n'
    '                            <param name="itemgap">osd_itemgap</param>\n'
    '                        </include>\n'
    '\n\n'
    '                        <!-- Subtitle Cycler: next subtitle from every subtitle add-on -->\n'
    '                        <control type="button" id="6011">\n'
    '                            <include>Defs_OSD_Button</include>\n'
    '                            <onclick>CancelAlarm(osd_timeout,true)</onclick>\n'
    '                            <onclick condition="System.AddonIsEnabled(script.subtitle.cycler)">RunScript(script.subtitle.cycler)</onclick>\n'
    '                            <onclick condition="!System.AddonIsEnabled(script.subtitle.cycler)">RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_cycler)</onclick>\n'
    '                        </control>\n'
    '                        <include content="OSD_Button_Icon_Overlay">\n'
    '                            <param name="icon">$VAR[ABK_LucentIcon_subcycler]</param>\n'
    '                            <param name="id">6011</param>\n'
    '                            <param name="groupid">6111</param>\n'
    '                            <param name="itemgap">osd_itemgap</param>\n'
    '                        </include>\n'
    '                        <!-- /ABUKARIM: AF3 subtitle buttons -->'
)

# ── AF3: Subtitle Buttons - matching slots in the OSD popup windows ──
# AF3's stream/info popups (1143/1145/1146/1147/1148/1159) redraw the OSD bar
# from OSD_CustomDialog_GroupList: a right-aligned row of fixed slots 5..9.
# The two new buttons sit between slots 7 and 8 in VideoOSD, so without two
# matching slots here the popup's focused Audio/Subtitle button is drawn two
# slots too far right - a duplicate icon over DexSync/Cycler. Same visibility
# as the real buttons; focusing one closes the popup and moves to the real one.
_AF3_SUBTOOLS_POPUP_ANCHOR = (
    '                <include content="OSD_CustomDialog_FakeButton" condition="![$PARAM[button_8]]">'
)
_AF3_SUBTOOLS_POPUP_XML_V1 = (
    '                <!-- ABUKARIM: AF3 subtitle buttons (popup slots) -->\n'
    '                <control type="button" id="6010">\n'
    '                    <width>80</width>\n'
    '                    <texturefocus />\n'
    '                    <texturenofocus />\n'
    '                    <font />\n'
    '                    <label />\n'
    '                    <visible>System.AddonIsEnabled(service.subtitles.dexworld)</visible>\n'
    '                    <onfocus>Close</onfocus>\n'
    '                    <onfocus>SetFocus(6010)</onfocus>\n'
    '                </control>\n'
    '                <control type="button" id="6011">\n'
    '                    <width>80</width>\n'
    '                    <texturefocus />\n'
    '                    <texturenofocus />\n'
    '                    <font />\n'
    '                    <label />\n'
    '                    <onfocus>Close</onfocus>\n'
    '                    <onfocus>SetFocus(6011)</onfocus>\n'
    '                </control>\n'
    '                <!-- /ABUKARIM: AF3 subtitle buttons (popup slots) -->\n\n'
)

# ── TMDbHelper 7.x (4.6.5): the 7.0 rewrite moved what four patches hook ──
# Trakt login now lives in api/trakt/api.py (TraktAPI.login -> poller, a
# DialogProgress), the certification query in items/database/tmdbdata.py,
# and the item database class (ItemDetailsDataBase) only calls
# create_database() when the file is new. The global genre list is already
# cached per language in 7.x (TMDbGenres.db, cache_name GenreLookup.<lang>),
# so the old query/database.py patch has no 7.x counterpart.
_TMDBH7_LOGIN_OLD = (
    "        self.auth_dialog = DialogProgress()\n"
    "        self.auth_dialog.create(get_localized(32097), f'{get_localized(32096)}\\n{get_localized(32095)}: [B]{self.code.get(\"user_code\")}[/B]')\n"
    "        self.poller()\n"
    "\n"
    "    def refresh_token(self):\n"
)
_TMDBH7_LOGIN_NEW = (
    "        # -- TMDbHelper Trakt QR Auth patch v7 (by ABUKARIM TOOLS) --\n"
    "        try:\n"
    "            if self._abk_qr_login():\n"
    "                return\n"
    "        except Exception as exc:\n"
    "            kodi_log(f'Trakt QR login failed, using the stock dialog: {exc}', 1)\n"
    "        self.auth_dialog = DialogProgress()\n"
    "        self.auth_dialog.create(get_localized(32097), f'{get_localized(32096)}\\n{get_localized(32095)}: [B]{self.code.get(\"user_code\")}[/B]')\n"
    "        self.poller()\n"
    "\n"
    "    def _abk_qr_login(self):\n"
    "        \"\"\"Device login in AB Tools' QR window (trakt_auth_qr.xml) instead of\n"
    "        the progress dialog; same polling as poller(). True when it ran.\"\"\"\n"
    "        import xbmcaddon as _xbmcaddon\n"
    "        from xbmc import Monitor\n"
    "        from tmdbhelper.lib.api.trakt.qr_utils import make_qr, remove_qr, get_qr_dialog\n"
    "        user_code = str(self.code.get('user_code'))\n"
    "        qr_path = make_qr('https://trakt.tv/activate/' + user_code)\n"
    "        addon_path = _xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')\n"
    "        expires_in = int(self.expires_in or 0)\n"
    "        qr_dialog = get_qr_dialog(addon_path)\n"
    "        qr_dialog.show()\n"
    "        qr_dialog.setProperty('user_code', user_code)\n"
    "        qr_dialog.setProperty('qr_image', qr_path)\n"
    "        qr_dialog.setProperty('progress_width', '530')\n"
    "        qr_dialog.setProperty('expires_label', 'Expires in %ss' % expires_in)\n"
    "        monitor = Monitor()\n"
    "        try:\n"
    "            while not monitor.abortRequested():\n"
    "                if getattr(qr_dialog, 'is_canceled', False):\n"
    "                    kodi_log(u'Trakt authentication aborted!', 1)\n"
    "                    break\n"
    "                self.progress += self.interval\n"
    "                remaining = max(expires_in - self.progress, 0)\n"
    "                width = int(float(remaining * 530) / expires_in) if expires_in else 0\n"
    "                qr_dialog.setProperty('progress_width', str(width))\n"
    "                qr_dialog.setProperty('expires_label', 'Expires in %ss' % remaining)\n"
    "                if expires_in <= self.progress:\n"
    "                    kodi_log(u'Trakt authentication expired!', 1)\n"
    "                    break\n"
    "                self.authorization = self.get_api_request_json('https://api.trakt.tv/oauth/device/token', postdata={'code': self.code.get('device_code'), 'client_id': self.client_id, 'client_secret': self.client_secret})\n"
    "                if self.authorization:\n"
    "                    self.on_authenticated(auth_dialog=False)\n"
    "                    break\n"
    "                monitor.waitForAbort(self.interval)\n"
    "        finally:\n"
    "            try:\n"
    "                qr_dialog.close()\n"
    "            except Exception:\n"
    "                pass\n"
    "            del qr_dialog\n"
    "            remove_qr(qr_path)\n"
    "        return True\n"
    "        # -- end TMDbHelper Trakt QR Auth patch v7 --\n"
    "\n"
    "    def refresh_token(self):\n"
)

# 4.7.9: TMDb Helper 7.x (multiservice) MDbList sign-in - OAuth device code in
# the same AB Tools QR window as Trakt (title / url properties), instead of a
# progress dialog with the code as text. Same polling and token handling as
# the stock MDbList.login(); the stock dialog stays as the fallback.
_TMDBH7_MDBLIST_LOGIN_OLD = (
    "        progress = 0\n"
    "        auth_dialog = DialogProgress()\n"
)
_TMDBH7_MDBLIST_LOGIN_NEW = (
    "        # -- TMDbHelper MDBList QR Auth patch v7 (by ABUKARIM TOOLS) --\n"
    "        _abk_qr = None\n"
    "        try:\n"
    "            import xbmcaddon as _xbmcaddon\n"
    "            from tmdbhelper.lib.api.trakt.qr_utils import make_qr, remove_qr, get_qr_dialog\n"
    "            _abk_link = (response.get('verification_url_complete') or response.get('verification_uri_complete')\n"
    "                         or verification_url)\n"
    "            _abk_path = make_qr(_abk_link)\n"
    "            _abk_qr = get_qr_dialog(_xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path'))\n"
    "        except Exception as exc:\n"
    "            kodi_log(f'MDBList QR window not available, using the stock dialog: {exc}', 1)\n"
    "        if _abk_qr is not None:\n"
    "            access_token = None\n"
    "            _abk_qr.show()\n"
    "            _abk_qr.setProperty('qr_title', 'MDBList')\n"
    "            _abk_qr.setProperty('qr_url', str(verification_url).replace('https://', '').rstrip('/'))\n"
    "            _abk_qr.setProperty('user_code', str(user_code))\n"
    "            _abk_qr.setProperty('qr_image', _abk_path)\n"
    "            _abk_qr.setProperty('progress_width', '530')\n"
    "            _abk_qr.setProperty('expires_label', 'Expires in %ss' % expires_in)\n"
    "            progress = 0\n"
    "            try:\n"
    "                while progress < expires_in:\n"
    "                    if getattr(_abk_qr, 'is_canceled', False) or xbmc.Monitor().waitForAbort(interval):\n"
    "                        return\n"
    "                    if getattr(_abk_qr, 'is_canceled', False):\n"
    "                        return\n"
    "                    progress += interval\n"
    "                    _abk_left = max(expires_in - progress, 0)\n"
    "                    _abk_qr.setProperty('progress_width', str(int(_abk_left * 530 / expires_in) if expires_in else 0))\n"
    "                    _abk_qr.setProperty('expires_label', 'Expires in %ss' % _abk_left)\n"
    "                    result = self.get_api_request_json(\n"
    "                        'https://api.mdblist.com/oauth/token/',\n"
    "                        postdata={\n"
    "                            'grant_type': 'urn:ietf:params:oauth:grant-type:device_code',\n"
    "                            'device_code': device_code,\n"
    "                            'client_id': self.client_id})\n"
    "                    if result and result.get('access_token'):\n"
    "                        access_token = result['access_token']\n"
    "                        break\n"
    "            finally:\n"
    "                try:\n"
    "                    _abk_qr.close()\n"
    "                except Exception:\n"
    "                    pass\n"
    "                remove_qr(_abk_path)\n"
    "            if not access_token:\n"
    "                Dialog().ok('MDBList', 'Authorization failed or timed out.')\n"
    "                return\n"
    "            self.user_token.value = access_token\n"
    "            kodi_log('MDBList authenticated successfully', 1)\n"
    "            Dialog().notification('TMDbHelper', 'MDBList authorized', icon=f'{ADDONPATH}/icon.png')\n"
    "            return\n"
    "        # -- end TMDbHelper MDBList QR Auth patch v7 --\n"
    "        progress = 0\n"
    "        auth_dialog = DialogProgress()\n"
)

_TMDBH7_CERT_OLD = (
    "class CertificationDetailsDataBaseCache(ItemDetailsListDataBaseCache):\n"
    "    table = 'certification'\n"
    "    keys = ('name', 'iso_country', 'iso_language', 'release_date', 'release_type', 'parent_id', )\n"
    "    conditions = 'parent_id=? AND iso_country=? ORDER BY release_date ASC LIMIT 1'  # WHERE conditions\n"
    "\n"
    "    @property\n"
    "    def values(self):  # WHERE conditions values for ?\n"
    "        return (self.item_id, self.tmdb_api.iso_country)\n"
)
_TMDBH7_CERT_NEW = (
    "class CertificationDetailsDataBaseCache(ItemDetailsListDataBaseCache):\n"
    "    # -- USA certification fallback v7 (by ABUKARIM TOOLS) --\n"
    "    table = 'certification'\n"
    "    keys = ('name', 'iso_country', 'iso_language', 'release_date', 'release_type', 'parent_id', )\n"
    "    conditions = 'parent_id=? AND iso_country IN (?, \"US\") AND name IS NOT NULL AND name != \"\" ORDER BY iso_country=? DESC, IFNULL(release_date, \"9999-99-99\") ASC LIMIT 1'  # WHERE conditions\n"
    "\n"
    "    @property\n"
    "    def values(self):  # WHERE conditions values for ?\n"
    "        iso_country = self.tmdb_api.iso_country\n"
    "        return (self.item_id, iso_country, iso_country)\n"
)

_TMDBH7_ROUTES_BLOCK = (
    "# -- TMDbHelper 6.20 skin routes (by ABUKARIM TOOLS) --\n"
    "ALL_ROUTES.append({\n"
    "    'sync_watchedon': {'route': {\n"
    "        'module_name': 'tmdbhelper.lib.items.abk_routes', 'import_attr': 'ListWatchedOn'}},\n"
    "    'mdblist_officiallist': {'route': {\n"
    "        'module_name': 'tmdbhelper.lib.items.abk_routes', 'import_attr': 'ListMDbListOfficial'}},\n"
    "})\n"
)

_TMDBH7_GENRE_ANCHOR = "class ItemDetailsDataBase(DataBase):\n"
_TMDBH7_GENRE_BLOCK = (
    "\n"
    "    # -- TMDbHelper genre language refresh v7 (by ABUKARIM TOOLS) --\n"
    "    # Genre rows carry no language and are never overwritten, so after a\n"
    "    # language change they stay in the old language. Once per Kodi session\n"
    "    # (and language): clear them and expire their items so they are\n"
    "    # refetched in the current language. 7.x only calls create_database()\n"
    "    # for a new file, so this runs after the initialisation check instead.\n"
    "    def check_database_initialization(self):\n"
    "        super().check_database_initialization()\n"
    "        try:\n"
    "            self._abk_genre_language_refresh()\n"
    "        except Exception as error:\n"
    "            self.kodi_log(f'CACHE: ABK genre language refresh failed: {error}', 1)\n"
    "\n"
    "    def _abk_genre_language_refresh(self):\n"
    "        import sqlite3\n"
    "        import xbmcvfs\n"
    "        from tmdbhelper.lib.addon.plugin import get_language\n"
    "        language = get_language() or 'en-US'\n"
    "        prop = 'ABK.GenreLanguage.Checked'\n"
    "        if self.get_window_property(prop) == language:\n"
    "            return\n"
    "        if not xbmcvfs.exists(self._db_file):\n"
    "            return\n"
    "        cleared = 0\n"
    "        con = sqlite3.connect(self._db_file, timeout=self._db_timeout)\n"
    "        try:\n"
    "            with con:\n"
    "                con.execute('CREATE TABLE IF NOT EXISTS abk_meta(key TEXT PRIMARY KEY, value TEXT)')\n"
    "                row = con.execute(\"SELECT value FROM abk_meta WHERE key='genre_language_v2'\").fetchone()\n"
    "                if not row or row[0] != language:\n"
    "                    con.execute('UPDATE baseitem SET expiry=0 WHERE id IN (SELECT parent_id FROM genre)')\n"
    "                    cleared = con.execute('DELETE FROM genre').rowcount\n"
    "                    con.execute(\"INSERT OR REPLACE INTO abk_meta(key, value) VALUES ('genre_language_v2', ?)\", (language, ))\n"
    "        finally:\n"
    "            con.close()\n"
    "        self.set_window_property(prop, language)\n"
    "        if cleared:\n"
    "            self.kodi_log(f'CACHE: ABK genre language refresh -> {language} ({cleared} genre rows cleared)', 1)\n"
    "\n"
)

# ── AF3: Subtitle Look button (4.6.2, toggle 'af3_substyle') ──
# One OSD button just before Video settings (6008): opens AB Tools' subtitle
# panel (sub_quick.py) - 4.6.27: Dex Hub's whole subtitle look (rows, looks, swatches).
_AF3_SUBSTYLE_ANCHOR = '                        <control type="button" id="6008">'
# 4.12.55: the panel opens by itself when the button keeps focus for a second
# (as AF3's audio / subtitle popups open on focus); passing over the button on
# the way along the bar does not open it - the alarm is cancelled on unfocus.
_AF3_SUBSTYLE_HOVER_V1 = (
    '                            <!-- ABK subquick hover -->\n'
    '                            <onfocus>AlarmClock(abk_subquick_hover,RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style),00:01,silent)</onfocus>\n'
    '                            <onunfocus>CancelAlarm(abk_subquick_hover,true)</onunfocus>\n'
)
# 4.12.58: opened at once on focus
_AF3_SUBSTYLE_HOVER_V2 = (
    '                            <!-- ABK subquick hover v2 -->\n'
    '                            <onfocus>RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style)</onfocus>\n'
)
# 4.12.65: opens after the button keeps focus for two seconds
_AF3_SUBSTYLE_HOVER_V3 = (
    '                            <!-- ABK subquick hover v3 -->\n'
    '                            <onfocus>AlarmClock(abk_subquick_hover,RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style),00:02,silent)</onfocus>\n'
    '                            <onunfocus>CancelAlarm(abk_subquick_hover,true)</onunfocus>\n'
)
# 4.12.71: opens after the button keeps focus for one second
_AF3_SUBSTYLE_HOVER = (
    '                            <!-- ABK subquick hover v4 -->\n'
    '                            <onfocus>AlarmClock(abk_subquick_hover,RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style),00:01,silent)</onfocus>\n'
    '                            <onunfocus>CancelAlarm(abk_subquick_hover,true)</onunfocus>\n'
)
_AF3_SUBSTYLE_HOVER_OLD = (
    '                            <onclick>RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style)</onclick>\n'
    '                        </control>\n'
)
_AF3_SUBSTYLE_XML = (
    '                        <!-- ABUKARIM: AF3 subtitle look button -->\n'
    '                        <control type="button" id="6012">\n'
    '                            <include>Defs_OSD_Button</include>\n'
    '                            <onclick>CancelAlarm(osd_timeout,true)</onclick>\n'
    '                            <onclick>CancelAlarm(abk_subquick_hover,true)</onclick>\n'
    '                            <onclick>RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style)</onclick>\n'
    + _AF3_SUBSTYLE_HOVER +
    '                        </control>\n'
    '                        <include content="OSD_Button_Icon_Overlay">\n'
    '                            <param name="icon">$VAR[ABK_LucentIcon_substyle]</param>\n'
    '                            <param name="id">6012</param>\n'
    '                            <param name="groupid">6112</param>\n'
    '                            <param name="itemgap">osd_itemgap</param>\n'
    '                        </include>\n'
    '                        <!-- /ABUKARIM: AF3 subtitle look button -->\n\n\n'
)
# Matching empty slot in the OSD popups (1143-1159), so their redrawn bar
# keeps the same number of slots as VideoOSD (no shifted duplicate icon).
_AF3_SUBSTYLE_POPUP_XML_V1 = (
    '                <!-- ABUKARIM: AF3 subtitle look button (popup slot) -->\n'
    '                <control type="button" id="6012">\n'
    '                    <width>80</width>\n'
    '                    <texturefocus />\n'
    '                    <texturenofocus />\n'
    '                    <font />\n'
    '                    <label />\n'
    '                    <onfocus>Close</onfocus>\n'
    '                    <onfocus>SetFocus(6012)</onfocus>\n'
    '                </control>\n'
    '                <!-- /ABUKARIM: AF3 subtitle look button (popup slot) -->\n\n'
)


# 4.7.43: OSD popup slots follow the OSD button size (Lucent Look: 64 px
# circles, else AF3's 80) - an 80 px slot in a popup row put the popup's
# focused circle 16 px off per slot (a doubled circle).
_OSDBTN_SLOT_WIDTH = (
    '                    <!-- ABK_LUCENT_OSDBTN slot -->\n'
    '                    <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Small</include>\n'
    '                    <include condition="!Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Stock</include>\n'
)


def _osdbtn_slots(xml):
    return xml.replace('                    <width>80</width>\n', _OSDBTN_SLOT_WIDTH)

_AF3_SUBTOOLS_POPUP_XML_V2 = _osdbtn_slots(_AF3_SUBTOOLS_POPUP_XML_V1)     # 4.7.43-5.2.85
_AF3_SUBTOOLS_POPUP_XML = _AF3_SUBTOOLS_POPUP_XML_V2.replace(
    '<visible>' + _AF3_SYNC_VIS_OLD + '</visible>', '<visible>' + _AF3_SYNC_VIS + '</visible>')
_AF3_SUBSTYLE_POPUP_XML = _osdbtn_slots(_AF3_SUBSTYLE_POPUP_XML_V1)


# ── AF3: Disc Menu for ISO streams (4.7.36, Toggles 'af3_discmenu') ──
# Two OSD buttons at the end of the left bar (after Stop), shown only while
# the skin bool abk.discmenu is on (af3_discmenu_toggle.py) and a Blu-ray ISO
# is playing from a stream (http... .iso):
#   6015 Disc Menu      - main-movie playback (no disc menu): reopen the same
#                         ISO in disc-menu mode (disc_menu.py)
#   6016 Normal Player  - disc-menu playback: back to the main movie in the
#                         normal AF3 player, at the same point
# The icon groups carry the same <visible> as their buttons, so a hidden
# button leaves no gap in the bar. Left-bar end slot: the OSD popups (slots
# 1-4, left-aligned) do not move. The right bar's "left" goes to the visible one.
_AF3_DISCMENU_VIS = ('Skin.HasSetting(abk.discmenu) + !VideoPlayer.Content(livetv)'
                     ' + String.Contains(Player.Filenameandpath,http)'
                     ' + [String.Contains(Player.Filenameandpath,.iso)'
                     ' | String.Contains(Player.Filenameandpath,abkdisc)'
                     ' | !String.IsEmpty(Window(Home).Property(abk.disc.source))'
                     # 4.12.87 (v6): Contains, not EndsWith - a source add-on's
                     # header follows the name ("00278.m2ts|User-Agent=Red+Light",
                     # kodi.log 2026-11-30 18:17:58) and the button never showed
                     ' | [String.Contains(Player.Filenameandpath,.m2ts) + !String.IsEmpty(Window(Home).Property(abk.disc.pick))]]')
_AF3_DISCMENU_ANCHOR = (
    '                            <param name="groupid">6104</param>\n'
    '                            <param name="itemgap">osd_itemgap</param>\n'
    '                        </include>'
)


def _af3_discmenu_button(cid, gid, vis, icon, arg):
    return (
        '\n                        <control type="button" id="%(cid)d">\n'
        '                            <include>Defs_OSD_Button</include>\n'
        '                            <visible>%(vis)s</visible>\n'
        '                            <onclick>CancelAlarm(osd_timeout,true)</onclick>\n'
        '                            <onclick>RunPlugin(plugin://plugin.program.abukarimtools/?mode=disc_menu&amp;go=%(arg)s)</onclick>\n'
        '                            <onclick>Close</onclick>\n'
        '                            <onup>8200</onup>\n'
        '                        </control>\n'
        '                        <control type="group" id="%(gid)d">\n'
        '                            <visible>%(vis)s</visible>\n'
        '                            <left>-osd_itemgap</left>\n'
        '                            <width>0</width>\n'
        '                            <control type="group">\n'
        '                                <include condition="%(ll)s">ABK_Lucent_OSDBtn_IconLeft_Small</include>\n'
        '                                <include condition="!%(ll)s">ABK_Lucent_OSDBtn_IconLeft_Stock</include>\n'
        '                                <control type="image">\n'
        '                                    <include condition="%(ll)s">ABK_Lucent_OSDBtn_Icon_Small</include>\n'
        '                                    <include condition="!%(ll)s">ABK_Lucent_OSDBtn_Icon_Stock</include>\n'
        '                                    <texture colordiffuse="panel_fg_70">%(icon)s</texture>\n'
        '                                    <visible>!Control.HasFocus(%(cid)d)</visible>\n'
        '                                </control>\n'
        '                                <control type="image">\n'
        '                                    <include condition="%(ll)s">ABK_Lucent_OSDBtn_Icon_Small</include>\n'
        '                                    <include condition="!%(ll)s">ABK_Lucent_OSDBtn_Icon_Stock</include>\n'
        '                                    <include content="ABK_Lucent_IconFocus" condition="Skin.HasSetting(abk.lucent)">\n'
        '                                        <param name="icon">%(icon)s</param>\n'
        '                                        <param name="flipx">false</param>\n'
        '                                    </include>\n'
        '                                    <texture colordiffuse="$VAR[ColorSelected]">%(icon)s</texture>\n'
        '                                    <visible>Control.HasFocus(%(cid)d)</visible>\n'
        '                                </control>\n'
        '                            </control>\n'
        '                        </control>\n'
    ) % dict(cid=cid, gid=gid, vis=vis, icon=icon, arg=arg, ll='Skin.HasSetting(abk.lucent)')


_AF3_DISCMENU_XML = (
    '\n\n                        <!-- ABUKARIM: AF3 disc menu buttons v7 -->'
    # 4.12.107 (v7): which button by the path, not VideoPlayer.HasMenu - the
    # main movie after a disc menu plays as bluray://.../BDMV/PLAYLIST/x.mpls
    # and Kodi opens that "with menus" too, so HasMenu was true, the Disc Menu
    # button hid and only Normal Player showed (kodi.log 2026-12-01 07:11:31)
    + _af3_discmenu_button(6015, 6115, _AF3_DISCMENU_VIS + ' + !String.EndsWith(Player.Filenameandpath,/menu)',
                           '$VAR[ABK_LucentIcon_discmenu]', 'menu')
    + _af3_discmenu_button(6016, 6116, _AF3_DISCMENU_VIS + ' + String.EndsWith(Player.Filenameandpath,/menu)',
                           '$VAR[ABK_LucentIcon_normalplayer]', 'normal')
    + '                        <!-- /ABUKARIM: AF3 disc menu buttons v7 -->'
)
# Icons: Lucent Look line icons while abk.lucent is on, AF3's own otherwise.
# Own variable block (not the Lucent one), so it exists on every AF3.
_AF3_DISCMENU_ICONVARS = (
    '    <!-- ABUKARIM: disc menu icons -->\n'
    '    <variable name="ABK_LucentIcon_discmenu">\n'
    '        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/discmenu.png</value>\n'
    '        <value>special://skin/extras/icons/compact-disc.png</value>\n'
    '    </variable>\n'
    '    <variable name="ABK_LucentIcon_normalplayer">\n'
    '        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/normalplayer.png</value>\n'
    '        <value>special://skin/extras/icons/film.png</value>\n'
    '    </variable>\n'
)
_AF3_DISCMENU_ONLEFT_OLD = '                        <onleft>6004</onleft>\n                        <onright>6001</onright>'
_AF3_DISCMENU_ONLEFT_NEW = (
    '                        <!-- ABUKARIM: AF3 disc menu buttons (left from the right bar) -->\n'
    '                        <onleft condition="Control.IsVisible(6015)">6015</onleft>\n'
    '                        <onleft condition="Control.IsVisible(6016)">6016</onleft>\n'
    '                        <onleft condition="!Control.IsVisible(6015) + !Control.IsVisible(6016)">6004</onleft>\n'
    '                        <onright>6001</onright>'
)


# 4.7.14: the old by-path launcher prefix (migration entries below)
_ABK_SCRIPT_PATH = 'RunScript(special://home/addons/plugin.program.abukarimtools/'

PATCHES = [
    # ── TMDbHelper Trakt QR Auth (by ABUKARIM TOOLS) ──
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'api', 'trakt', 'qr_utils.py'),
        'old': '', 'new': '',
        'description': 'TMDbHelper - inject qr_utils.py',
        'inject_file': True,
        'inject_content_b64': _TMDBH_QR_UTILS_B64,
        'already_patched_check': 'api.qrserver.com',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'trakt_auth_qr.xml'),
        'old': '', 'new': '',
        'description': 'TMDbHelper - inject trakt_auth_qr.xml',
        'inject_file': True,
        # 4.7.9: compact card, skin-safe fonts, MDbList title/url (was a b64
        # blob, 1100 x 750 card with fonts AF3 does not define)
        'inject_source': os.path.join('resources', 'tmdbhelper_qr', 'trakt_auth_qr.xml'),
        'already_patched_check': 'ABK QR v2',
    },
    # trakt_auth_qr.xml is loaded as a WindowXMLDialog from TMDbHelper's OWN skin
    # folder (get_qr_dialog -> WindowXMLDialog('trakt_auth_qr.xml', addon_path,
    # 'Default', '1080i')), so bare texture names resolve against that addon skin's
    # media dir — NOT the active Kodi skin. TMDbHelper ships no white.png there, so
    # every <texture background="true">white.png</texture> fill (dim overlay, dark
    # card, green bar, dividers, code box, progress bar) failed to load
    # ("CGUITextureManager::GetTexturePath: could not find texture 'white.png'"),
    # leaving only the labels + self-white QR floating over the un-dimmed live
    # background. Ship a solid-opaque white.png so all the colordiffuse fills paint.
    # Same binary inject_source + replace + byte-compare idempotency as the badges.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'white.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tmdbhelper_qr', 'white.png'),
        'description': 'TMDbHelper - inject white.png (QR dialog fill texture)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'api', 'trakt', 'authenticator.py'),
        'old': base64.b64decode(_TMDBH_POLLER_OLD_B64).decode('utf-8'),
        'new': base64.b64decode(_TMDBH_POLLER_NEW_B64).decode('utf-8'),
        'description': 'TMDbHelper authenticator.py - Trakt QR auth dialog',
        'max_version': '6.99.99',          # 7.x: see the v7 entry below
        # 4.7.14: 6.20.x moved Trakt out to script.module.tmdbhelper.sync.trakt -
        # there is no authenticator.py any more, which is a skip, not a failure.
        'not_found_ok': True,
        'already_patched_check': '# -- TMDbHelper Trakt QR Auth patch (by ABUKARIM TOOLS) --',
        # Version-resilient fallback: replace the whole poller() method by anchor,
        # regardless of minor whitespace/line drift between TMDbHelper releases.
        'fallback_pattern': r'    def poller\(self\):\n[\s\S]*?\n(?=    mutex_lockname)',
        'fallback_repl': (lambda _b: (lambda m: base64.b64decode(_b).decode('utf-8') + '\n'))(_TMDBH_POLLER_NEW_B64),
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'api', 'trakt', 'api.py'),
        'toggle': 'tmdbh_trakt_auth',
        'min_version': '7.0.0',
        'old': _TMDBH7_LOGIN_OLD,
        'new': _TMDBH7_LOGIN_NEW,
        'already_patched_check': '# -- TMDbHelper Trakt QR Auth patch v7 (by ABUKARIM TOOLS) --',
        'description': 'TMDbHelper 7 api.py - Trakt QR auth dialog',
    },
    # 5.1.3: TMDbHelper - a person looked up by an English name (Kodi X-Ray)
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'query', 'database', 'tmdb_id.py'),
        'not_found_ok': True,
        'old': 'class TableNameID(TableSearchID):\n    def __init__(self, tmdb_type, *args, **kwargs):\n        super().__init__(*args, **kwargs)\n        self.tmdb_type = tmdb_type\n',
        'new': 'class TableNameID(TableSearchID):\n    def __init__(self, tmdb_type, *args, **kwargs):\n        super().__init__(*args, **kwargs)\n        self.tmdb_type = tmdb_type\n\n    # -- ABUKARIM: person lookup by name (by ABUKARIM TOOLS) --\n    # TMDb names people in the user\'s language (ar-SA: Arabic), so an English\n    # name - Kodi X-Ray\'s person page, library cast - never matched exactly and\n    # ?info=stars_in_both&tmdb_type=person&query=... failed (kodi.log\n    # 2026-12-12 18:59, "Kim Hye-soo"). People are searched in English (own\n    # cooldown key, so an old failed lookup is retried), first hit as fallback.\n    @property\n    def func_kwgs(self):\n        kwgs = super().func_kwgs\n        if self.tmdb_type == \'person\':\n            kwgs[\'language\'] = \'en-US\'\n        return kwgs\n\n    @property\n    def cooldown_keys(self):\n        keys = super().cooldown_keys\n        return (*keys, \'abk-en\') if self.tmdb_type == \'person\' else keys\n\n    @cached_property\n    def func_data_id_generator_results(self):\n        if not self.func_data_results:\n            return\n        found = next(self.func_data_id_generator, None)\n        if found or self.tmdb_type != \'person\':\n            return found\n        return self.func_data_results[0]\n',
        'already_patched_check': '# -- ABUKARIM: person lookup by name (by ABUKARIM TOOLS) --',
        'description': 'TMDbHelper tmdb_id.py - person by English name (Kodi X-Ray person page)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'api', 'mdblist', 'api.py'),
        'toggle': 'tmdbh_trakt_auth',
        'min_version': '7.0.0',
        'not_found_ok': True,              # a 7.x without the MDbList sign-in
        'old': _TMDBH7_MDBLIST_LOGIN_OLD,
        'new': _TMDBH7_MDBLIST_LOGIN_NEW,
        'already_patched_check': '# -- TMDbHelper MDBList QR Auth patch v7 (by ABUKARIM TOOLS) --',
        'description': 'TMDbHelper 7 mdblist/api.py - MDbList sign-in in the QR window',
    },
    # ── TMDbHelper – fall back to the USA certification (MPAA) ──
    # Applies to movies AND tv: release_dates (movies) and content_ratings (tv) are both
    # stored in the one 'certification' table keyed by iso_country, and this single query
    # reads it for both. Preference order is preserved: if the configured country DOES
    # have a certification for the title it still wins (ORDER BY iso_country=? DESC);
    # the US row is only used when the configured country has none. US users unaffected.
    # No cache flush needed — the US rows are already in Reference.db from the first fetch.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database',
                                 'basemeta_factories', 'concrete_classes', 'info.py'),
        'old': base64.b64decode(_TMDBH_CERTFALLBACK_OLD_B64).decode('utf-8'),
        'new': base64.b64decode(_TMDBH_CERTFALLBACK_NEW_B64).decode('utf-8'),
        'description': 'TMDbHelper info.py - use the USA certification when the configured country (e.g. SA) has none',
        'max_version': '6.99.99',          # 7.x: see the v7 entry below
        'already_patched_check': '# -- USA certification fallback (by ABUKARIM TOOLS) --',
        'fallback_pattern': r"conditions = 'parent_id=\? AND iso_country=\? AND name IS NOT NULL",
        'fallback_repl': (
            'conditions = \'parent_id=? AND iso_country IN (?, \"US\") AND name IS NOT NULL'
        ),
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database', 'tmdbdata.py'),
        'toggle': 'tmdbh_mpaa_ksa',
        'min_version': '7.0.0',
        'old': _TMDBH7_CERT_OLD,
        'new': _TMDBH7_CERT_NEW,
        'already_patched_check': '# -- USA certification fallback v7 (by ABUKARIM TOOLS) --',
        'description': 'TMDbHelper 7 tmdbdata.py - use the USA certification when the configured country (e.g. SA) has none',
    },
    # ── 4.12.155: TMDbHelper – the USA certification always comes first ──
    # Runs after the fallback entries above (same files). Their query took the
    # configured country (SA for ar-SA) first and the US row only when SA had none,
    # so the system changed between titles (R18 on one, R on the next). Now US wins
    # whenever TMDb has a US rating; the configured country is only the fallback.
    # The ? count is unchanged, so values() stays as the fallback patch wrote it.
    # AF3 shows the US rating with its minimum age, e.g. "R (17+)", in the info line.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database',
                                 'basemeta_factories', 'concrete_classes', 'info.py'),
        'toggle': 'tmdbh_mpaa_ksa',
        'max_version': '6.99.99',
        'not_found_ok': True,
        'old': 'ORDER BY iso_country=? DESC, IFNULL(release_date',
        'new': 'ORDER BY iso_country="US" DESC, iso_country=? DESC, IFNULL(release_date',
        'already_patched_check': 'ORDER BY iso_country="US" DESC',
        'description': 'TMDbHelper info.py - USA certification first (country only as fallback)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database', 'tmdbdata.py'),
        'toggle': 'tmdbh_mpaa_ksa',
        'min_version': '7.0.0',
        'not_found_ok': True,
        'old': 'ORDER BY iso_country=? DESC, IFNULL(release_date',
        'new': 'ORDER BY iso_country="US" DESC, iso_country=? DESC, IFNULL(release_date',
        'already_patched_check': 'ORDER BY iso_country="US" DESC',
        'description': 'TMDbHelper 7 tmdbdata.py - USA certification first (country only as fallback)',
    },
    # ── 4.12.154: TMDbHelper widget reload deferred while AB Search All is open ──
    # kodi.log / gdb 2026-12-06 07:07: Kodi froze for good during a Search All.
    # Main thread (GUI lock held, mid-frame) in CDirectoryProvider::UpdateURL
    # waiting on the provider's lock; a JobWorker holding that lock in
    # OnJobComplete -> StartDirectoryJob evaluating the next widget path
    # (CVideoGUIInfo::GetLabel) waiting on the GUI lock: a Kodi core lock-order
    # deadlock. It needs many widgets changing URL at once, and every TMDbHelper
    # widget under the Search All window carries
    # reload=$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload)] - one
    # property change = ~30 UpdateURL + plugin jobs while Search All runs ~20
    # scripts. While Search All is open (abk.search.owner) TMDbHelper now only
    # notes the reload; Search All applies it when it closes.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'monitor', 'playback_refresh.py'),
        'old': "        get_property('Widgets.Reload', set_property=str(set_timestamp(0, True)))\n",
        'new': ("        # -- widget reload deferred during AB Search All (by ABUKARIM TOOLS) --\n"
                "        import xbmcgui as _abk_gui\n"
                "        if _abk_gui.Window(10000).getProperty('abk.search.owner'):\n"
                "            _abk_gui.Window(10000).setProperty('abk.tmdbh.reload.pending', str(set_timestamp(0, True)))\n"
                "        else:\n"
                "            get_property('Widgets.Reload', set_property=str(set_timestamp(0, True)))\n"),
        'already_patched_check': '# -- widget reload deferred during AB Search All (by ABUKARIM TOOLS) --',
        'not_found_ok': True,
        'description': 'TMDbHelper playback_refresh.py - no widget reload while AB Search All is open (Kodi deadlock)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'script', 'method', 'kodi_utils.py'),
        'old': "    get_property('Widgets.Reload', set_property=f'{set_timestamp(0, True)}')\n",
        'new': ("    # -- widget reload deferred during AB Search All (by ABUKARIM TOOLS) --\n"
                "    import xbmcgui as _abk_gui\n"
                "    if _abk_gui.Window(10000).getProperty('abk.search.owner'):\n"
                "        _abk_gui.Window(10000).setProperty('abk.tmdbh.reload.pending', f'{set_timestamp(0, True)}')\n"
                "    else:\n"
                "        get_property('Widgets.Reload', set_property=f'{set_timestamp(0, True)}')\n"),
        'already_patched_check': '# -- widget reload deferred during AB Search All (by ABUKARIM TOOLS) --',
        'not_found_ok': True,
        'description': 'TMDbHelper kodi_utils.py - no widget reload while AB Search All is open (Kodi deadlock)',
    },
    # ── TMDbHelper 7.x (4.7.5): the routes Arctic Fuse 3 calls but 7.x lacks ──
    # AF3 is built against jurialmunkey's 6.20, which added info=sync_watchedon
    # (Settings home: watched this month / last month / two months ago) and
    # info=mdblist_officiallist ("Most Watched Shows (Past Week)"). The
    # multiservice 7.x fork never got either: every call raised "info=... is not
    # valid route" (kodi.log 2026-11-02, AM9 18:59:11 and macOS 17:57:53). The
    # containers are ported onto what 7.x has - the local Trakt sync data and the
    # MDBList API - in a file of their own; routes.py appends them to ALL_ROUTES.
    # 6.20 ships both natively, hence the 7.x window.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'abk_routes.py'),
        'min_version': '7.0.0',
        'old': '', 'new': '',
        'inject_file': True,
        'inject_source': os.path.join('resources', 'tmdbhelper_v7', 'abk_routes.py'),
        'already_patched_check': '# -- TMDbHelper 6.20 skin routes v1 (by ABUKARIM TOOLS) --',
        'description': 'TMDbHelper 7 - inject abk_routes.py (sync_watchedon, mdblist_officiallist)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'routes.py'),
        'min_version': '7.0.0',
        'old': '',
        'new': '',
        'already_patched_check': '# -- TMDbHelper 6.20 skin routes (by ABUKARIM TOOLS) --',
        'fallback_pattern': r'(?m)^ALL_ROUTES = \[[^\]]*\]\n',
        'fallback_repl': lambda m: m.group(0) + _TMDBH7_ROUTES_BLOCK,
        'description': 'TMDbHelper 7 routes.py - register sync_watchedon and mdblist_officiallist',
    },
    # ── RedLight – kill automatic volume drop to -30 dB on playback start ──
    {
        'addon_id': 'plugin.video.redlight',
        'rel_path': os.path.join('resources', 'lib', 'modules', 'kodi_utils.py'),
        'old': base64.b64decode(_REDLIGHT_VOLCHECKER_OLD_B64).decode('utf-8'),
        'new': base64.b64decode(_REDLIGHT_VOLCHECKER_NEW_B64).decode('utf-8'),
        'description': 'RedLight kodi_utils.py - disable auto volume drop to -30 dB on every playback',
        'already_patched_check': '-- RedLight volume auto-drop disabled (by ABUKARIM TOOLS) --',
        'fallback_pattern': r'def volume_checker\(\):[\s\S]*?except:\s*pass',
        'fallback_repl': ("def volume_checker():\r\n"
                          "\t# -- RedLight volume auto-drop disabled (by ABUKARIM TOOLS) --\r\n"
                          "\treturn"),
    },
    # ── Fenlight – kill automatic volume drop to -30 dB on playback start ──
    {
        'addon_id': 'plugin.video.fenlight',
        'rel_path': os.path.join('resources', 'lib', 'modules', 'kodi_utils.py'),
        'old': base64.b64decode(_FENLIGHT_VOLCHECKER_OLD_B64).decode('utf-8'),
        'new': base64.b64decode(_FENLIGHT_VOLCHECKER_NEW_B64).decode('utf-8'),
        'description': 'Fenlight kodi_utils.py - disable auto volume drop to -30 dB on every playback',
        'already_patched_check': '-- Fenlight volume auto-drop disabled (by ABUKARIM TOOLS) --',
        'fallback_pattern': r'def volume_checker\(\):[\s\S]*?except:\s*pass',
        'fallback_repl': ("def volume_checker():\r\n"
                          "\t# -- Fenlight volume auto-drop disabled (by ABUKARIM TOOLS) --\r\n"
                          "\treturn"),
    },
    # ── Fenlight – resolve handoff for TMDbHelper (3.2.53) ──
    # TMDbHelper's Fenlight player resolves plugin://plugin.video.fenlight/?mode=
    # playback.media, so Kodi waits on a resolve handle. Fenlight never answers
    # it: it plays the debrid link itself with xbmc.Player().play(), so the
    # handle stays pending for the whole film and fails when the script exits
    # ("ResolvePath(): ... is not playable" -> "Playback failed" dialog at stop).
    # With is_resolvable=false the old player JSON played it via xbmc.Player()
    # instead, which froze Kodi at sources_results (nested plugin resolve on the
    # GUI thread + Python 3.14 GIL). Fix: when Fenlight runs with a live handle
    # (sys.argv[1] >= 0) it hands the link back with setResolvedUrl, once per
    # handle; Fenlight's own menus (handle -1) still use self.play(). The
    # monitor loop is unchanged - it watches whatever the player is playing.
    {
        'addon_id': 'plugin.video.fenlight',
        'rel_path': os.path.join('resources', 'lib', 'modules', 'player.py'),
        'toggle': 'fenlight_tmdbh',
        'old': ("\t\tlisting = self.make_listing()\r\n"
                "\t\tself.play(self.url)\r\n"),
        'new': "\t\tlisting = self.make_listing()\r\n" + _FENLIGHT_HANDOFF_V2,
        'already_patched_check': '# -- Fenlight resolve handoff v2 (by ABUKARIM TOOLS) --',
        # 3.2.54: upgrade a v1 block in place (v1 stored its "already
        # resolved" set on the FenLightPlayer class; xbmc.Player subclasses
        # refuse class attributes -> AttributeError -> silent fallback to
        # self.play(), so v1 never handed anything over).
        'fallback_pattern': (r'\t\t# -- Fenlight resolve handoff \(by ABUKARIM TOOLS\) --\r?\n'
                             r'[\s\S]*?self\.play\(self\.url\)[^\r\n]*\r?\n'),
        'fallback_repl': lambda _m: _FENLIGHT_HANDOFF_V2,
        'description': 'Fenlight player.py - answer the TMDbHelper resolve with setResolvedUrl (no freeze, no "Playback failed" at stop)',
    },
    # ── TMDbHelper – pin the Fenlight player JSON (3.2.55) ──
    # executebuiltin://RunPlugin(...): TMDbHelper first closes its own handle
    # with dummy.mp4, then runs Fenlight as a plain plugin (handle -1), the same
    # way as opening Fenlight directly. No plugin-inside-plugin resolve: the
    # resolvable variant (3.2.53) still deadlocked the GUI thread at random
    # while Fenlight started; the xbmc.Player() variant froze at sources.
    # Content-compared inject: rewritten only if something reverts it.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': os.path.join('players', 'direct.fenlight.select.json'),
        'toggle': 'fenlight_tmdbh',
        'inject_file': True,
        'old': '',
        'new': '',
        'inject_content': _FENLIGHT_PLAYER_JSON,
        'description': 'TMDbHelper players/direct.fenlight.select.json - Fenlight via dummy + RunPlugin (no nested resolve)',
    },

    # ── a4kSubtitles – decode Arabic (and other) subtitles as UTF-8 first ──
    # Fixes OpenSubtitles.com Arabic subs showing as mojibake in a4kSubtitles
    # while the standalone OpenSubtitles.com addon shows them correctly. See the
    # blob comment above: __postprocess() forced cp1256 on already-UTF-8 subs.
    {
        'addon_id': 'service.subtitles.a4ksubtitles',
        'rel_path': os.path.join('a4kSubtitles', 'download.py'),
        'old': base64.b64decode(_A4KSUBS_DECODE_OLD_B64).decode('utf-8'),
        'new': base64.b64decode(_A4KSUBS_DECODE_NEW_B64).decode('utf-8'),
        'description': 'a4kSubtitles download.py - decode subtitles as UTF-8 first (fixes OpenSubtitles.com Arabic mojibake)',
        'already_patched_check': '# -- a4kSubtitles UTF-8-first decode (by ABUKARIM TOOLS) --',
        'not_found_ok': True,
        'toggle': 'a4ksubs_utf8',
    },

    # ── RedLight – dark fallback for the sources window (group 'redlight') ──
    # Root cause: sources_results.xml paints every row pill and the poster panel with
    #   <texture colordiffuse="$INFO[Window(10000).Property(redlight.window_theme[.sources])]"
    #            border="30">redlight_common/circle.png</texture>
    # circle.png is a WHITE texture. When that window property is empty Kodi applies no
    # diffuse at all and the white texture renders as-is - which is the "light background".
    # It is not a light theme, it is the theme colour going missing, so it comes and goes
    # depending on whether RedLight has written the property by the time the window loads
    # (kodi.log shows the open taking anywhere from 0.6s to 11.9s, and
    # "Control 2000 in window 13002 has been asked to focus, but it can't" on every open).
    # Fix is deterministic and race-proof: after each themed image control, add a twin that
    # is visible ONLY while the property is empty and is hard-coded to the correct dark
    # value (FF232424, sampled from a known-good render). Later controls draw on top, so
    # the stray white is covered. When the property IS set the twin stays hidden and the
    # add-on's own theming is untouched.
    {
        'addon_id': 'plugin.video.redlight',
        'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'sources_results.xml'),
        'old': '',   # regex-only: one entry covers all four sites
        'new': '',
        'count': 0,  # 0 -> re.subn replaces every match
        'description': 'RedLight sources_results.xml - dark fallback when the window theme property is empty (kills the intermittent white background)',
        # Lucent replaces this window entirely (no circle.png pills left to fix).
        'obsolete_if_contains': '<!-- LUCENT for ',
        'already_patched_check': '<!-- ABUKARIM: dark fallback when the theme property is empty -->',
        'fallback_pattern': (
            r'([ \t]*)<control type="image">(\r?\n)'
            r'((?:[ \t]*<(?:left|top|width|height)>[^<]*</(?:left|top|width|height)>\r?\n)+)'
            r'([ \t]*)<texture colordiffuse="\$INFO\[Window\(10000\)\.Property\('
            r'(redlight\.window_theme(?:\.sources)?)\)\]" border="30">'
            r'redlight_common/circle\.png</texture>\r?\n'
            r'([ \t]*)</control>'
        ),
        'fallback_repl': (
            lambda m: (
                m.group(0) + m.group(2)
                + m.group(1) + '<!-- ABUKARIM: dark fallback when the theme property is empty -->' + m.group(2)
                + m.group(1) + '<control type="image">' + m.group(2)
                + m.group(3)
                + m.group(4) + '<texture colordiffuse="FF232424" border="30">redlight_common/circle.png</texture>' + m.group(2)
                + m.group(4) + '<visible>String.IsEmpty(Window(10000).Property(' + m.group(5) + '))</visible>' + m.group(2)
                + m.group(6) + '</control>'
            )
        ),
    },

    # ── TinyPPI – replace the SDR/HDR10/HDR10+ codec badge graphics ──
    # Binary texture swap: overwrite the three HDR-badge PNGs in the overlay's
    # media/codecs folder with ABUKARIM TOOLS artwork. Shipped as real files
    # under resources/tinyppi_codecs/ (not inline base64) and written verbatim.
    # 'replace': True overwrites the stock art; the byte-compare in _apply_patch
    # makes it idempotent (a re-run / watchdog sweep skips once installed).
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'SDR.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'SDR.png'),
        'description': 'TinyPPI codecs - replace SDR.png badge',
    },
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'HDR10.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'HDR10.png'),
        'description': 'TinyPPI codecs - replace HDR10.png badge',
    },
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'HDR10Plus.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'HDR10Plus.png'),
        'description': 'TinyPPI codecs - replace HDR10Plus.png badge',
    },

    # ── TinyPPI – replace the Dolby audio codec badge graphics ──
    # Same binary texture-swap mechanism as the HDR badges above (inject_source
    # + replace + byte-compare idempotency). Five Dolby audio badges shipped as
    # real files under resources/tinyppi_codecs/ and written verbatim.
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_Digital.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'Dolby_Digital.png'),
        'description': 'TinyPPI codecs - replace Dolby_Digital.png badge',
    },
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_Digital_Plus.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'Dolby_Digital_Plus.png'),
        'description': 'TinyPPI codecs - replace Dolby_Digital_Plus.png badge',
    },
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_Digital_Plus_Atmos.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'Dolby_Digital_Plus_Atmos.png'),
        'description': 'TinyPPI codecs - replace Dolby_Digital_Plus_Atmos.png badge',
    },
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_TrueHD.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'Dolby_TrueHD.png'),
        'description': 'TinyPPI codecs - replace Dolby_TrueHD.png badge',
    },
    {
        'addon_id': 'script.tinyppi',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_TrueHD_Atmos.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tinyppi_codecs', 'Dolby_TrueHD_Atmos.png'),
        'description': 'TinyPPI codecs - replace Dolby_TrueHD_Atmos.png badge',
    },

    # ── PPI AF3: legacy Arctic Fuse 3 DialogPlayerProcessInfo (native) ─
    # AF3 5.7.x REWROTE its PlayerProcessInfo into a list dialog and DROPPED the
    # old PPI_Classic/PPI_Modern variant system. We ship the legacy dialog (from
    # AF3 5.4.28) + its includes as whole FILES the skin gains, plus ONE
    # registration line in Includes.xml. All vars read native Kodi
    # Player.Process/VideoPlayer infolabels. 3.2.40: the TinyPPI Home bridge
    # (home_publish.py + monitor.py hook) is retired - it ran a full TinyPPI read
    # pass every second during playback; the Bridge* skin vars fall back to the
    # native infolabels, and _cleanup_retired_tinyppi() removes the old files.
    # Bundling Includes_p3i also fixes the "invalid include: CodecLogos*/*_Flag"
    # log warnings 5.7.x left behind. All under toggle 'ppi_af3'; not_found_ok
    # so a missing skin is a clean skip.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogPlayerProcessInfo.xml'),
        'toggle': 'ppi_af3',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'ppi_af3', 'skin_legacy',
                                      'DialogPlayerProcessInfo.xml'),
        'description': 'PPI AF3 - legacy DialogPlayerProcessInfo.xml',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_PPI_Classic.xml'),
        'toggle': 'ppi_af3',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'ppi_af3', 'skin_legacy',
                                      'Includes_PPI_Classic.xml'),
        'description': 'PPI AF3 - legacy Includes_PPI_Classic.xml',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_PPI_Modern.xml'),
        'toggle': 'ppi_af3',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'ppi_af3', 'skin_legacy',
                                      'Includes_PPI_Modern.xml'),
        'description': 'PPI AF3 - legacy Includes_PPI_Modern.xml',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_PPI_Legacy_Support.xml'),
        'toggle': 'ppi_af3',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'ppi_af3', 'skin_legacy',
                                      'Includes_PPI_Legacy_Support.xml'),
        'description': 'PPI AF3 - legacy PPI variable defs + Part_ChartButton',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_p3i.xml'),
        'toggle': 'ppi_af3',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'ppi_af3', 'skin_legacy',
                                      'Includes_p3i.xml'),
        'description': 'PPI AF3 - legacy Includes_p3i.xml (codec logos + flags)',
    },
    {
        # Register the 5 legacy includes. One idempotent string-inject after the
        # existing Includes_Labels.xml registration.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes.xml'),
        'toggle': 'ppi_af3',
        'not_found_ok': True,
        'old': '    <include file="Includes_Labels.xml" />',
        'new': ('    <include file="Includes_Labels.xml" />\n'
                '    <include file="Includes_PPI_Legacy_Support.xml" />  <!-- ABUKARIM: PPI AF3 -->\n'
                '    <include file="Includes_PPI_Classic.xml" />  <!-- ABUKARIM: PPI AF3 -->\n'
                '    <include file="Includes_PPI_Modern.xml" />  <!-- ABUKARIM: PPI AF3 -->\n'
                '    <include file="Includes_p3i.xml" />  <!-- ABUKARIM: PPI AF3 -->'),
        'already_patched_check': 'Includes_PPI_Legacy_Support.xml',
        'fallback_pattern': r'(<include file="Includes_Labels\.xml" />)',
        'fallback_repl': (r'\1\n    <include file="Includes_PPI_Legacy_Support.xml" />  <!-- ABUKARIM: PPI AF3 -->'
                          r'\n    <include file="Includes_PPI_Classic.xml" />  <!-- ABUKARIM: PPI AF3 -->'
                          r'\n    <include file="Includes_PPI_Modern.xml" />  <!-- ABUKARIM: PPI AF3 -->'
                          r'\n    <include file="Includes_p3i.xml" />  <!-- ABUKARIM: PPI AF3 -->'),
        'description': 'PPI AF3 - register legacy PPI includes',
    },

    # ── AF3: no artwork "Preview" button in the ABUKARIM pickers ──
    # AF3 shows a Preview (معاينة) side button on every DETAILED select list
    # (control 6). In the Trakt Lists pickers it only enlarges the add-on's
    # own icon. Hide it ONLY while Window(Home).Property(abk.nopreview) is set
    # (trakt_hubs sets it around its pickers); all other dialogs unchanged.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_DialogSelect.xml'),
        'not_found_ok': True,
        'old': ('            <param name="icon">special://skin/extras/icons/images.png</param>\n'
                '            <visible>Control.IsEnabled(6) + Control.IsVisible(6)</visible>'),
        'new': ('            <param name="icon">special://skin/extras/icons/images.png</param>\n'
                '            <visible>Control.IsEnabled(6) + Control.IsVisible(6) + '
                'String.IsEmpty(Window(Home).Property(abk.nopreview))</visible>'),
        'already_patched_check': 'Window(Home).Property(abk.nopreview)',
        'fallback_pattern': (r'(<param name="id">9004</param>[\s\S]{0,400}?'
                             r'<visible>Control\.IsEnabled\(6\) \+ Control\.IsVisible\(6\))(</visible>)'),
        'fallback_repl': r'\1 + String.IsEmpty(Window(Home).Property(abk.nopreview))\2',
        'description': 'AF3 - no Preview button in the ABUKARIM Trakt Lists pickers',
    },

    # ── AF3: Vertical Plot on Home (by ABUKARIM TOOLS) ──
    # AF3 draws the Info_Panel plot as a "fake box" (a wrapmultiline LABEL)
    # unless Skin.HasSetting(Textboxes.DisableFakeBox). A label cannot scroll
    # vertically, and with Labels.Autoscroll on it marquees HORIZONTALLY.
    # AF2 uses a real textbox (vertical autoscroll). Passing use_textbox=true
    # to the two Home Info_Panel calls (Hub_Combined_Info plot panel + the
    # Spotlight panel) switches ONLY the Home plot to a real textbox; the rest
    # of the skin and the "Use fake textbox" setting are untouched.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="include_title">false</param>',
        'new': ('<param name="include_title">false</param>\n'
                '                    <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (hub) -->'),
        'already_patched_check': '<!-- ABUKARIM: vertical plot (hub) -->',
        'fallback_pattern': r'(<param name="include_title">false</param>)',
        'fallback_repl': r'\1\n                    <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (hub) -->',
        'description': 'AF3 - Home hub plot scrolls vertically (textbox)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="container">Container(301).</param>',
        'new': ('<param name="container">Container(301).</param>\n'
                '                <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (spotlight) -->'),
        'already_patched_check': '<!-- ABUKARIM: vertical plot (spotlight) -->',
        'fallback_pattern': r'(<param name="container">Container\(301\)\.</param>)',
        'fallback_repl': r'\1\n                <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (spotlight) -->',
        'description': 'AF3 - Home spotlight plot scrolls vertically (textbox)',
    },

    # ── AF3: Vertical Plot — plot font param (size: Toggles > Plot Text Size) ──
    # Info_Plot_TextBox hard-codes font_main_plot (size_main). Thread a new
    # 'plotfont' param through the Info_* chain (default font_main_plot, so
    # every other caller is unchanged) and pass it from the Vertical Plot call
    # sites. 4.7.41: the call sites are written with font_mini_plot as before;
    # af3_plotsize.reconcile() (end of apply_set) then puts the chosen size on
    # them - Normal = font_main_plot (default), Small = font_mini_plot. Until
    # 4.7.40 the Home / OSD / views plot was always the smaller font.
    {   # 1) Info_Plot_TextBox: declare the default
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="use_textbox">Skin.HasSetting(Textboxes.DisableFakeBox)</param>',
        'new': ('<param name="use_textbox">Skin.HasSetting(Textboxes.DisableFakeBox)</param>\n'
                '        <param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (default) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot font (default) -->',
        'description': 'AF3 - plot font param default (Info_Plot_TextBox)',
    },
    {   # 2) Info_Plot_TextBox: the real-textbox branch uses the param
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<font>font_main_plot</font>\n                <nested />',
        'new': '<font>$PARAM[plotfont]</font>  <!-- ABUKARIM: plot font (textbox) -->\n                <nested />',
        'already_patched_check': '<!-- ABUKARIM: plot font (textbox) -->',
        'fallback_pattern': r'<font>font_main_plot</font>(\s*<nested />)',
        'fallback_repl': r'<font>$PARAM[plotfont]</font>  <!-- ABUKARIM: plot font (textbox) -->\1',
        'description': 'AF3 - plot textbox uses plotfont param',
    },
    {   # 3) forward plotfont everywhere use_textbox is forwarded (17 sites)
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<param name="plotfont">$PARAM[plotfont]</param>',
        'fallback_pattern': r'([ \t]*)(<param name="use_textbox">\$PARAM\[use_textbox\]</param>)',
        'fallback_repl': r'\1\2\n\1<param name="plotfont">$PARAM[plotfont]</param>',
        'count': 0,
        'description': 'AF3 - forward plotfont through the Info_* chain',
    },
    {   # 4) defaults at the chain entry points so nothing forwards an empty font
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="plotaligny">center</param>',
        'new': ('<param name="plotaligny">center</param>\n'
                '        <param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (Info_Panel) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot font (Info_Panel) -->',
        'description': 'AF3 - plot font default (Info_Panel)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="include_other">true</param>',
        'new': ('<param name="include_other">true</param>\n'
                '        <param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (Info_Plot) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot font (Info_Plot) -->',
        'description': 'AF3 - plot font default (Info_Plot)',
    },
    {   # 5) Home panels pass the smaller font (anchored on our own vplot lines)
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (hub) -->',
        'new': ('<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (hub) -->\n'
                '                    <param name="plotfont">font_mini_plot</param>  <!-- ABUKARIM: plot font (hub) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot font (hub) -->',
        'description': 'AF3 - Home hub plot uses font_mini_plot',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (spotlight) -->',
        'new': ('<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (spotlight) -->\n'
                '                <param name="plotfont">font_mini_plot</param>  <!-- ABUKARIM: plot font (spotlight) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot font (spotlight) -->',
        'description': 'AF3 - Home spotlight plot uses font_mini_plot',
    },

    # ── AF3: Vertical Plot — breathing room between the genre/tagline header
    # and the first plot line on Home. The header label is 40px and the plot
    # textbox starts at exactly top=40 (height 80), so the plot's first line
    # sits right under the header, and while scrolling the text clips against
    # it. New params plottop/plotboxh (defaults 40/80 = stock) replace the
    # hard-coded values in Info_Plot_Episode + Info_Plot_Main_Plotline_Content;
    # Home passes top 54 / box 80: the plot moves 14px down (even spacing
    # between the genre line above and the ratings row below); the block
    # height and the ratings row stay put. Every other caller keeps 40/80.
    {   # 1) forward plottop/plotboxh next to every forwarded plotfont
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<param name="plottop">$PARAM[plottop]</param>',
        'fallback_pattern': r'([ \t]*)(<param name="plotfont">\$PARAM\[plotfont\]</param>)',
        'fallback_repl': (r'\1\2\n\1<param name="plottop">$PARAM[plottop]</param>'
                          r'\n\1<param name="plotboxh">$PARAM[plotboxh]</param>'),
        'count': 0,
        'description': 'AF3 - forward plot gap params through the Info_* chain',
    },
    {   # 2) header+plot blocks use the params instead of hard-coded 80/40
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABUKARIM: plot gap -->',
        'fallback_pattern': (r'<param name="height">80</param>(\s*<param name="width">\$PARAM\[width\]</param>\s*)'
                             r'<param name="top">40</param>'),
        'fallback_repl': (r'<param name="height">$PARAM[plotboxh]</param>\1'
                          r'<param name="top">$PARAM[plottop]</param>  <!-- ABUKARIM: plot gap -->'),
        'count': 0,
        'description': 'AF3 - plot textbox top/height from params',
    },
    {   # 3) stock defaults at the chain entry points
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (Info_Panel) -->',
        'new': ('<param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (Info_Panel) -->\n'
                '        <param name="plottop">40</param>\n'
                '        <param name="plotboxh">80</param>  <!-- ABUKARIM: plot gap default (Info_Panel) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot gap default (Info_Panel) -->',
        'description': 'AF3 - plot gap defaults (Info_Panel)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (Info_Plot) -->',
        'new': ('<param name="plotfont">font_main_plot</param>  <!-- ABUKARIM: plot font (Info_Plot) -->\n'
                '        <param name="plottop">40</param>\n'
                '        <param name="plotboxh">80</param>  <!-- ABUKARIM: plot gap default (Info_Plot) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot gap default (Info_Plot) -->',
        'description': 'AF3 - plot gap defaults (Info_Plot)',
    },
    {   # 4) Home panels: gap + two full lines + taller block
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="plotfont">font_mini_plot</param>  <!-- ABUKARIM: plot font (hub) -->',
        'new': ('<param name="plotfont">font_mini_plot</param>  <!-- ABUKARIM: plot font (hub) -->\n'
                '                    <param name="plottop">54</param>\n'
                '                    <param name="plotboxh">80</param>  <!-- ABUKARIM: plot gap (hub) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot gap (hub) -->',
        'fallback_pattern': r'(<param name="plotfont">font_(?:mini|main)_plot</param>  <!-- ABUKARIM: plot font \(hub\) -->)',
        'fallback_repl': (r'\1\n                    <param name="plottop">54</param>'
                          r'\n                    <param name="plotboxh">80</param>  <!-- ABUKARIM: plot gap (hub) -->'),
        'description': 'AF3 - Home hub plot gap under the genre line',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="plotfont">font_mini_plot</param>  <!-- ABUKARIM: plot font (spotlight) -->',
        'new': ('<param name="plotfont">font_mini_plot</param>  <!-- ABUKARIM: plot font (spotlight) -->\n'
                '                <param name="plottop">54</param>\n'
                '                <param name="plotboxh">80</param>  <!-- ABUKARIM: plot gap (spotlight) -->'),
        'already_patched_check': '<!-- ABUKARIM: plot gap (spotlight) -->',
        'fallback_pattern': r'(<param name="plotfont">font_(?:mini|main)_plot</param>  <!-- ABUKARIM: plot font \(spotlight\) -->)',
        'fallback_repl': (r'\1\n                <param name="plottop">54</param>'
                          r'\n                <param name="plotboxh">80</param>  <!-- ABUKARIM: plot gap (spotlight) -->'),
        'description': 'AF3 - Home spotlight plot gap under the genre line',
    },

    # ── AF3: Vertical Plot — OSD seek bar / info overlay + library views ──
    # Same treatment as Home (real textbox = vertical autoscroll, font_mini_plot,
    # 54/80 plot gap), using the params the Info_* chain already carries:
    #   * OSD_Progress_Details_Extended (Includes_OSD.xml) — the info block shown
    #     above the seek bar (Custom_1152 / Custom_1153 overlays). It calls
    #     Info_Plot directly, so the params go on that call.
    #   * View_Row_Info (Includes_Views.xml) — the info panel of the library
    #     views opened from the menus / sub-menus.
    #   * View_Combined_Info (Includes_Views_Combined.xml) — the combined views.
    # Every other caller (info dialogs, search, PVR, ...) is unchanged.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': ('<param name="include_other">false</param>\n'
                '                    <param name="override">true</param>'),
        'new': ('<param name="include_other">false</param>\n'
                '                    <param name="override">true</param>\n'
                '                    <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (osd) -->\n'
                '                    <param name="plotfont">font_mini_plot</param>\n'
                '                    <param name="plottop">54</param>\n'
                '                    <param name="plotboxh">80</param>'),
        'already_patched_check': '<!-- ABUKARIM: vertical plot (osd) -->',
        # 4.12.79: AF3 3.5.13 / 55.12.32 shows files / music videos there (include_other no longer false)
        'fallback_pattern': (r'([ \t]*)(<param name="include_other">[^<]*</param>\s*'
                             r'<param name="override">true</param>)'),
        'fallback_repl': (r'\1\2\n\1<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (osd) -->'
                          r'\n\1<param name="plotfont">font_mini_plot</param>'
                          r'\n\1<param name="plottop">54</param>'
                          r'\n\1<param name="plotboxh">80</param>'),
        'description': 'AF3 - OSD seek bar plot scrolls vertically (textbox)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Views.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="visible_meta">$EXP[View_Row_Info_Details_Expression]</param>',
        'new': ('<param name="visible_meta">$EXP[View_Row_Info_Details_Expression]</param>\n'
                '                <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (views) -->\n'
                '                <param name="plotfont">font_mini_plot</param>\n'
                '                <param name="plottop">54</param>\n'
                '                <param name="plotboxh">80</param>'),
        'already_patched_check': '<!-- ABUKARIM: vertical plot (views) -->',
        'fallback_pattern': r'([ \t]*)(<param name="visible_meta">\$EXP\[View_Row_Info_Details_Expression\]</param>)',
        'fallback_repl': (r'\1\2\n\1<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (views) -->'
                          r'\n\1<param name="plotfont">font_mini_plot</param>'
                          r'\n\1<param name="plottop">54</param>'
                          r'\n\1<param name="plotboxh">80</param>'),
        'description': 'AF3 - library view plot scrolls vertically (textbox)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Views_Combined.xml'),
        'toggle': 'af3_vplot',
        'not_found_ok': True,
        'old': '<param name="include_details">$PARAM[include_details]</param>',
        'new': ('<param name="include_details">$PARAM[include_details]</param>\n'
                '            <param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (combined) -->\n'
                '            <param name="plotfont">font_mini_plot</param>\n'
                '            <param name="plottop">54</param>\n'
                '            <param name="plotboxh">80</param>'),
        'already_patched_check': '<!-- ABUKARIM: vertical plot (combined) -->',
        'fallback_pattern': r'([ \t]*)(<param name="include_details">\$PARAM\[include_details\]</param>)',
        'fallback_repl': (r'\1\2\n\1<param name="use_textbox">true</param>  <!-- ABUKARIM: vertical plot (combined) -->'
                          r'\n\1<param name="plotfont">font_mini_plot</param>'
                          r'\n\1<param name="plottop">54</param>'
                          r'\n\1<param name="plotboxh">80</param>'),
        'description': 'AF3 - combined view plot scrolls vertically (textbox)',
    },

    # ── AF3: six ratings on every ratings line (4.12.71-4.12.73) ──
    # AF3's ratings line shows the first three available ratings, six only
    # with the line's ends-at / status turned off. Every line (player OSD,
    # info overlays, library info line, info dialog) now always allows six -
    # AF3's own upper limit - and ends-at / status stay on the line.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <param name="visible">[$PARAM[visible]] + Integer.IsGreater($PARAM[info],0) + [!Control.IsVisible($PARAM[list]$PARAM[position]3) | [[$PARAM[extra_slots]] + !Control.IsVisible($PARAM[list]$PARAM[position]6)]]</param>\n',
        'new': '                <param name="visible">[$PARAM[visible]] + Integer.IsGreater($PARAM[info],0) + [!Control.IsVisible($PARAM[list]$PARAM[position]3) | [[$PARAM[extra_slots]] + !Control.IsVisible($PARAM[list]$PARAM[position]6)] | !Control.IsVisible($PARAM[list]$PARAM[position]6)]</param>  <!-- ABUKARIM: six ratings in the OSD and info lines -->\n',
        'already_patched_check': 'ratings in the OSD',
        'fallback_pattern': r'(<param name="visible">\[\$PARAM\[visible\]\] \+ Integer\.IsGreater\(\$PARAM\[info\],0\) \+ \[!Control\.IsVisible\(\$PARAM\[list\]\$PARAM\[position\]3\)[^\n]*?)\]</param>(?![ \t]*<!-- ABUKARIM)',
        'fallback_repl': r'\1 | !Control.IsVisible($PARAM[list]$PARAM[position]6)]</param>  <!-- ABUKARIM: six ratings in the OSD and info lines -->',
        'description': 'AF3 - up to six ratings on every ratings line',
    },
    {   # 4.12.72/73: older AB Tools lines (all in the OSD 4.12.71, six in the OSD 4.12.72)
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <param name="visible">[$PARAM[visible]] + Integer.IsGreater($PARAM[info],0) + [!Control.IsVisible($PARAM[list]$PARAM[position]3) | [[$PARAM[extra_slots]] + !Control.IsVisible($PARAM[list]$PARAM[position]6)] | Window.IsActive(fullscreenvideo)]</param>  <!-- ABUKARIM: all ratings in the OSD -->\n',
        'new': '                <param name="visible">[$PARAM[visible]] + Integer.IsGreater($PARAM[info],0) + [!Control.IsVisible($PARAM[list]$PARAM[position]3) | [[$PARAM[extra_slots]] + !Control.IsVisible($PARAM[list]$PARAM[position]6)] | !Control.IsVisible($PARAM[list]$PARAM[position]6)]</param>  <!-- ABUKARIM: six ratings in the OSD and info lines -->\n',
        'already_patched_check': '<!-- ABUKARIM: six ratings in the OSD and info lines -->',
        'description': 'AF3 - ratings: OSD-only all -> six everywhere',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <param name="visible">[$PARAM[visible]] + Integer.IsGreater($PARAM[info],0) + [!Control.IsVisible($PARAM[list]$PARAM[position]3) | [[$PARAM[extra_slots]] + !Control.IsVisible($PARAM[list]$PARAM[position]6)] | [Window.IsActive(fullscreenvideo) + !Control.IsVisible($PARAM[list]$PARAM[position]6)]]</param>  <!-- ABUKARIM: six ratings in the OSD -->\n',
        'new': '                <param name="visible">[$PARAM[visible]] + Integer.IsGreater($PARAM[info],0) + [!Control.IsVisible($PARAM[list]$PARAM[position]3) | [[$PARAM[extra_slots]] + !Control.IsVisible($PARAM[list]$PARAM[position]6)] | !Control.IsVisible($PARAM[list]$PARAM[position]6)]</param>  <!-- ABUKARIM: six ratings in the OSD and info lines -->\n',
        'already_patched_check': '<!-- ABUKARIM: six ratings in the OSD and info lines -->',
        'description': 'AF3 - ratings: OSD-only six -> six everywhere',
    },
    # ── AF3: Highlight Colour — Genre plotline + widget titles (by ABUKARIM TOOLS) ──
    # Paint the Genre plotline (the line above the plot when Plotline = Genre)
    # and every widget header title in the skin's own focus/highlight colour,
    # $VAR[ColorHighlight] — the same var AF3 uses for colordiffuse on its focus
    # textures, so it follows whatever colour the user picked in skin settings.
    {   # 1) Genre plotline — label wrapped in [COLOR=$VAR[ColorHighlight]]
        #    (AF3 uses this exact label syntax itself in Includes_OSD.xml).
        #    Regex fallback also converts the earlier hand-edited red version.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'toggle': 'af3_highlight',
        'not_found_ok': True,
        'old': '<param name="label">$INFO[$PARAM[container]$PARAM[listitem].Genre]</param>',
        'new': ('<param name="label">[COLOR=$VAR[ColorHighlight]]$INFO[$PARAM[container]$PARAM[listitem].Genre][/COLOR]</param>'
                '  <!-- ABUKARIM: genre highlight -->'),
        'already_patched_check': '<!-- ABUKARIM: genre highlight -->',
        'fallback_pattern': (r'<param name="label">\$INFO\[\$PARAM\[container\]\$PARAM\[listitem\]\.Genre[^\n<]*</param>'
                             r'(?:[ \t]*<!-- ABUKARIM: genre in red -->)?'),
        'fallback_repl': ('<param name="label">[COLOR=$VAR[ColorHighlight]]$INFO[$PARAM[container]$PARAM[listitem].Genre][/COLOR]</param>'
                          '  <!-- ABUKARIM: genre highlight -->'),
        'description': 'AF3 - Genre plotline in highlight colour',
    },
    {   # 2) Widget titles — Widget_Label's default-label View_Line
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Widgets.xml'),
        'toggle': 'af3_highlight',
        'not_found_ok': True,
        'old': '<param name="label_fallback">31282</param>',
        'new': ('<param name="label_fallback">31282</param>\n'
                '                    <param name="textcolor">$VAR[ColorHighlight]</param>  <!-- ABUKARIM: widget title highlight (label) -->'),
        'already_patched_check': '<!-- ABUKARIM: widget title highlight (label) -->',
        'fallback_pattern': r'([ \t]*)(<param name="label_fallback">31282</param>)',
        'fallback_repl': r'\1\2\n\1<param name="textcolor">$VAR[ColorHighlight]</param>  <!-- ABUKARIM: widget title highlight (label) -->',
        'description': 'AF3 - widget titles in highlight colour',
    },
    {   # 3) Widget titles — Widget_Label's usewidgetlabel View_Line
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Widgets.xml'),
        'toggle': 'af3_highlight',
        'not_found_ok': True,
        'old': '<param name="label_fallback">$PARAM[label]</param>',
        'new': ('<param name="label_fallback">$PARAM[label]</param>\n'
                '                    <param name="textcolor">$VAR[ColorHighlight]</param>  <!-- ABUKARIM: widget title highlight (widget) -->'),
        'already_patched_check': '<!-- ABUKARIM: widget title highlight (widget) -->',
        'fallback_pattern': r'([ \t]*)(<param name="label_fallback">\$PARAM\[label\]</param>)',
        'fallback_repl': r'\1\2\n\1<param name="textcolor">$VAR[ColorHighlight]</param>  <!-- ABUKARIM: widget title highlight (widget) -->',
        'description': 'AF3 - widget titles (widget-property label) in highlight colour',
    },

    # ── AF3: auto-trailers support (by ABUKARIM TOOLS, 3.1.16) ──
    # The AF3 auto-trailers (Toggles menu) play a title's trailer WINDOWED; AF3
    # already draws any playing video as the page background. But AF3 also
    # treats any playing media as "the user is watching something": Back on
    # Home/the hubs jumps to full screen (309) and the footer swaps the studio
    # logo for the now-playing panel. Every Player.HasMedia in those three
    # files becomes "real media" = Player.HasMedia AND no trailer property, so
    # a trailer behaves like a moving background. With no trailer playing the
    # property is empty and AF3 behaves exactly as before.
    # Gated by 'feature': only applied while the auto-trailers are turned on.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'toggle': 'af3_trailers',
        'feature': 'af3_trailers',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'Window(Home).Property(abk.trailer)',
        'fallback_pattern': r'\bPlayer\.HasMedia\b',
        'fallback_repl': '[Player.HasMedia + String.IsEmpty(Window(Home).Property(abk.trailer))]',
        'count': 0,
        'description': 'AF3 Includes_Hubs.xml - trailers count as background, not playback',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Home.xml'),
        'toggle': 'af3_trailers',
        'feature': 'af3_trailers',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'Window(Home).Property(abk.trailer)',
        'fallback_pattern': r'\bPlayer\.HasMedia\b',
        'fallback_repl': '[Player.HasMedia + String.IsEmpty(Window(Home).Property(abk.trailer))]',
        'count': 0,
        'description': 'AF3 Includes_Home.xml - trailers count as background, not playback',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'toggle': 'af3_trailers',
        'feature': 'af3_trailers',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'Window(Home).Property(abk.trailer)',
        'fallback_pattern': r'\bPlayer\.HasMedia\b',
        'fallback_repl': '[Player.HasMedia + String.IsEmpty(Window(Home).Property(abk.trailer))]',
        'count': 0,
        'description': 'AF3 Includes_Furniture.xml - trailers count as background, not playback',
    },

    # ── AF3: Trailer buttons through the auto-trailer sources (3.2.52) ──
    # The info page's Trailer button, the context menu's Trailer entry and the
    # trailer lists all open AF3's trailer dialog (1123), which PlayMedia()'d
    # TMDbHelper's plugin.video.youtube link - dead without a working YouTube
    # add-on. The dialog now runs trailer_play.py: YouTube / IMDb in the order
    # set in Toggles, the original link last. Always on (it does not depend on
    # the auto-trailers switch).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1123_Dialog_Trailer.xml'),
        'not_found_ok': True,
        'old': '">PlayMedia($ESCINFO[Window(Home).Property(PlayTrailer)],False,1)</onload>',
        'new': ('">RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)</onload>'
                '  <!-- ABUKARIM: trailer button -->'),
        'already_patched_check': '<!-- ABUKARIM: trailer button -->',
        'fallback_pattern': r'">\s*PlayMedia\(\$ESCINFO\[Window\(Home\)\.Property\(PlayTrailer\)\][^<]*\)\s*</onload>',
        'fallback_repl': ('">RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)</onload>'
                          '  <!-- ABUKARIM: trailer button -->'),
        'description': 'AF3 trailer dialog - play through YouTube/IMDb (auto-trailer sources)',
    },
    {   # the dialog's Repeat button replays the same way
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_DialogTrailer.xml'),
        'not_found_ok': True,
        'old': '<onclick>PlayMedia($ESCINFO[Window(Home).Property(PlayTrailer)],False,1)</onclick>',
        'new': ('<onclick>RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)</onclick>'
                '<!-- ABUKARIM: trailer button -->'),
        'already_patched_check': '<!-- ABUKARIM: trailer button -->',
        'fallback_pattern': r'<onclick>\s*PlayMedia\(\$ESCINFO\[Window\(Home\)\.Property\(PlayTrailer\)\][^<]*\)\s*</onclick>',
        'fallback_repl': ('<onclick>RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)</onclick>'
                          '<!-- ABUKARIM: trailer button -->'),
        'description': 'AF3 trailer dialog - Repeat plays through YouTube/IMDb',
    },
    # ── AF3 50.11.x: Trailer button / context-menu Trailer were dead (3.4.15) ──
    # The info page's Trailer button (DialogInfo_VideoButtons_Trailer) and the
    # context menu's Trailer entry both call <include>Action_SelectTrailerSource_OnClick</include>,
    # but AF3 50.11.7 dropped that include from Includes_Actions.xml (it is still
    # in upstream 3.4.0) - an undefined include has no onclick, so pressing
    # Trailer did nothing. This puts it back, opening the trailer dialog (1123)
    # whose onload runs trailer_play.py. Unlike the stock version it never
    # leaves PlayTrailer empty: with no trailer link on the item it passes
    # 'abk://lookup', so the dialog stays open and trailer_play.py finds the
    # trailer by IMDb/TMDb id (the button is shown for TMDb/IMDb-only items too).
    # The sentinel is the include NAME, so if AF3 ships it again natively the
    # entry stands aside.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Actions.xml'),
        'not_found_ok': True,
        'old': '    <include name="Action_PlayTrailer_OnClick">\n',
        'new': _AF3_SELECT_TRAILER_BLOCK + '    <include name="Action_PlayTrailer_OnClick">\n',
        'already_patched_check': 'name="Action_SelectTrailerSource_OnClick"',
        'fallback_pattern': r'([ \t]*)<include name="Action_PlayTrailer_OnClick">',
        'fallback_repl': _AF3_SELECT_TRAILER_BLOCK + r'\g<0>',
        'description': 'AF3 Includes_Actions.xml - restore Action_SelectTrailerSource_OnClick (Trailer button)',
    },

    {   # AF3 auto-trailers (3.1.17): Kodi does not always start the
        # ABUKARIM TOOLS service, so Home also starts the trailer engine by
        # itself (trailers.py) whenever it is not running yet. The condition is
        # evaluated by the skin, so a running engine costs nothing.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Home.xml'),
        'toggle': 'af3_trailers',
        'feature': 'af3_trailers',
        'not_found_ok': True,
        'old': '<window>\n',
        'new': ('<window>\n'
                '    <onload condition="String.IsEmpty(Window(Home).Property(abukarimtools.trailers.engine))">'
                'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailers&amp;args=home)</onload>'
                '  <!-- ABUKARIM: trailers engine -->\n'),
        'already_patched_check': '<!-- ABUKARIM: trailers engine -->',
        'fallback_pattern': r'<window>[ \t]*\r?\n',
        'fallback_repl': ('<window>\n'
                          '    <onload condition="String.IsEmpty(Window(Home).Property(abukarimtools.trailers.engine))">'
                          'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailers&amp;args=home)</onload>'
                          '  <!-- ABUKARIM: trailers engine -->\n'),
        'description': 'AF3 Home.xml - start the trailer engine if it is not running',
    },

    {   # 3.2.14: service guardian. Kodi 22 / Py3.14 sometimes never starts
        # add-on services at boot (ABUKARIM TOOLS, Last Played, DexHub - zero
        # log lines, no error). Home runs guardian.py once per session; it
        # waits 25 s and starts any watched service whose heartbeat is missing.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Home.xml'),
        'not_found_ok': True,
        'old': '<window>\n',
        'new': ('<window>\n'
                '    <onload condition="String.IsEmpty(Window(Home).Property(abukarimtools.guardian))">'
                'RunPlugin(plugin://plugin.program.abukarimtools/?run=guardian)</onload>'
                '  <!-- ABUKARIM: service guardian -->\n'),
        'already_patched_check': '<!-- ABUKARIM: service guardian -->',
        'fallback_pattern': r'<window>[ \t]*\r?\n',
        'fallback_repl': ('<window>\n'
                          '    <onload condition="String.IsEmpty(Window(Home).Property(abukarimtools.guardian))">'
                          'RunPlugin(plugin://plugin.program.abukarimtools/?run=guardian)</onload>'
                          '  <!-- ABUKARIM: service guardian -->\n'),
        'description': 'AF3 Home.xml - start services Kodi skipped at boot (guardian)',
    },

    # 4.7.14: skins patched by 4.7.13 or older still start these by FILE PATH
    # (RunScript(special://.../x.py) - "Script invoked without an addon", which
    # Kodi says it will remove). Move them to the add-on route. Always-on,
    # optional; the sentinel is the new form, so a fresh patch skips these.
    {'addon_id': 'skin.arctic.fuse.3', 'not_found_ok': True,
     'rel_path': os.path.join('1080i', 'Home.xml'),
     'old': _ABK_SCRIPT_PATH + 'guardian.py)',
     'new': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=guardian)',
     'already_patched_check': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=guardian)',
     'description': 'AF3 guardian - start through the add-on, not by file path'},
    {'addon_id': 'skin.arctic.fuse.3', 'not_found_ok': True,
     'rel_path': os.path.join('1080i', 'Home.xml'),
     'old': _ABK_SCRIPT_PATH + 'trailers.py,home)',
     'new': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailers&amp;args=home)',
     'already_patched_check': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailers&amp;args=home)',
     'description': 'AF3 trailers engine - start through the add-on, not by file path'},
    {'addon_id': 'skin.arctic.fuse.3', 'not_found_ok': True,
     'rel_path': os.path.join('1080i', 'Custom_1123_Dialog_Trailer.xml'),
     'old': _ABK_SCRIPT_PATH + 'trailer_play.py)',
     'new': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)',
     'already_patched_check': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)',
     'description': 'AF3 trailer dialog - start through the add-on, not by file path'},
    {'addon_id': 'skin.arctic.fuse.3', 'not_found_ok': True,
     'rel_path': os.path.join('1080i', 'Dialog_DialogTrailer.xml'),
     'old': _ABK_SCRIPT_PATH + 'trailer_play.py)',
     'new': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)',
     'already_patched_check': 'RunPlugin(plugin://plugin.program.abukarimtools/?run=trailer_play)',
     'description': 'AF3 trailer Repeat - start through the add-on, not by file path'},

    {   # AF3 busy-loader waves (3.2.10): Background_BusyLoader shows the
        # resource.images.arctic.waves animation behind everything while
        # DialogBusy is up - i.e. right after a player is picked for a movie.
        # The Toggles entry "AF3: Waves While Loading" flips the skin setting
        # abk.nobusywaves; this always-on patch makes the loader obey it, so
        # the toggle takes effect instantly (no skin reload, no re-patching).
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Background.xml'),
        'not_found_ok': True,
        'old': '<visible>Window.IsVisible(DialogBusy.xml)</visible>',
        'new': ('<visible>Window.IsVisible(DialogBusy.xml) + '
                '!Skin.HasSetting(abk.nobusywaves)</visible>'),
        'already_patched_check': '!Skin.HasSetting(abk.nobusywaves)',
        'fallback_pattern': r'<visible>\s*Window\.IsVisible\(DialogBusy\.xml\)\s*</visible>',
        'fallback_repl': ('<visible>Window.IsVisible(DialogBusy.xml) + '
                          '!Skin.HasSetting(abk.nobusywaves)</visible>'),
        'description': 'AF3 busy loader - waves can be switched off (Toggles)',
    },

    # ── AF3: Lucent Look (4.6.8) - colours + glass dialogs ──
    # Phase 1 of the Lucent port to Arctic Fuse 3 (design after the Lucent skin
    # by djdirty60). Always-on and inert until Toggles > "AF3: Lucent Look"
    # sets the skin bool abk.lucent and picks one of the two colour themes:
    #  - two complete colour themes (every AF3 token) in colors/,
    #  - the glass panel textures (same files as the Glass Theme windows) in
    #    media/abk_lucent/,
    #  - Part_Background (the frame of ~30 AF3 dialogs and the Home / Search
    #    side panels): while abk.lucent is set the blur/outline layers hide and
    #    a Lucent glass body (shadow + panel + hairline edge) is drawn instead.
    # With the bool off AF3 looks exactly as unpatched.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Glass.xml'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'colors', 'Lucent Glass.xml'),
        'description': 'AF3 Lucent Look - colour theme Lucent Glass',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Glass AMOLED.xml'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'colors', 'Lucent Glass AMOLED.xml'),
        'description': 'AF3 Lucent Look - colour theme Lucent Glass AMOLED',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'panel.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent', 'media', 'lucent', 'panel.png'),
        'description': 'AF3 Lucent Look - texture panel.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'panel_edge.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent', 'media', 'lucent', 'panel_edge.png'),
        'description': 'AF3 Lucent Look - texture panel_edge.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'panel_shadow.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent', 'media', 'lucent', 'panel_shadow.png'),
        'description': 'AF3 Lucent Look - texture panel_shadow.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_Parts.xml'),
        'not_found_ok': True,
        'old': '                <control type="group">\n                    <include content="Part_Background_Blur" condition="$EXP[Exp_DialogTheme_IsAdaptive]">\n                        <param name="shadow">$PARAM[shadow]</param>\n                        <param name="transparency">$PARAM[transparency]</param>\n                    </include>\n                    <include content="Part_Background_Blur_Standard" condition="!$EXP[Exp_DialogTheme_IsAdaptive]">\n                        <param name="shadow">$PARAM[shadow]</param>\n                        <param name="transparency">$PARAM[transparency]</param>\n                    </include>\n                </control>\n                <include condition="$PARAM[include_glass]">Part_Background_Glass</include>',
        'new': '                <control type="group">\n                    <visible>!Skin.HasSetting(abk.lucent)</visible>  <!-- ABUKARIM: Lucent glass dialogs -->\n                    <include content="Part_Background_Blur" condition="$EXP[Exp_DialogTheme_IsAdaptive]">\n                        <param name="shadow">$PARAM[shadow]</param>\n                        <param name="transparency">$PARAM[transparency]</param>\n                    </include>\n                    <include content="Part_Background_Blur_Standard" condition="!$EXP[Exp_DialogTheme_IsAdaptive]">\n                        <param name="shadow">$PARAM[shadow]</param>\n                        <param name="transparency">$PARAM[transparency]</param>\n                    </include>\n                </control>\n                <control type="group">\n                    <visible>Skin.HasSetting(abk.lucent)</visible>\n                    <control type="image">\n                        <left>-40</left>\n                        <top>-40</top>\n                        <right>-40</right>\n                        <bottom>-40</bottom>\n                        <texture border="88">abk_lucent/panel_shadow.png</texture>\n                        <colordiffuse>shadow_hard</colordiffuse>\n                    </control>\n                    <control type="image">\n                        <texture border="48">abk_lucent/panel.png</texture>\n                        <colordiffuse>dialog_overlay</colordiffuse>\n                    </control>\n                    <control type="image">\n                        <texture border="48">abk_lucent/panel_edge.png</texture>\n                        <colordiffuse>overlay_hard</colordiffuse>\n                    </control>\n                </control>\n                <include condition="$PARAM[include_glass]">Part_Background_Glass</include>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass dialogs -->',
        'description': 'AF3 Lucent Look - glass dialog frame (Part_Background)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_Parts.xml'),
        'not_found_ok': True,
        'old': '            <visible>!Skin.String(Background.DialogImage,Onyx)</visible>\n            <texture colordiffuse="dialog_fg_06" border="20">common/dialog.png</texture>',
        'new': '            <visible>!Skin.String(Background.DialogImage,Onyx) + !Skin.HasSetting(abk.lucent)</visible>\n            <texture colordiffuse="dialog_fg_06" border="20">common/dialog.png</texture>',
        'already_patched_check': 'Onyx) + !Skin.HasSetting(abk.lucent)',
        'description': 'AF3 Lucent Look - no AF3 glass sheen over the Lucent body',
    },
    # 4.8.49: transparency back. 4.8.42 drew a solid layer (dialog_bg_90)
    # under the glass body, so dialogs / the Options panel hid the screen
    # behind them; the user wants the glass see-through again. This entry
    # REMOVES that layer where 4.8.42 put it (a stock AF3 file never had it,
    # so it is skipped there).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_Parts.xml'),
        'not_found_ok': True,
        'old': '                    <control type="image">  <!-- ABUKARIM: Lucent solid underlayer -->\n                        <texture border="48">abk_lucent/panel.png</texture>\n                        <colordiffuse>dialog_bg_90</colordiffuse>\n                    </control>\n                    <control type="image">\n                        <texture border="48">abk_lucent/panel.png</texture>\n                        <colordiffuse>dialog_overlay</colordiffuse>\n                    </control>',
        'new': '                    <control type="image">\n                        <texture border="48">abk_lucent/panel.png</texture>\n                        <colordiffuse>dialog_overlay</colordiffuse>\n                    </control>',
        'already_patched_check': None,       # nothing to look for: 'old' gone = done
        'description': 'AF3 Lucent Look - transparency back (remove the 4.8.42 solid underlayer)',
    },
    # 4.8.53: the glass body reads its colour from $VAR[ABK_Lucent_Glass]
    # (Includes_ABK_Lucent.xml), so the transparency can be chosen in
    # Toggles > AF3: Lucent Look. Must stay AFTER the 4.8.49 entry above.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_Parts.xml'),
        'not_found_ok': True,
        'old': '                        <texture border="48">abk_lucent/panel.png</texture>\n                        <colordiffuse>dialog_overlay</colordiffuse>',
        'new': '                        <texture border="48">abk_lucent/panel.png</texture>\n                        <colordiffuse>$VAR[ABK_Lucent_Glass]</colordiffuse>  <!-- ABUKARIM: Lucent glass transparency -->',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass transparency -->',
        'description': 'AF3 Lucent Look - choosable glass transparency',
    },
    # 4.8.54: glass on the photos - the info pills (Home Spotlight / info
    # page / OSD info line: "i", 4K ULTRA HD, DOLBY VISION ...) and the
    # Spotlight Play / More Information circles become see-through glass with
    # white text and icons while the Lucent Look is on (conditional includes
    # in front of AF3's own tags; Includes_ABK_Lucent.xml).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <width min="$PARAM[min_width]">$PARAM[width]</width>\n                <texturefocus colordiffuse="$PARAM[colordiffuse]_$PARAM[fill]" border="4">flags/blank.png</texturefocus>',
        'new': '                <width min="$PARAM[min_width]">$PARAM[width]</width>\n                <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassPill</include>  <!-- ABUKARIM: Lucent glass pill text -->\n                <texturefocus colordiffuse="$PARAM[colordiffuse]_$PARAM[fill]" border="4">flags/blank.png</texturefocus>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass pill text -->',
        'description': 'AF3 Lucent Look - glass info pills (text)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <width>$PARAM[width]</width>\n                <control type="image">\n                    <texture colordiffuse="$PARAM[colordiffuse]_90" border="4">flags/blank.png</texture>',
        'new': '                <width>$PARAM[width]</width>\n                <control type="image">\n                    <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassPillBg</include>  <!-- ABUKARIM: Lucent glass pill icon -->\n                    <texture colordiffuse="$PARAM[colordiffuse]_90" border="4">flags/blank.png</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass pill icon -->',
        'description': 'AF3 Lucent Look - glass info pills (icon plate)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                    <control type="image">\n                        <texture colordiffuse="ff1a1a1a">$PARAM[icon]</texture>',
        'new': '                    <control type="image">\n                        <include content="ABK_Lucent_GlassIcon" condition="Skin.HasSetting(abk.lucent)"><param name="icon">$PARAM[icon]</param></include>  <!-- ABUKARIM: Lucent glass pill glyph -->\n                        <texture colordiffuse="ff1a1a1a">$PARAM[icon]</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass pill glyph -->',
        'description': 'AF3 Lucent Look - glass info pills (white icon)',
    },
    # AF3 3.5.7+: the pill textures became $PARAM[texture] / $PARAM[border] and
    # Info_Line_Pill_Box moved its width out, so the two anchors above stopped
    # matching while the white-glyph patch still applied - a white "i" on the
    # solid white pill. Twins for the new markup (same markers, one applies).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <width min="$PARAM[min_width]">$PARAM[width]</width>\n                <texturefocus colordiffuse="$PARAM[colordiffuse]_$PARAM[fill]" border="$PARAM[border]">$PARAM[texture]</texturefocus>',
        'new': '                <width min="$PARAM[min_width]">$PARAM[width]</width>\n                <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassPill</include>  <!-- ABUKARIM: Lucent glass pill text -->\n                <texturefocus colordiffuse="$PARAM[colordiffuse]_$PARAM[fill]" border="$PARAM[border]">$PARAM[texture]</texturefocus>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass pill text -->',
        'description': 'AF3 Lucent Look - glass info pills (text, 3.5.7)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <include>Dimension_Info_Line_Pillbox</include>\n                <control type="image">\n                    <texture colordiffuse="$PARAM[colordiffuse]_90" border="4">flags/blank.png</texture>',
        'new': '                <include>Dimension_Info_Line_Pillbox</include>\n                <control type="image">\n                    <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassPillBg</include>  <!-- ABUKARIM: Lucent glass pill icon -->\n                    <texture colordiffuse="$PARAM[colordiffuse]_90" border="4">flags/blank.png</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass pill icon -->',
        'description': 'AF3 Lucent Look - glass info pills (icon plate, 3.5.7)',
    },
    # 5.2.15: the star-rating pill keeps AF3's own solid look with the Glass
    # Look on (dark stars on a solid pill - on the glass plate they were dark on
    # grey). Info_Line_Pill_Box gets an "abk_solid" switch (default false), the
    # glass plate include above skips a solid pill, and the stars ask for one.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '    <include name="Info_Line_Pill_Box">\n        <definition>',
        'new': '    <include name="Info_Line_Pill_Box">\n        <param name="abk_solid">false</param>  <!-- ABUKARIM: solid pill switch -->\n        <definition>',
        'already_patched_check': '<!-- ABUKARIM: solid pill switch -->',
        'description': 'AF3 Lucent Look - solid pill switch (Info_Line_Pill_Box)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassPillBg</include>  <!-- ABUKARIM: Lucent glass pill icon -->',
        'new': '<include condition="Skin.HasSetting(abk.lucent) + !$PARAM[abk_solid]">ABK_Lucent_GlassPillBg</include>  <!-- ABUKARIM: Lucent glass pill icon --><!-- ABUKARIM: solid pills stay solid -->',
        'already_patched_check': '<!-- ABUKARIM: solid pills stay solid -->',
        'description': 'AF3 Lucent Look - glass plate skips solid pills',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '            <include content="Info_Line_Pill_Box" condition="$PARAM[tags]">\n                <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                <width>140</width>',
        'new': '            <include content="Info_Line_Pill_Box" condition="$PARAM[tags]">\n                <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                <param name="abk_solid">true</param>  <!-- ABUKARIM: star pill solid -->\n                <width>140</width>',
        'already_patched_check': '<!-- ABUKARIM: star pill solid -->',
        'description': 'AF3 Lucent Look - star-rating pill stays solid',
    },
    # 5.2.16: the Piers AF3 draws the stars of the Pillbox style and of the
    # Default OSD tags through its own Info_Line_StarRating_Tags_ABK - solid too.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '    <include name="Info_Line_StarRating_Tags_ABK">\n        <param name="visible">true</param>\n        <definition>\n            <include content="Info_Line_Pill_Box">\n                <param name="colordiffuse">$PARAM[colordiffuse]</param>\n',
        'new': '    <include name="Info_Line_StarRating_Tags_ABK">\n        <param name="visible">true</param>\n        <definition>\n            <include content="Info_Line_Pill_Box">\n                <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                <param name="abk_solid">true</param>  <!-- ABUKARIM: star pill solid (Tags_ABK) -->\n',
        'already_patched_check': '<!-- ABUKARIM: star pill solid (Tags_ABK) -->',
        'description': 'AF3 Lucent Look - star-rating pill stays solid (Pillbox / Default OSD)',
    },
    # 5.2.31: Lucent Look keeps the stock AF3 star colours on the info line -
    # gold (yellow_star) with colour ratings, white otherwise - instead of the
    # Pillbox style's solid white star pill with dark stars.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <param name="colordiffuse">yellow_star</param>\n                <param name="rating">$PARAM[rating]</param>\n                <param name="visible">$PARAM[visible] + !Skin.HasSetting(Info.EnablePillboxStyle)</param>\n',
        'new': '                <param name="colordiffuse">yellow_star</param>\n                <param name="rating">$PARAM[rating]</param>\n                <param name="visible">$PARAM[visible] + [!Skin.HasSetting(Info.EnablePillboxStyle) | Skin.HasSetting(abk.lucent)]</param>  <!-- ABUKARIM: Lucent stock stars a -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent stock stars a -->',
        'description': 'AF3 Lucent Look - stock star colours (gold stars)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <param name="colordiffuse">$PARAM[colordiffuse]_90</param>\n                <param name="rating">$PARAM[rating]</param>\n                <param name="visible">$PARAM[visible] + !Skin.HasSetting(Info.EnablePillboxStyle)</param>\n                <param name="left">-10</param>\n',
        'new': '                <param name="colordiffuse">$PARAM[colordiffuse]_90</param>\n                <param name="rating">$PARAM[rating]</param>\n                <param name="visible">$PARAM[visible] + [!Skin.HasSetting(Info.EnablePillboxStyle) | Skin.HasSetting(abk.lucent)]</param>  <!-- ABUKARIM: Lucent stock stars b -->\n                <param name="left">-10</param>\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent stock stars b -->',
        'description': 'AF3 Lucent Look - stock star colours (Text style stars)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '            <include content="Info_Line_Divider" condition="!$PARAM[tags] + $PARAM[divider]">\n                <param name="visible">$PARAM[visible] + !Skin.HasSetting(Info.EnablePillboxStyle)</param>\n',
        'new': '            <include content="Info_Line_Divider" condition="!$PARAM[tags] + $PARAM[divider]">\n                <param name="visible">$PARAM[visible] + [!Skin.HasSetting(Info.EnablePillboxStyle) | Skin.HasSetting(abk.lucent)]</param>  <!-- ABUKARIM: Lucent stock stars c -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent stock stars c -->',
        'description': 'AF3 Lucent Look - stock star colours (Text style divider)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                <param name="visible">$PARAM[visible] + Skin.HasSetting(Info.EnablePillboxStyle)</param>\n',
        'new': '                <param name="visible">$PARAM[visible] + Skin.HasSetting(Info.EnablePillboxStyle) + !Skin.HasSetting(abk.lucent)</param>  <!-- ABUKARIM: Lucent stock stars d -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent stock stars d -->',
        'description': 'AF3 Lucent Look - stock star colours (no white star pill)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'not_found_ok': True,
        'old': '                    <control type="image">\n                        <texture colordiffuse="main_fg_100">diffuse/circle/circle_120.png</texture>',
        'new': '                    <control type="image">\n                        <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassCircle</include>  <!-- ABUKARIM: Lucent glass spotlight button -->\n                        <texture colordiffuse="main_fg_100">diffuse/circle/circle_120.png</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass spotlight button -->',
        'description': 'AF3 Lucent Look - glass Spotlight buttons (circle)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'not_found_ok': True,
        'old': '                        <bordersize>$PARAM[bordersize]</bordersize>\n                        <texture background="true" colordiffuse="main_bg_90">$PARAM[image]</texture>',
        'new': '                        <bordersize>$PARAM[bordersize]</bordersize>\n                        <include content="ABK_Lucent_GlassCircleIcon" condition="Skin.HasSetting(abk.lucent)"><param name="image">$PARAM[image]</param></include>  <!-- ABUKARIM: Lucent glass spotlight icon -->\n                        <texture background="true" colordiffuse="main_bg_90">$PARAM[image]</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass spotlight icon -->',
        'description': 'AF3 Lucent Look - glass Spotlight buttons (white icon)',
    },
    # 5.2.45: AF3 3.8.6 loads shipped textures directly (no background="true")
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Hubs.xml'),
        'not_found_ok': True,
        'old': '                        <bordersize>$PARAM[bordersize]</bordersize>\n                        <texture colordiffuse="main_bg_90">$PARAM[image]</texture>',
        'new': '                        <bordersize>$PARAM[bordersize]</bordersize>\n                        <include content="ABK_Lucent_GlassCircleIcon" condition="Skin.HasSetting(abk.lucent)"><param name="image">$PARAM[image]</param></include>  <!-- ABUKARIM: Lucent glass spotlight icon -->\n                        <texture colordiffuse="main_bg_90">$PARAM[image]</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent glass spotlight icon -->',
        'description': 'AF3 Lucent Look - glass Spotlight buttons (white icon, 3.8.6)',
    },
    # 4.8.65: the name of the focused button under the AF3 player's buttons
    # (Includes_ABK_Lucent.xml ABK_OSD_ButtonLabel), like the Lucent Player.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '                        <include>PPI_Button</include>\n                    </control>\n                </control>\n',
        'new': '                        <include>PPI_Button</include>\n                    </control>\n                    <include>ABK_OSD_ButtonLabel</include>  <!-- ABUKARIM: OSD button names -->\n                </control>\n',
        'already_patched_check': '<!-- ABUKARIM: OSD button names -->',
        'description': 'AF3 player - name of the focused button under the button row',
    },
    # 4.8.64: the glass pill behind the Home header's system stats (4.8.55)
    # is gone - this entry takes its include line back out where 4.8.55 put it
    # (stock AF3 never had it, so it is skipped there).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'not_found_ok': True,
        'old': '            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_GlassStats</include>  <!-- ABUKARIM: Lucent glass stats -->\n',
        'new': '',
        'already_patched_check': None,       # nothing to look for: 'old' gone = done
        'description': 'AF3 Lucent Look - remove the glass pill behind the system stats',
    },

    # 4.8.56: glyph icons (Fen Light menu icons, AB Tools node icons) never
    # turned dark on focus: AF3 only tints Kodi's Default*.png icons, and the
    # fork's Exp_Focus_IconTileOnWhite even hides the light tile for plugin
    # PNG folders. With Lucent on, glyphs keep the light tile and turn dark.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'not_found_ok': True,
        'old': '            <control type="image">\n                <texture background="true" diffuse="$PARAM[diffuse]">$PARAM[icon]</texture>\n                <aspectratio scalediffuse="false">$PARAM[aspectratio]</aspectratio>\n                <visible>![String.IsEqual($PARAM[listitem].Art(thumb),$PARAM[listitem].Icon)',
        'new': '            <control type="image">\n                <include content="Object_ColorDiffuse" condition="$PARAM[selected]">  <!-- ABUKARIM: Lucent glyph focus -->\n                    <param name="colordiffuse">$VAR[ABK_Lucent_GlyphFocus]</param>\n                </include>\n                <texture background="true" diffuse="$PARAM[diffuse]">$PARAM[icon]</texture>\n                <aspectratio scalediffuse="false">$PARAM[aspectratio]</aspectratio>\n                <visible>![String.IsEqual($PARAM[listitem].Art(thumb),$PARAM[listitem].Icon)',
        'already_patched_check': '<!-- ABUKARIM: Lucent glyph focus -->',
        'description': 'AF3 Lucent Look - glyph icons turn dark on focus',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Expressions.xml'),
        'not_found_ok': True,
        'old': '+ !String.StartsWith(ListItem.Icon,Default)]</expression>',
        'new': '+ !String.StartsWith(ListItem.Icon,Default) + !$EXP[ABK_Lucent_GlyphTile]]</expression>  <!-- ABUKARIM: Lucent glyph tile -->',
        'already_patched_check': '<!-- ABUKARIM: Lucent glyph tile -->',
        'description': 'AF3 Lucent Look - keep the focus tile behind glyph icons',
    },

    # 4.12.68: Lucent - the shortcut / widget editor (Layout_Shortcuts) darkens
    # the WHOLE focused row (fadediffuse ff333333 on the row group), so on the
    # light focus pill the item icon turned into a black circle. With Lucent
    # on, the row group no longer darkens; only the text groups do (dark text
    # on the light pill) and the icon keeps its own colours.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Layouts.xml'),
        'not_found_ok': True,
        'old': 'end="ff333333" condition="!String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !Skin.HasSetting(RevertSelectedText)">Conditional</animation>\n',
        'new': 'end="ff333333" condition="!Skin.HasSetting(abk.lucent) + !String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !Skin.HasSetting(RevertSelectedText)">Conditional</animation>  <!-- ABUKARIM: Lucent shortcut icon -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent shortcut icon -->',
        'description': 'AF3 Lucent Look - shortcut editor: the focused row icon keeps its colours',
    },
    # 5.2.30: AF3 3.8.4 (Piers 55.12.66 / Omega 55.12.47) reads "revert
    # selected text" through $EXP[Exp_RevertSelectedText] (per skin user).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Layouts.xml'),
        'not_found_ok': True,
        'old': 'end="ff333333" condition="!String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !$EXP[Exp_RevertSelectedText]">Conditional</animation>\n',
        'new': 'end="ff333333" condition="!Skin.HasSetting(abk.lucent) + !String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !$EXP[Exp_RevertSelectedText]">Conditional</animation>  <!-- ABUKARIM: Lucent shortcut icon -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent shortcut icon -->',
        'description': 'AF3 Lucent Look - shortcut editor: the focused row icon keeps its colours (3.8.4)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Layouts.xml'),
        'not_found_ok': True,
        'old': '                    <left>120</left>\n                    <right>0</right>\n                    <visible>![$PARAM[detailed]]</visible>\n',
        'new': '                    <left>120</left>\n                    <right>0</right>\n                    <visible>![$PARAM[detailed]]</visible>\n' + '                    <animation effect="fadediffuse" start="ffffffff" end="ff333333" condition="Skin.HasSetting(abk.lucent) + !String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !Skin.HasSetting(RevertSelectedText)">Conditional</animation>  <!-- ABUKARIM: Lucent shortcut text a -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent shortcut text a -->',
        'description': 'AF3 Lucent Look - shortcut editor: dark text on the focus pill (a)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Layouts.xml'),
        'not_found_ok': True,
        'old': '                    <left>120</left>\n                    <right>200</right>\n                    <visible>$PARAM[detailed]</visible>\n',
        'new': '                    <left>120</left>\n                    <right>200</right>\n                    <visible>$PARAM[detailed]</visible>\n' + '                    <animation effect="fadediffuse" start="ffffffff" end="ff333333" condition="Skin.HasSetting(abk.lucent) + !String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !Skin.HasSetting(RevertSelectedText)">Conditional</animation>  <!-- ABUKARIM: Lucent shortcut text b -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent shortcut text b -->',
        'description': 'AF3 Lucent Look - shortcut editor: dark text on the focus pill (b)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Layouts.xml'),
        'not_found_ok': True,
        'old': '                <control type="group">\n                    <visible>$PARAM[detailed]</visible>\n\n                    <right>20</right>\n',
        'new': '                <control type="group">\n                    <visible>$PARAM[detailed]</visible>\n\n                    <right>20</right>\n' + '                    <animation effect="fadediffuse" start="ffffffff" end="ff333333" condition="Skin.HasSetting(abk.lucent) + !String.IsEqual(ListItem.Property(disabled),True) + $PARAM[selected] + !Skin.HasSetting(RevertSelectedText)">Conditional</animation>  <!-- ABUKARIM: Lucent shortcut text c -->\n',
        'already_patched_check': '<!-- ABUKARIM: Lucent shortcut text c -->',
        'description': 'AF3 Lucent Look - shortcut editor: dark text on the focus pill (c)',
    },

    # ── AF3: Lucent Look, phase 2 (4.6.9) - the player ──
    # Thin glass progress bar, glass OSD buttons (white when focused, dark
    # icon), bold time / dimmed duration. Definitions live in our own
    # Includes_ABK_Lucent.xml; the AF3 edits below only insert includes that
    # are gated on Skin.HasSetting(abk.lucent). Kodi uses the FIRST texture /
    # textcolor / font tag of a control, so an include placed before AF3's own
    # tag wins only while the Lucent Look is on. TinyPPI is not touched.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_ABK_Lucent.xml'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'Includes_ABK_Lucent.xml'),
        'description': 'AF3 Lucent Look - player includes (Includes_ABK_Lucent.xml)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'pill6.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent', 'media', 'lucent', 'pill6.png'),
        'description': 'AF3 Lucent Look - texture pill6.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes.xml'),
        'not_found_ok': True,
        'old': '    <include file="Includes_OSD.xml" />',
        'new': '    <include file="Includes_OSD.xml" />\n    <include file="Includes_ABK_Lucent.xml" />  <!-- ABUKARIM: Lucent Look -->',
        'already_patched_check': 'Includes_ABK_Lucent.xml',
        'description': 'AF3 Lucent Look - register Includes_ABK_Lucent.xml',
    },

    # ── AF3: Installation Wizard progress pill (4.7.4) ──
    # A skin <visible> dialog (Custom_1789) that Kodi opens by itself while
    # Window(Home).Property(abk.setup.banner) is set: it stays on top of Home
    # and the hubs and survives skin reloads - exactly when the setup backdrop
    # has to step aside. Always on; 'setup_banner' lets setup apply just these
    # at step 0 (setup_flow.install_banner).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1789_ABK_Setup.xml'),
        'inject_file': True, 'binary': True, 'replace': True, 'not_found_ok': True,
        'setup_banner': True,
        'inject_source': os.path.join('resources', 'af3_setup', 'Custom_1789_ABK_Setup.xml'),
        'description': 'AF3 setup progress pill - window (Custom_1789_ABK_Setup.xml)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_setup', 'panel.png'),
        'inject_file': True, 'binary': True, 'replace': True, 'not_found_ok': True,
        'setup_banner': True,
        'inject_source': os.path.join('resources', 'af3_setup', 'media', 'panel.png'),
        'description': 'AF3 setup progress pill - texture panel.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_setup', 'ring.png'),
        'inject_file': True, 'binary': True, 'replace': True, 'not_found_ok': True,
        'setup_banner': True,
        'inject_source': os.path.join('resources', 'af3_setup', 'media', 'ring.png'),
        'description': 'AF3 setup progress pill - texture ring.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_setup', 'seg.png'),
        'inject_file': True, 'binary': True, 'replace': True, 'not_found_ok': True,
        'setup_banner': True,
        'inject_source': os.path.join('resources', 'af3_setup', 'media', 'seg.png'),
        'description': 'AF3 setup progress pill - texture seg.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Defaults.xml'),
        'not_found_ok': True,
        'old': '<include>Texture_Circle_Highlight_Focus_V</include>\n            <texturenofocus colordiffuse="$PARAM[back_colordiffuse]">common/circle.png</texturenofocus>',
        'new': '<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSD_Button_Textures</include>  <!-- ABUKARIM: Lucent OSD buttons -->\n            <include>Texture_Circle_Highlight_Focus_V</include>\n            <texturenofocus colordiffuse="$PARAM[back_colordiffuse]">common/circle.png</texturenofocus>',
        'already_patched_check': '<!-- ABUKARIM: Lucent OSD buttons -->',
        'description': 'AF3 Lucent Look - glass OSD buttons',
    },
    {   # 5.2.28: AF3 3.8.1 (d882c45) - the round OSD buttons focus with the _H gradient highlight
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Defaults.xml'),
        'not_found_ok': True,
        'old': '<include>Texture_Circle_Highlight_Focus_H</include>\n            <texturenofocus colordiffuse="$PARAM[back_colordiffuse]">common/circle.png</texturenofocus>',
        'new': '<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSD_Button_Textures</include>  <!-- ABUKARIM: Lucent OSD buttons -->\n            <include>Texture_Circle_Highlight_Focus_H</include>\n            <texturenofocus colordiffuse="$PARAM[back_colordiffuse]">common/circle.png</texturenofocus>',
        'already_patched_check': '<!-- ABUKARIM: Lucent OSD buttons -->',
        'description': 'AF3 Lucent Look - glass OSD buttons (3.8.1)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<texture colordiffuse="$VAR[ColorSelected]" flipx="$PARAM[flipx]">$PARAM[icon]</texture>',
        'new': '<include content="ABK_Lucent_IconFocus" condition="Skin.HasSetting(abk.lucent)">  <!-- ABUKARIM: Lucent focused icon -->\n                            <param name="icon">$PARAM[icon]</param>\n                            <param name="flipx">$PARAM[flipx]</param>\n                        </include>\n                        <texture colordiffuse="$VAR[ColorSelected]" flipx="$PARAM[flipx]">$PARAM[icon]</texture>',
        'already_patched_check': '<!-- ABUKARIM: Lucent focused icon -->',
        'description': 'AF3 Lucent Look - dark icon on the focused OSD button',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<label>$VAR[Label_OSD_Time]</label>\n            <textcolor>panel_fg_100</textcolor>',
        'new': '<label>$VAR[Label_OSD_Time]</label>\n            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_TimeLabel</include>  <!-- ABUKARIM: Lucent time -->\n            <textcolor>panel_fg_100</textcolor>',
        'already_patched_check': '<!-- ABUKARIM: Lucent time -->',
        'description': 'AF3 Lucent Look - bold play time',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<label>$VAR[Label_OSD_Duration]</label>\n            <textcolor>panel_fg_100</textcolor>',
        'new': '<label>$VAR[Label_OSD_Duration]</label>\n            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_DurationLabel</include>  <!-- ABUKARIM: Lucent duration -->\n            <textcolor>panel_fg_100</textcolor>',
        'already_patched_check': '<!-- ABUKARIM: Lucent duration -->',
        'description': 'AF3 Lucent Look - dimmed duration',
    },
    {   # AF3 3.5.7 renamed panel_fg_100 -> main_fg_100 on the OSD time labels
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<label>$VAR[Label_OSD_Time]</label>\n            <textcolor>main_fg_100</textcolor>',
        'new': '<label>$VAR[Label_OSD_Time]</label>\n            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_TimeLabel</include>  <!-- ABUKARIM: Lucent time -->\n            <textcolor>main_fg_100</textcolor>',
        'already_patched_check': '<!-- ABUKARIM: Lucent time -->',
        'description': 'AF3 Lucent Look - bold play time (3.5.7)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<label>$VAR[Label_OSD_Duration]</label>\n            <textcolor>main_fg_100</textcolor>',
        'new': '<label>$VAR[Label_OSD_Duration]</label>\n            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_DurationLabel</include>  <!-- ABUKARIM: Lucent duration -->\n            <textcolor>main_fg_100</textcolor>',
        'already_patched_check': '<!-- ABUKARIM: Lucent duration -->',
        'description': 'AF3 Lucent Look - dimmed duration (3.5.7)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<include name="OSD_Progress_BarControls">',
        'new': '<include name="OSD_Progress_BarControls">\n        <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_Progress</include>  <!-- ABUKARIM: Lucent progress -->',
        'already_patched_check': '<!-- ABUKARIM: Lucent progress -->',
        'description': 'AF3 Lucent Look - thin glass progress bar',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<!-- Cache Line -->\n        <control type="group">\n            <height>12</height>',
        'new': '<!-- Cache Line -->\n        <control type="group">\n            <visible>!Skin.HasSetting(abk.lucent)</visible>  <!-- ABUKARIM: Lucent hides AF3 cache -->\n            <height>12</height>',
        'already_patched_check': '<!-- ABUKARIM: Lucent hides AF3 cache -->',
        'description': 'AF3 Lucent Look - AF3 cache line off',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<info>Player.Progress</info>\n            <visible>Player.HasMedia + !Pvr.IsPlayingTv</visible>',
        'new': '<info>Player.Progress</info>\n            <visible>Player.HasMedia + !Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)</visible>',
        'already_patched_check': 'Player.HasMedia + !Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)',
        'description': 'AF3 Lucent Look - AF3 progress bar off',
    },
    {   # 5.2.28: AF3 3.8.1 (d882c45) - the bars are Object_ProgressBar includes with a gradient
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': ('<param name="info">Player.Progress</param>\n'
                '            <param name="percent">Control.GetLabel(499)</param>\n'
                '            <width>100%</width>\n'
                '            <height>12</height>\n'
                '            <visible>Player.HasMedia + !Pvr.IsPlayingTv</visible>'),
        'new': ('<param name="info">Player.Progress</param>\n'
                '            <param name="percent">Control.GetLabel(499)</param>\n'
                '            <width>100%</width>\n'
                '            <height>12</height>\n'
                '            <visible>Player.HasMedia + !Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)</visible>'),
        'already_patched_check': 'Player.HasMedia + !Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)',
        'description': 'AF3 Lucent Look - AF3 progress bar off (3.8.1)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '<info>PVR.EpgEventProgress</info>\n            <visible>Pvr.IsPlayingTv</visible>',
        'new': '<info>PVR.EpgEventProgress</info>\n            <visible>Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)</visible>',
        'already_patched_check': '<visible>Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)</visible>',
        'description': 'AF3 Lucent Look - AF3 live TV bar off',
    },
    {   # 5.2.28: AF3 3.8.1 (d882c45)
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': ('<param name="info">PVR.EpgEventProgress</param>\n'
                '            <param name="percent">Control.GetLabel(498)</param>\n'
                '            <width>100%</width>\n'
                '            <height>12</height>\n'
                '            <visible>Pvr.IsPlayingTv</visible>'),
        'new': ('<param name="info">PVR.EpgEventProgress</param>\n'
                '            <param name="percent">Control.GetLabel(498)</param>\n'
                '            <width>100%</width>\n'
                '            <height>12</height>\n'
                '            <visible>Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)</visible>'),
        'already_patched_check': '<visible>Pvr.IsPlayingTv + !Skin.HasSetting(abk.lucent)</visible>',
        'description': 'AF3 Lucent Look - AF3 live TV bar off (3.8.1)',
    },

    # ── AF3: Lucent Look, phase 3 (4.6.10) - the info page ──
    # The action buttons of the video info page (Play, Trailer, Trakt, ...,
    # Options - grouplists 9000 in Includes_DialogInfo.xml) and the plot
    # dialog tabs all come from Button_Underline_Switcher. While abk.lucent is
    # set they become Lucent pills (first tag wins, see phase 2) and the two
    # info-page rows use a tighter gap. Definitions in Includes_ABK_Lucent.xml.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'pill60.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent', 'media', 'lucent', 'pill60.png'),
        'description': 'AF3 Lucent Look - texture pill60.png',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Buttons.xml'),
        'not_found_ok': True,
        'old': '            <control type="$PARAM[control]" id="$PARAM[id]">\n                <nested />\n                <width>auto</width>',
        'new': '            <control type="$PARAM[control]" id="$PARAM[id]">\n                <nested />\n                <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_PillButton</include>  <!-- ABUKARIM: Lucent pill buttons -->\n                <width>auto</width>',
        'already_patched_check': '<!-- ABUKARIM: Lucent pill buttons -->',
        'description': 'AF3 Lucent Look - pill action buttons (info page, plot tabs)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_DialogInfo.xml'),
        'not_found_ok': True,
        'old': '<itemgap>40</itemgap>\n                    <ondown>90001</ondown>',
        'new': '<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_PillGap</include>  <!-- ABUKARIM: Lucent pill gap 90001 -->\n                    <itemgap>40</itemgap>\n                    <ondown>90001</ondown>',
        'already_patched_check': '<!-- ABUKARIM: Lucent pill gap 90001 -->',
        'description': 'AF3 Lucent Look - tighter button row (info)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_DialogInfo.xml'),
        'not_found_ok': True,
        'old': '<itemgap>40</itemgap>\n                    <ondown>5000</ondown>',
        'new': '<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_PillGap</include>  <!-- ABUKARIM: Lucent pill gap 5000 -->\n                    <itemgap>40</itemgap>\n                    <ondown>5000</ondown>',
        'already_patched_check': '<!-- ABUKARIM: Lucent pill gap 5000 -->',
        'description': 'AF3 Lucent Look - tighter button row (info, alt layout)',
    },

    # ── AF3: Lucent Look, phase 4 (4.6.11) - Lucent focus ──
    # Lucent focuses with a solid white highlight and dark text. AF3's own
    # default is the same (ColorHighlight ffffffff, ColorSelected ff272727),
    # so every AF3 view already supports it; while abk.lucent is set the four
    # focus variables take the Lucent values first, over the user's chosen
    # focus colour / "revert selected text". Variables are live: no reload.
    # 4.6.12: optional - skin bool abk.lucent.ownfocus (Toggles > AF3: Lucent
    # Look > "Focus colour") keeps the user's own focus colour. The regex
    # fallback upgrades a skin patched by 4.6.11 in place.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Colors.xml'),
        'not_found_ok': True,
        'old': '<variable name="ColorHighlight">\n        <value condition="!',
        'new': '<variable name="ColorHighlight">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->\n        <value condition="!',
        'already_patched_check': '<variable name="ColorHighlight">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->',
        'fallback_pattern': '(<variable name="ColorHighlight">\\n)        <value condition="Skin\\.HasSetting\\(abk\\.lucent\\)">[0-9a-fA-F]{8}</value>  <!-- ABUKARIM: Lucent focus -->\\n',
        'fallback_repl': '\\g<1>        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->\n',
        'description': 'AF3 Lucent Look - Lucent focus (ColorHighlight)',
    },
    # 5.2.30: AF3 3.8.4 moved ColorHighlight out of Includes_Colors.xml: the
    # default palette (no skin user) and the per-skin-user template that
    # skinvariables turns into each user's palette.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_DefaultPalette.xml'),
        'not_found_ok': True,
        'old': '<variable name="ColorHighlight">\n        <value condition="!',
        'new': '<variable name="ColorHighlight">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->\n        <value condition="!',
        'already_patched_check': '<variable name="ColorHighlight">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->',
        'description': 'AF3 Lucent Look - Lucent focus (ColorHighlight, 3.8.4 default palette)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('shortcuts', 'skinvariables-skinusers.xmltemplate'),
        'not_found_ok': True,
        'old': '<variable name="ColorHighlight">\n        <value condition="!',
        'new': '<variable name="ColorHighlight">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->\n        <value condition="!',
        'already_patched_check': '<variable name="ColorHighlight">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->',
        'description': 'AF3 Lucent Look - Lucent focus (ColorHighlight, 3.8.4 skin users)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Colors.xml'),
        'not_found_ok': True,
        'old': '<variable name="ColorSelected_30">\n        <value condition="!',
        'new': '<variable name="ColorSelected_30">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">4d0b1119</value>  <!-- ABUKARIM: Lucent focus -->\n        <value condition="!',
        'already_patched_check': '<variable name="ColorSelected_30">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">4d0b1119</value>  <!-- ABUKARIM: Lucent focus -->',
        'fallback_pattern': '(<variable name="ColorSelected_30">\\n)        <value condition="Skin\\.HasSetting\\(abk\\.lucent\\)">[0-9a-fA-F]{8}</value>  <!-- ABUKARIM: Lucent focus -->\\n',
        'fallback_repl': '\\g<1>        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">4d0b1119</value>  <!-- ABUKARIM: Lucent focus -->\n',
        'description': 'AF3 Lucent Look - Lucent focus (ColorSelected_30)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Colors.xml'),
        'not_found_ok': True,
        'old': '<variable name="ColorSelected">\n        <value condition="!',
        'new': '<variable name="ColorSelected">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ff0b1119</value>  <!-- ABUKARIM: Lucent focus -->\n        <value condition="!',
        'already_patched_check': '<variable name="ColorSelected">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ff0b1119</value>  <!-- ABUKARIM: Lucent focus -->',
        'fallback_pattern': '(<variable name="ColorSelected">\\n)        <value condition="Skin\\.HasSetting\\(abk\\.lucent\\)">[0-9a-fA-F]{8}</value>  <!-- ABUKARIM: Lucent focus -->\\n',
        'fallback_repl': '\\g<1>        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ff0b1119</value>  <!-- ABUKARIM: Lucent focus -->\n',
        'description': 'AF3 Lucent Look - Lucent focus (ColorSelected)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Colors.xml'),
        'not_found_ok': True,
        'old': '<variable name="ColorSelectedInverted">\n        <value condition="!',
        'new': '<variable name="ColorSelectedInverted">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->\n        <value condition="!',
        'already_patched_check': '<variable name="ColorSelectedInverted">\n        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->',
        'fallback_pattern': '(<variable name="ColorSelectedInverted">\\n)        <value condition="Skin\\.HasSetting\\(abk\\.lucent\\)">[0-9a-fA-F]{8}</value>  <!-- ABUKARIM: Lucent focus -->\\n',
        'fallback_repl': '\\g<1>        <value condition="Skin.HasSetting(abk.lucent) + !Skin.HasSetting(abk.lucent.ownfocus)">ffffffff</value>  <!-- ABUKARIM: Lucent focus -->\n',
        'description': 'AF3 Lucent Look - Lucent focus (ColorSelectedInverted)',
    },

    # ── AF3: Lucent Look (4.8.51) - the 4.8.47 / 4.8.48 colours removed ──
    # The Lucent accent colours (4.8.47) and the Colours window (4.8.48) are
    # gone. These entries take their lines out of Includes_Colors.xml where
    # they were patched in (the Lucent white focus value stays); a stock file
    # never had them, so they are skipped there.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Colors.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': '[ \\t]*<value condition="[^"\\n]*">[^<\\n]*</value>  <!-- ABUKARIM: Lucent highlight -->\\r?\\n',
        'fallback_repl': '',
        'count': 0,
        'description': 'AF3 Lucent Look - remove the 4.8.4x highlight lines',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Colors.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': '[ \\t]*<value condition="[^"\\n]*">[^<\\n]*</value>  <!-- ABUKARIM: Lucent accent -->\\r?\\n',
        'fallback_repl': '',
        'count': 0,
        'description': 'AF3 Lucent Look - remove the 4.8.4x accent lines',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Vaporwave.xml'),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Lucent Look - remove the 4.8.48 colour theme Lucent Vaporwave',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Aqua.xml'),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Lucent Look - remove the 4.8.48 colour theme Lucent Aqua',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Sunset.xml'),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Lucent Look - remove the 4.8.48 colour theme Lucent Sunset',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Slate.xml'),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Lucent Look - remove the 4.8.48 colour theme Lucent Slate',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('colors', 'Lucent Midnight.xml'),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Lucent Look - remove the 4.8.48 colour theme Lucent Midnight',
    },

    # ── AF3: Lucent Look, phase 5 (4.6.14) - player icons ──
    # Thin rounded line icons in the Lucent style for the player buttons
    # (our own drawings, tools/gen_af3_lucent_icons.py - Lucent's PNGs are
    # not copied). Installed in media/abk_lucent/icons/. Gated on abk.lucent:
    #  - Image_OSD_PausePlay / PlayPause / SkipPrev / SkipNext take a Lucent
    #    value first;
    #  - the buttons with a fixed icon now read $VAR[ABK_LucentIcon_<key>],
    #    defined at the top of Includes_Images.xml with AF3's own icon as the
    #    fallback value, so nothing changes with the look off. The block goes
    #    in first (regex after <includes>) so the variables always exist.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'play.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'play.png'),
        'description': 'AF3 Lucent Look - icon play',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'pause.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'pause.png'),
        'description': 'AF3 Lucent Look - icon pause',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'forward.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'forward.png'),
        'description': 'AF3 Lucent Look - icon forward',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'rewind.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'rewind.png'),
        'description': 'AF3 Lucent Look - icon rewind',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'prev.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'prev.png'),
        'description': 'AF3 Lucent Look - icon prev',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'next.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'next.png'),
        'description': 'AF3 Lucent Look - icon next',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'stop.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'stop.png'),
        'description': 'AF3 Lucent Look - icon stop',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'info.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'info.png'),
        'description': 'AF3 Lucent Look - icon info',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'audio.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'audio.png'),
        'description': 'AF3 Lucent Look - icon audio',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'subtitles.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'subtitles.png'),
        'description': 'AF3 Lucent Look - icon subtitles',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'video.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'video.png'),
        'description': 'AF3 Lucent Look - icon video',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'list.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'list.png'),
        'description': 'AF3 Lucent Look - icon list',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'record.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'record.png'),
        'description': 'AF3 Lucent Look - icon record',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'subcycler.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'subcycler.png'),
        'description': 'AF3 Lucent Look - icon subcycler',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'dexsync.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'dexsync.png'),
        'description': 'AF3 Lucent Look - icon dexsync',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'substyle.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'substyle.png'),
        'description': 'AF3 Lucent Look - icon substyle',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'ppi.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'ppi.png'),
        'description': 'AF3 Lucent Look - icon ppi',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABUKARIM: Lucent icons',
        'fallback_pattern': '(<includes>[ \\t]*\\r?\\n)',
        'fallback_repl': '\\g<1>    <!-- ABUKARIM: Lucent icons (AB Tools "AF3: Lucent Look"; AF3 icon when off) -->\n    <variable name="ABK_LucentIcon_list">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/list.png</value>\n        <value>special://skin/extras/icons/list.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_record">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/record.png</value>\n        <value>special://skin/extras/icons/record-vinyl.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_stop">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/stop.png</value>\n        <value>special://skin/extras/icons/stop.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_info">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/info.png</value>\n        <value>special://skin/extras/icons/info2.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_audio">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/audio.png</value>\n        <value>special://skin/extras/icons/volume.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_subtitles">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/subtitles.png</value>\n        <value>special://skin/extras/icons/quote.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_video">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/video.png</value>\n        <value>special://skin/extras/icons/video.png</value>\n    </variable>\n\n',
        'description': 'AF3 Lucent Look - icon variables (Includes_Images.xml)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '<variable name="Image_OSD_PausePlay">\n        <value condition="Player.Playing">',
        'new': '<variable name="Image_OSD_PausePlay">\n        <value condition="Skin.HasSetting(abk.lucent) + Player.Playing">abk_lucent/icons/pause.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/play.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="Player.Playing">',
        'already_patched_check': '<variable name="Image_OSD_PausePlay">\n        <value condition="Skin.HasSetting(abk.lucent) + Player.Playing">',
        'description': 'AF3 Lucent Look - play / pause icon (OSD open)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '$VAR[Image_OSD_PausePlay]</value>\n        <value condition="Player.Paused">special://skin/extras/icons/pause.png</value>',
        'new': '$VAR[Image_OSD_PausePlay]</value>\n        <value condition="Skin.HasSetting(abk.lucent) + Player.Paused">abk_lucent/icons/pause.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="Skin.HasSetting(abk.lucent) + Player.Forwarding">abk_lucent/icons/forward.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="Skin.HasSetting(abk.lucent) + Player.Rewinding">abk_lucent/icons/rewind.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/play.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="Player.Paused">special://skin/extras/icons/pause.png</value>',
        'already_patched_check': '<value condition="Skin.HasSetting(abk.lucent) + Player.Paused">abk_lucent/icons/pause.png',
        'description': 'AF3 Lucent Look - play state icon (seek bar)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '<variable name="Image_OSD_SkipPrev">\n        <value condition="!String.IsEmpty(Player.Chapter)',
        'new': '<variable name="Image_OSD_SkipPrev">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/prev.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="!String.IsEmpty(Player.Chapter)',
        'already_patched_check': '<variable name="Image_OSD_SkipPrev">\n        <value condition="Skin.HasSetting(abk.lucent)">',
        'description': 'AF3 Lucent Look - prev icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '<variable name="Image_OSD_SkipNext">\n        <value condition="!String.IsEmpty(Player.Chapter)',
        'new': '<variable name="Image_OSD_SkipNext">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/next.png</value>  <!-- ABUKARIM: Lucent icon -->\n        <value condition="!String.IsEmpty(Player.Chapter)',
        'already_patched_check': '<variable name="Image_OSD_SkipNext">\n        <value condition="Skin.HasSetting(abk.lucent)">',
        'description': 'AF3 Lucent Look - next icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/list.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_list]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_list]',
        'description': 'AF3 Lucent Look - OSD button icon list',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/record-vinyl.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_record]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_record]',
        'description': 'AF3 Lucent Look - OSD button icon record',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/stop.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_stop]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_stop]',
        'description': 'AF3 Lucent Look - OSD button icon stop',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/info2.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_info]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_info]',
        'description': 'AF3 Lucent Look - OSD button icon info',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/volume.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_audio]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_audio]',
        'description': 'AF3 Lucent Look - OSD button icon audio',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/quote.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_subtitles]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_subtitles]',
        'description': 'AF3 Lucent Look - OSD button icon subtitles',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/video.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_video]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_video]',
        'description': 'AF3 Lucent Look - OSD button icon video',
    },

    # 4.6.22 (screen recording 2026-10-31 08:50): one icon set on the whole
    # OSD row. The AB Tools buttons (Subtitle Cycler, DexSubtitles sync,
    # Subtitle Look) and AF3's PPI button get Lucent line icons too, and AF3's
    # stream popups (1145-1148) - which redraw the focused button over the
    # bar - use the same Lucent icons instead of AF3's speaker / quote / film,
    # so a button keeps its icon (white on glass, dark on the white focus).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '    <!-- ABUKARIM: Lucent icons (AB Tools "AF3: Lucent Look"; AF3 icon when off) -->\n',
        'new': '    <!-- ABUKARIM: Lucent icons (AB Tools "AF3: Lucent Look"; AF3 icon when off) -->\n    <variable name="ABK_LucentIcon_subcycler">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/subcycler.png</value>\n        <value>special://skin/extras/icons/subcycler.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_dexsync">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/dexsync.png</value>\n        <value>special://skin/extras/icons/dexsync.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_substyle">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/substyle.png</value>\n        <value>special://skin/extras/icons/substyle.png</value>\n    </variable>\n    <variable name="ABK_LucentIcon_ppi">\n        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/ppi.png</value>\n        <value>special://skin/extras/icons/ppi.png</value>\n    </variable>\n',
        'already_patched_check': '<variable name="ABK_LucentIcon_ppi">',
        'description': 'AF3 Lucent Look - icon variables for the AB Tools / PPI buttons',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/dexsync.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_dexsync]</param>',
        'already_patched_check': '<param name="icon">$VAR[ABK_LucentIcon_dexsync]</param>',
        'description': 'AF3 Lucent Look - OSD button icon dexsync',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/subcycler.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_subcycler]</param>',
        'already_patched_check': '<param name="icon">$VAR[ABK_LucentIcon_subcycler]</param>',
        'description': 'AF3 Lucent Look - OSD button icon subcycler',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/substyle.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_substyle]</param>',
        'already_patched_check': '<param name="icon">$VAR[ABK_LucentIcon_substyle]</param>',
        'description': 'AF3 Lucent Look - OSD button icon substyle',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '<param name="icon">special://skin/extras/icons/ppi.png</param>',
        'new': '<param name="icon">$VAR[ABK_LucentIcon_ppi]</param>',
        'already_patched_check': '$VAR[ABK_LucentIcon_ppi]',
        'description': 'AF3 Lucent Look - OSD button icon ppi',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1145_OSD_InfoPanel.xml'),
        'not_found_ok': True,
        'old': '\n                <param name="icon">special://skin/extras/icons/info2.png</param>',
        'new': '\n                <param name="icon">$VAR[ABK_LucentIcon_info]</param>',
        'already_patched_check': '\n                <param name="icon">$VAR[ABK_LucentIcon_info]</param>',
        'description': 'AF3 Lucent Look - popup icon info (button)',
    },
    {   # 5.2.28: AF3 3.8.1 (d882c45) - the buttons sit in their own group beside the plot popup
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1145_OSD_InfoPanel.xml'),
        'not_found_ok': True,
        'old': '\n                    <param name="icon">special://skin/extras/icons/info2.png</param>',
        'new': '\n                    <param name="icon">$VAR[ABK_LucentIcon_info]</param>',
        'already_patched_check': '<param name="icon">$VAR[ABK_LucentIcon_info]</param>',
        'description': 'AF3 Lucent Look - popup icon info (button) (3.8.1)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1146_OSD_AudioStreams.xml'),
        'not_found_ok': True,
        'old': '\n                    <param name="icon">special://skin/extras/icons/volume.png</param>',
        'new': '\n                    <param name="icon">$VAR[ABK_LucentIcon_audio]</param>',
        'already_patched_check': '\n                    <param name="icon">$VAR[ABK_LucentIcon_audio]</param>',
        'description': 'AF3 Lucent Look - popup icon audio (list header)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1146_OSD_AudioStreams.xml'),
        'not_found_ok': True,
        'old': '\n                <param name="icon">special://skin/extras/icons/volume.png</param>',
        'new': '\n                <param name="icon">$VAR[ABK_LucentIcon_audio]</param>',
        'already_patched_check': '\n                <param name="icon">$VAR[ABK_LucentIcon_audio]</param>',
        'description': 'AF3 Lucent Look - popup icon audio (button)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1147_OSD_SubtitleStreams.xml'),
        'not_found_ok': True,
        'old': '\n                    <param name="icon">special://skin/extras/icons/quote.png</param>',
        'new': '\n                    <param name="icon">$VAR[ABK_LucentIcon_subtitles]</param>',
        'already_patched_check': '\n                    <param name="icon">$VAR[ABK_LucentIcon_subtitles]</param>',
        'description': 'AF3 Lucent Look - popup icon subtitles (list header)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1147_OSD_SubtitleStreams.xml'),
        'not_found_ok': True,
        'old': '\n                <param name="icon">special://skin/extras/icons/quote.png</param>',
        'new': '\n                <param name="icon">$VAR[ABK_LucentIcon_subtitles]</param>',
        'already_patched_check': '\n                <param name="icon">$VAR[ABK_LucentIcon_subtitles]</param>',
        'description': 'AF3 Lucent Look - popup icon subtitles (button)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1148_OSD_VideoStreams.xml'),
        'not_found_ok': True,
        'old': '\n                    <param name="icon">special://skin/extras/icons/video.png</param>',
        'new': '\n                    <param name="icon">$VAR[ABK_LucentIcon_video]</param>',
        'already_patched_check': '\n                    <param name="icon">$VAR[ABK_LucentIcon_video]</param>',
        'description': 'AF3 Lucent Look - popup icon video (list header)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1148_OSD_VideoStreams.xml'),
        'not_found_ok': True,
        'old': '\n                <param name="icon">special://skin/extras/icons/video.png</param>',
        'new': '\n                <param name="icon">$VAR[ABK_LucentIcon_video]</param>',
        'already_patched_check': '\n                <param name="icon">$VAR[ABK_LucentIcon_video]</param>',
        'description': 'AF3 Lucent Look - popup icon video (button)',
    },

    # ── AF3: Lucent Look (4.6.14) - subtitle list from the OSD button ──
    # After Lucent 1.31.39: the subtitle button opens one list (on / off,
    # the video's subtitles in your languages, other languages, online
    # search, subtitle look) - resources/lib/sub_list.py. Only while the
    # Lucent Look is on; otherwise Kodi's subtitle settings as before.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '                            <onclick>CancelAlarm(osd_timeout,true)</onclick>\n                            <onclick>ActivateWindow(osdsubtitlesettings)</onclick>',
        'new': '                            <onclick>CancelAlarm(osd_timeout,true)</onclick>\n                            <onclick condition="Skin.HasSetting(abk.lucent)">RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_list)</onclick>  <!-- ABUKARIM: Lucent subtitle list -->\n                            <onclick condition="!Skin.HasSetting(abk.lucent)">ActivateWindow(osdsubtitlesettings)</onclick>',
        'already_patched_check': '<!-- ABUKARIM: Lucent subtitle list -->',
        'description': 'AF3 Lucent Look - subtitle button opens the subtitle list',
    },


    # 4.6.19: AF3 writes "2 hours 0 minutes" for a running time of whole hours.
    # The hours + minutes label now hides when the minutes are 0 and an hours-
    # only label takes its place.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '                    <include content="Info_Line_Label">\n                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                        <param name="label">$INFO[$PARAM[container]$PARAM[listitem].Duration(h),, $LOCALIZE[31074] ]$INFO[$PARAM[container]$PARAM[listitem].Duration(m),, $LOCALIZE[31073]]</param>\n                        <param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + [String.IsEqual($PARAM[container]$PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,season) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,video) | $PARAM[override]]</param>\n                    </include>\n',
        'new': '                    <!-- ABUKARIM: whole hours -->\n                    <include content="Info_Line_Label">\n                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                        <param name="label">$INFO[$PARAM[container]$PARAM[listitem].Duration(h),, $LOCALIZE[31074]]</param>\n                        <param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + [String.IsEqual($PARAM[container]$PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,season) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,video) | $PARAM[override]]</param>\n                    </include>\n                    <include content="Info_Line_Label">\n                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                        <param name="label">$INFO[$PARAM[container]$PARAM[listitem].Duration(h),, $LOCALIZE[31074] ]$INFO[$PARAM[container]$PARAM[listitem].Duration(m),, $LOCALIZE[31073]]</param>\n                        <param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + [String.IsEqual($PARAM[container]$PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,season) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,video) | $PARAM[override]]</param>\n                    </include>\n',
        'already_patched_check': '<!-- ABUKARIM: whole hours -->',
        'description': 'AF3 - info line: whole hours without "0 minutes" (one-row)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '                    <include content="Info_Line_Label">\n                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                        <param name="label">$INFO[$PARAM[container]$PARAM[listitem].Duration(h),, $LOCALIZE[31074] ]$INFO[$PARAM[container]$PARAM[listitem].Duration(m),, $LOCALIZE[31073]]</param>\n                        <param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + [String.IsEqual($PARAM[container]$PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,season) | $PARAM[override]]</param>\n                    </include>\n',
        'new': '                    <!-- ABUKARIM: whole hours -->\n                    <include content="Info_Line_Label">\n                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                        <param name="label">$INFO[$PARAM[container]$PARAM[listitem].Duration(h),, $LOCALIZE[31074]]</param>\n                        <param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + [String.IsEqual($PARAM[container]$PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,season) | $PARAM[override]]</param>\n                    </include>\n                    <include content="Info_Line_Label">\n                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n                        <param name="label">$INFO[$PARAM[container]$PARAM[listitem].Duration(h),, $LOCALIZE[31074] ]$INFO[$PARAM[container]$PARAM[listitem].Duration(m),, $LOCALIZE[31073]]</param>\n                        <param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + [String.IsEqual($PARAM[container]$PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[container]$PARAM[listitem].DBType,season) | $PARAM[override]]</param>\n                    </include>\n',
        'already_patched_check': '<!-- ABUKARIM: whole hours -->',
        'description': 'AF3 - info line: whole hours without "0 minutes" (two-row)',
    },

    # 4.6.19: in AF3's two-line information bar the stars open the second row,
    # so their leading dot hung alone at the start of the line. The star
    # rating include gets a divider param (default true - unchanged elsewhere)
    # and the two-line bar passes false.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '    <include name="Info_Line_StarRating">\n        <param name="visible">true</param>\n        <definition>\n            <include content="Info_Line_Divider">\n                <param name="visible">$PARAM[visible] + !Skin.HasSetting(Info.EnablePillboxStyle)</param>',
        'new': '    <include name="Info_Line_StarRating">\n        <param name="visible">true</param>\n        <param name="divider">true</param>  <!-- ABUKARIM: no leading dot when the stars open a row -->\n        <definition>\n            <include content="Info_Line_Divider">\n                <param name="visible">$PARAM[visible] + $PARAM[divider] + !Skin.HasSetting(Info.EnablePillboxStyle)</param>',
        'already_patched_check': '<param name="divider">true</param>  <!-- ABUKARIM',
        'description': 'AF3 - star rating: divider param',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '                        <param name="rating">$PARAM[container]$PARAM[listitem].Rating</param>\n',
        'new': '                        <param name="rating">$PARAM[container]$PARAM[listitem].Rating</param>\n                        <param name="divider">false</param>  <!-- ABUKARIM: stars open the row -->\n',
        'already_patched_check': '                        <param name="rating">$PARAM[container]$PARAM[listitem].Rating</param>\n                        <param name="divider">false</param>  <!-- ABUKARIM: stars open the row -->\n',
        'description': 'AF3 - two-line info bar: no leading dot before the stars (Rating)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '                        <param name="rating">$PARAM[container]$PARAM[listitem].UserRating</param>\n',
        'new': '                        <param name="rating">$PARAM[container]$PARAM[listitem].UserRating</param>\n                        <param name="divider">false</param>  <!-- ABUKARIM: stars open the row -->\n',
        'already_patched_check': '                        <param name="rating">$PARAM[container]$PARAM[listitem].UserRating</param>\n                        <param name="divider">false</param>  <!-- ABUKARIM: stars open the row -->\n',
        'description': 'AF3 - two-line info bar: no leading dot before the stars (UserRating)',
    },

    # 4.6.21: a running time of 0 (not out yet) showed "0 minutes".
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Info.xml'),
        'not_found_ok': True,
        'old': '<param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + ',
        'new': '<param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + ',
        'already_patched_check': '<param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + ',
        'description': 'AF3 - info line: no "0 minutes" (one-row)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '<param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + ',
        'new': '<param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + ',
        'already_patched_check': '<param name="visible">!String.IsEmpty($PARAM[container]$PARAM[listitem].Duration) + Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(h),0) + !Integer.IsEqual($PARAM[container]$PARAM[listitem].Duration(m),0) + ',
        'description': 'AF3 - info line: no "0 minutes" (two-row)',
    },

    # ── AF3 auto-trailers, ARTWORK mode (3.2.48) - Dex Hub's way ──
    # The trailer plays inside the skin's own artwork frame (its 'FlixArt'
    # video frame), not behind the whole page and not full screen. The
    # engine sets Window(Home).Property(abk.trailer.art) for such a trailer
    # and abk.trailer.visible only once its frames are rolling; the frame then
    # fades in over 600 ms, so the artwork never gives way to a black frame.
    # Any other video (and a trailer in the other two modes) uses the skin's
    # background video exactly as before: with no trailer the properties are
    # empty and AF3 behaves as unpatched. The anchor is the same AF3 text Dex
    # Hub's own trailer patch (af3patch.py) edits; a skin Dex Hub already
    # patched is handled by the regex fallback.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Background.xml'),
        'toggle': 'af3_trailers',
        'feature': 'af3_trailers',
        'not_found_ok': True,
        'old': ('            <include condition="![$PARAM[video_background]]">Background_Video_Offscreen</include>\n'
                '            <include condition="$PARAM[video_background]">Background_Video</include>\n'),
        'new': ('            <!-- ABUKARIM: trailer in the artwork -->\n'
                '            <control type="group">\n'
                '                <visible>String.IsEmpty(Window(Home).Property(abk.trailer.art))</visible>\n'
                '                <include condition="![$PARAM[video_background]]">Background_Video_Offscreen</include>\n'
                '                <include condition="$PARAM[video_background]">Background_Video</include>\n'
                '            </control>\n'
                '            <control type="group">\n'
                '                <visible>!String.IsEmpty(Window(Home).Property(abk.trailer.art)) + '
                '!String.IsEmpty(Window(Home).Property(abk.trailer.visible)) + Player.HasVideo</visible>\n'
                '                <animation effect="fade" start="0" end="100" time="600" tween="sine" easing="out">Visible</animation>\n'
                '                <include>Background_Video_FlixArt</include>\n'
                '            </control>\n'),
        'already_patched_check': '<!-- ABUKARIM: trailer in the artwork -->',
        # Dex Hub's trailer patch is in: its two groups learn ours too
        'fallback_pattern': (r'<visible>!\$EXP\[DexHub_Trailer\]</visible>(\s*'
                             r'<include condition="!\[\$PARAM\[video_background\]\]">Background_Video_Offscreen</include>'
                             r'\s*<include condition="\$PARAM\[video_background\]">Background_Video</include>'
                             r'\s*</control>\s*<control type="group">\s*)'
                             r'<visible>\$EXP\[DexHub_Trailer\]</visible>'),
        'fallback_repl': ('<visible>!$EXP[DexHub_Trailer] + String.IsEmpty(Window(Home).Property(abk.trailer.art))</visible>'
                          '<!-- ABUKARIM: trailer in the artwork -->\\1'
                          '<visible>$EXP[DexHub_Trailer] | [!String.IsEmpty(Window(Home).Property(abk.trailer.art)) + '
                          '!String.IsEmpty(Window(Home).Property(abk.trailer.visible)) + Player.HasVideo]</visible>'),
        'description': 'AF3 Includes_Background.xml - auto-trailer fades in inside the artwork frame',
    },
    {   # 3.2.48: while an artwork trailer opens, AF3's busy loader (waves)
        # stays hidden - the engine closes Kodi's spinner at once, the
        # loader behind it would still flash over the artwork. Builds on the
        # busy-waves entry just above (its text is the anchor).
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Background.xml'),
        'toggle': 'af3_trailers',
        'feature': 'af3_trailers',
        'not_found_ok': True,
        'old': '!Skin.HasSetting(abk.nobusywaves)</visible>',
        'new': ('!Skin.HasSetting(abk.nobusywaves) + '
                'String.IsEmpty(Window(Home).Property(abk.trailer.opening))</visible>'),
        'already_patched_check': 'Window(Home).Property(abk.trailer.opening)',
        'description': 'AF3 busy loader - hidden while an auto-trailer opens',
    },
    # ── TMDbHelper: dead-player guard (by ABUKARIM TOOLS) ──
    # onAVChange / onAVStarted call get_playingitem() while the player is
    # tearing down; getPlayingFile() then raises RuntimeError ("Kodi is not
    # playing any file"), the callback thread dies and Kodi warns about memory
    # leaks (seen every teardown as player.py:414). Guard with isPlaying() +
    # try/except RuntimeError and collapse the doubled getPlayingFile() call.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'monitor', 'player.py'),
        'old': (
            "    def get_playingitem(self):\n"
            "        # Check that video other than dummy splash video is playing\n"
            "        if self.getPlayingFile() and self.getPlayingFile().endswith('dummy.mp4'):\n"
            "            self.reset_properties()\n"
            "            return\n"
        ),
        'new': (
            "    def get_playingitem(self):\n"
            "        # Check that video other than dummy splash video is playing\n"
            "        # -- TMDbHelper dead-player guard (by ABUKARIM TOOLS) --\n"
            "        try:\n"
            "            if not self.isPlaying():\n"
            "                self.reset_properties()\n"
            "                return\n"
            "            _abk_playing_file = self.getPlayingFile()\n"
            "        except RuntimeError:\n"
            "            self.reset_properties()\n"
            "            return\n"
            "        if _abk_playing_file and _abk_playing_file.endswith('dummy.mp4'):\n"
            "            self.reset_properties()\n"
            "            return\n"
        ),
        'already_patched_check': '# -- TMDbHelper dead-player guard (by ABUKARIM TOOLS) --',
        'fallback_pattern': r"        if self\.getPlayingFile\(\) and self\.getPlayingFile\(\)\.endswith\('dummy\.mp4'\):\n            self\.reset_properties\(\)\n            return\n",
        'fallback_repl': (
            "        # -- TMDbHelper dead-player guard (by ABUKARIM TOOLS) --\n"
            "        try:\n"
            "            if not self.isPlaying():\n"
            "                self.reset_properties()\n"
            "                return\n"
            "            _abk_playing_file = self.getPlayingFile()\n"
            "        except RuntimeError:\n"
            "            self.reset_properties()\n"
            "            return\n"
            "        if _abk_playing_file and _abk_playing_file.endswith('dummy.mp4'):\n"
            "            self.reset_properties()\n"
            "            return\n"
        ),
        'toggle': 'tmdbh_stability',
        'description': 'TMDbHelper player.py \u2013 dead-player guard (getPlayingFile RuntimeError)',
    },
    # ── TMDbHelper: live-handle dummy (4.8.9) ──
    # kodi.log 2026-11-10 (TMDbHelper 6.21.5 -> dexhub.json): with "Resolve
    # library STRM only" (only_resolve_strm) on, PlayerDummy.check_strm skips
    # the dummy.mp4 resolve even when Kodi handed TMDbHelper a live resolve
    # handle. TMDbHelper then plays the player through xbmc.Player() and exits
    # without answering the handle, so Kodi's playlist player logs "skipping
    # unplayable item" and shows "Playback failed" (16026/16027) while DexHub
    # plays anyway. check_strm only runs when a handle exists, so answering it
    # with the dummy whenever a handle is live fixes this; the setting still
    # keeps TMDbHelper list items non-playable.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'player', 'action', 'dummy.py'),
        'toggle': 'tmdbh_stability',
        'old': (
            "    def check_strm(self):\n"
            "        if not self.resolver.is_strm and get_setting('only_resolve_strm'):\n"
        ),
        'new': (
            "    def check_strm(self):\n"
            "        # -- TMDbHelper live-handle dummy (by ABUKARIM TOOLS) --\n"
            "        # A live resolve handle must be answered; otherwise Kodi's playlist player marks the\n"
            "        # item unplayable and shows \"Playback failed\" while the external add-on plays anyway.\n"
            "        if self.resolver.handle is not None:\n"
            "            return True\n"
            "        if not self.resolver.is_strm and get_setting('only_resolve_strm'):\n"
        ),
        'already_patched_check': '# -- TMDbHelper live-handle dummy (by ABUKARIM TOOLS) --',
        'fallback_pattern': r"(    def check_strm\(self\):\n)(?!        # -- TMDbHelper live-handle dummy)",
        'fallback_repl': (
            r"\1"
            "        # -- TMDbHelper live-handle dummy (by ABUKARIM TOOLS) --\n"
            "        # A live resolve handle must be answered; otherwise Kodi's playlist player marks the\n"
            "        # item unplayable and shows \"Playback failed\" while the external add-on plays anyway.\n"
            "        if self.resolver.handle is not None:\n"
            "            return True\n"
        ),
        'not_found_ok': True,
        'description': 'TMDbHelper dummy.py – answer a live resolve handle (no "Playback failed" with STRM-only resolving)',
    },
    # ── TMDbHelper: "None" tmdb_id guard (4.7.15) ──
    # kodi.log 2026-11-04 (TMDbHelper 6.20.6): ValueError "invalid literal for
    # int() with base 10: 'None'" in listitemtools.on_listitem ->
    # itemdetails.get_lidc_item -> DetailsRequest.get_identifier (request.py:69).
    # Some widget items carry the literal text "None" in UniqueId(tmdb) /
    # Property(tmdb_id); it is truthy, passes get_item()'s "if not tmdb_id",
    # is cached in the identifier table, then int() crashes and the item loses
    # its artwork/details. Two entries in itemdetails.py treat
    # "None"/"null"/""/"0" as no id: (A) at resolve time, (B) on ids already
    # cached by an earlier session.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'monitor', 'itemdetails.py'),
        'toggle': 'tmdbh_stability',
        'old': (
            "    def get_tmdb_id(self):\n"
            "        if self.dbtype in self.allow_base_id:\n"
        ),
        'new': (
            "    def get_tmdb_id(self):\n"
            "        # -- TMDbHelper None tmdb_id guard A (by ABUKARIM TOOLS) --\n"
            "        tmdb_id = self._abk_get_tmdb_id()\n"
            "        if tmdb_id is not None and str(tmdb_id).strip().lower() in ('none', 'null', '', '0'):\n"
            "            return None\n"
            "        return tmdb_id\n"
            "\n"
            "    def _abk_get_tmdb_id(self):\n"
            "        if self.dbtype in self.allow_base_id:\n"
        ),
        'already_patched_check': '# -- TMDbHelper None tmdb_id guard A (by ABUKARIM TOOLS) --',
        'not_found_ok': True,
        'description': 'TMDbHelper itemdetails.py – ignore a literal "None" tmdb_id (resolve)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'monitor', 'itemdetails.py'),
        'toggle': 'tmdbh_stability',
        'old': (
            "        if identifier_details:\n"
            "            self.tmdb_type = identifier_details.tmdb_type\n"
            "            return identifier_details.tmdb_id\n"
        ),
        'new': (
            "        if identifier_details:\n"
            "            self.tmdb_type = identifier_details.tmdb_type\n"
            "            # -- TMDbHelper None tmdb_id guard B (by ABUKARIM TOOLS) --\n"
            "            if str(identifier_details.tmdb_id).strip().lower() in ('none', 'null', '', '0'):\n"
            "                return None\n"
            "            return identifier_details.tmdb_id\n"
        ),
        'already_patched_check': '# -- TMDbHelper None tmdb_id guard B (by ABUKARIM TOOLS) --',
        'not_found_ok': True,
        'description': 'TMDbHelper itemdetails.py – ignore a cached "None" tmdb_id',
    },
    # ── TMDbHelper: play with no item details (4.8.22) ──
    # 2026-11-11 AM6B log: api.themoviedb.org timed out at "Getting item
    # details", PlayerDetails.details came back None, and the resolver's
    # listitem did `self.player.item.details.params = {}` -> AttributeError.
    # The player action (AB Search All's RunPlugin, or any other player)
    # never ran: pressing Play did nothing, three times in a row. With an
    # empty ListItem in its place the action runs with the ids it has
    # (AB Search All fetches the rest itself). Same line in 6.21.5 and nexus.
    # Always on: it only changes what happens where stock would crash.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'player', 'action', 'resolver.py'),
        'old': (
            "    def listitem(self):\n"
            "        self.player.item.details.params = {}\n"
        ),
        'new': (
            "    def listitem(self):\n"
            "        # -- TMDbHelper None details guard (by ABUKARIM TOOLS) --\n"
            "        if getattr(self.player.item, 'details', None) is None:\n"
            "            from tmdbhelper.lib.items.listitem import ListItem as _AbkListItem\n"
            "            self.player.item.details = _AbkListItem()\n"
            "        self.player.item.details.params = {}\n"
        ),
        'already_patched_check': '# -- TMDbHelper None details guard (by ABUKARIM TOOLS) --',
        'fallback_pattern': r"(    def listitem\(self\):[ \t]*\r?\n)(        self\.player\.item\.details\.params = \{\})",
        'fallback_repl': (
            r"\1"
            "        # -- TMDbHelper None details guard (by ABUKARIM TOOLS) --\n"
            "        if getattr(self.player.item, 'details', None) is None:\n"
            "            from tmdbhelper.lib.items.listitem import ListItem as _AbkListItem\n"
            "            self.player.item.details = _AbkListItem()\n"
            r"\2"
        ),
        'not_found_ok': True,
        'description': 'TMDbHelper resolver.py – play even when item details failed to load (TMDb timeout)',
    },
    # ── TMDbHelper: genres follow the language setting (3.4.4) ──
    # Genre names sit in ItemDetails.db with NO iso_language column (unlike
    # title/plot in the translation table), and later writes only fill NULLs
    # (ON CONFLICT ... ifnull), so an item first cached in English keeps English
    # genres forever after switching TMDbHelper to ar-SA. This stamps the
    # language inside ItemDetails.db; on the first DB init of a Kodi session
    # where it differs (or no stamp yet) it clears the genre rows and expires
    # their items, so TMDbHelper refetches them in the current language.
    # Runs inside TMDbHelper's own init (no file deletion, no race with Kodi).
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database', 'database.py'),
        'toggle': 'tmdbh_genre_lang',
        # 'old' = a v1-patched file (upgraded in place); a stock file goes
        # through the regex below instead.
        # 4.8.43: v3 - stock, v1 and v2 files all go through the regex.
        'old': '',
        'new': "    cache_filename = 'ItemDetails.db'\n" + _TMDBH_GENRE_LANG_BLOCK_V5,
        'already_patched_check': '# -- TMDbHelper genre language refresh v5 (by ABUKARIM TOOLS) --',
        'fallback_pattern': (_TMDBH_GENRE_V3_PATTERN.replace('__DB__', 'ItemDetails')
                             .replace('__TITLE__', 'genre language refresh')),
        'fallback_repl': lambda _m: _m.group(1) + _TMDBH_GENRE_LANG_BLOCK_V5,
        'description': 'TMDbHelper database.py – refresh cached genres when the language changes',
        'max_version': '6.99.99',          # 7.x: see the v7 entry below
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'query', 'database', 'database.py'),
        'toggle': 'tmdbh_genre_lang',
        # 4.8.43: v3 - commits TMDbHelper's init connection, 2 s timeout,
        # once per session (v1 locked ItemQueries.db for 60 s per widget).
        'old': '',
        'new': "    cache_filename = 'ItemQueries.db'\n" + _TMDBH_GENRE_LIST_LANG_BLOCK_V5,
        'already_patched_check': '# -- TMDbHelper genre list language refresh v5 (by ABUKARIM TOOLS) --',
        'fallback_pattern': (_TMDBH_GENRE_V3_PATTERN.replace('__DB__', 'ItemQueries')
                             .replace('__TITLE__', 'genre list language refresh')),
        'fallback_repl': lambda _m: _m.group(1) + _TMDBH_GENRE_LIST_LANG_BLOCK_V5,
        'description': 'TMDbHelper query database.py \u2013 refresh the global genre list when the language changes',
        'max_version': '6.99.99',          # 7.x: see the v7 entry below
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database', 'database.py'),
        'toggle': 'tmdbh_genre_lang',
        'min_version': '7.0.0',
        'old': _TMDBH7_GENRE_ANCHOR,
        'new': _TMDBH7_GENRE_ANCHOR + _TMDBH7_GENRE_BLOCK,
        'already_patched_check': '# -- TMDbHelper genre language refresh v7 (by ABUKARIM TOOLS) --',
        'description': 'TMDbHelper 7 database.py - refresh cached genres when the language changes',
    },
    # ── TMDbHelper: thread cap (3.3.3); invoker reuse removed (3.4.14) ──
    # 2026-10-13 OOM kill on the AM9 (4 GB, no swap): kodi.bin reached 2.08 GB
    # anon-rss opening AF3's Korean hub after TraktHubs added 7 widgets. Stock
    # max_threads default is 0 = UNLIMITED in jurialmunkey.ParallelThread, so
    # every widget spawns one thread per item. The thread cap (tmdbh_stability)
    # stays. 3.4.14: the "Keep Python Warm" toggle (tmdbh_invoker,
    # reuselanguageinvoker=true, 3.3.3-3.4.13) is REMOVED - 2026-10-19 AM9
    # crashlog: SIGSEGV in libpython while a reused TMDbHelper interpreter
    # was being torn down as three new ones started. This always-on entry
    # puts TMDbHelper's stock 'false' back on boxes the toggle had changed
    # (a no-op on stock files). Kodi reads addon.xml at start-up, so it takes
    # effect after the next Kodi restart.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': 'addon.xml',
        'old': '<reuselanguageinvoker>true</reuselanguageinvoker>',
        'new': '<reuselanguageinvoker>false</reuselanguageinvoker>',
        'already_patched_check': '<reuselanguageinvoker>false</reuselanguageinvoker>',
        'fallback_pattern': r'<reuselanguageinvoker>\s*true\s*</reuselanguageinvoker>',
        'fallback_repl': '<reuselanguageinvoker>false</reuselanguageinvoker>',
        'not_found_ok': True,
        'description': 'TMDbHelper addon.xml – restore stock reuselanguageinvoker=false (Keep Python Warm removed)',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'settings.xml'),
        'toggle': 'tmdbh_stability',
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK max_threads=3 -->',
        'fallback_pattern': (r'(<setting id="max_threads"[^>]*>'
                             r'(?:(?!</setting>)[\s\S])*?<default>)\s*\d+\s*(</default>)'),
        'fallback_repl': r'<!-- ABK max_threads=3 -->\g<1>3\g<2>',
        'not_found_ok': True,
        'description': 'TMDbHelper settings.xml – max_threads default 3 (was 0 = unlimited)',
    },
    {   # A value saved in userdata beats the default: force it to 3 too.
        # default="true" rows follow the new default, but rewriting them is harmless.
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': 'settings.xml',
        'toggle': 'tmdbh_stability',
        'old': '',
        'new': '',
        'already_patched_check': '<setting id="max_threads">3</setting>',
        # 3.3.4: only an unlimited (0) / empty / self-closing value is
        # rewritten - a number the user picked is kept (3.3.3 matched \d*).
        'fallback_pattern': r'<setting id="max_threads"(?: default="true")?\s*>\s*0?\s*</setting>|<setting id="max_threads"(?: default="true")?\s*/>',
        'fallback_repl': '<setting id="max_threads">3</setting>',
        'not_found_ok': True,
        'description': 'TMDbHelper userdata settings.xml – max_threads=3',
    },
    # ── TMDbHelper: forced playback settings (4.8.10) ──
    # Always on. Resolve library STRM only = on, Dummy duration = 0.1 s,
    # Resolve delay = 1.5 s. With STRM-only on, the live-handle dummy patch
    # (dummy.py) still answers a waiting Kodi play request, so "Playback
    # failed" stays away while list clicks skip the dummy altogether.
    # Two entries per setting: the default in resources/settings.xml, and the
    # saved value in userdata (a saved value beats the default, so it is
    # rewritten whatever it was). Kodi keeps add-on settings in memory, so a
    # value changed in the settings dialog lasts until the next boot sweep.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'settings.xml'),
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK only_resolve_strm=true -->',
        'fallback_pattern': (r'(<setting id="only_resolve_strm"[^>]*>'
                             r'(?:(?!</setting>)[\s\S])*?<default>)[^<]*(</default>)'),
        'fallback_repl': r'<!-- ABK only_resolve_strm=true -->\g<1>true\g<2>',
        'not_found_ok': True,
        'description': 'TMDbHelper settings.xml – Resolve library STRM only default true',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': 'settings.xml',
        'old': '',
        'new': '',
        'already_patched_check': '<setting id="only_resolve_strm">true</setting>',
        'fallback_pattern': r'<setting id="only_resolve_strm"(?: default="true")?\s*(?:/>|>[^<]*</setting>)',
        'fallback_repl': '<setting id="only_resolve_strm">true</setting>',
        'not_found_ok': True,
        'description': 'TMDbHelper userdata settings.xml – Resolve library STRM only = true',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'settings.xml'),
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK dummy_duration=0.1 -->',
        'fallback_pattern': (r'(<setting id="dummy_duration"[^>]*>'
                             r'(?:(?!</setting>)[\s\S])*?<default>)[^<]*(</default>)'),
        'fallback_repl': r'<!-- ABK dummy_duration=0.1 -->\g<1>0.1\g<2>',
        'not_found_ok': True,
        'description': 'TMDbHelper settings.xml – Dummy duration default 0.1',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': 'settings.xml',
        'old': '',
        'new': '',
        'already_patched_check': '<setting id="dummy_duration">0.1</setting>',
        'fallback_pattern': r'<setting id="dummy_duration"(?: default="true")?\s*(?:/>|>[^<]*</setting>)',
        'fallback_repl': '<setting id="dummy_duration">0.1</setting>',
        'not_found_ok': True,
        'description': 'TMDbHelper userdata settings.xml – Dummy duration = 0.1',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'settings.xml'),
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK dummy_delay=1.5 -->',
        'fallback_pattern': (r'(<setting id="dummy_delay"[^>]*>'
                             r'(?:(?!</setting>)[\s\S])*?<default>)[^<]*(</default>)'),
        'fallback_repl': r'<!-- ABK dummy_delay=1.5 -->\g<1>1.5\g<2>',
        'not_found_ok': True,
        'description': 'TMDbHelper settings.xml – Resolve delay default 1.5',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': 'settings.xml',
        'old': '',
        'new': '',
        'already_patched_check': '<setting id="dummy_delay">1.5</setting>',
        'fallback_pattern': r'<setting id="dummy_delay"(?: default="true")?\s*(?:/>|>[^<]*</setting>)',
        'fallback_repl': '<setting id="dummy_delay">1.5</setting>',
        'not_found_ok': True,
        'description': 'TMDbHelper userdata settings.xml – Resolve delay = 1.5',
    },
    # ── TMDbHelper: Next episodes sorted by most recently watched (4.12.117) ──
    # Always on. trakt_nextepisodesort airdate -> recentlywatched: the default
    # in resources/settings.xml (a box with no saved value) and the saved
    # value in userdata. Only airdate / an empty or default row is rewritten -
    # "todays" / "lastweek" picked in TMDbHelper's settings are kept.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'settings.xml'),
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK trakt_nextepisodesort=recentlywatched -->',
        'fallback_pattern': (r'(<setting id="trakt_nextepisodesort"[^>]*>'
                             r'(?:(?!</setting>)[\s\S])*?<default>)\s*airdate\s*(</default>)'),
        'fallback_repl': r'<!-- ABK trakt_nextepisodesort=recentlywatched -->\g<1>recentlywatched\g<2>',
        'not_found_ok': True,
        'description': 'TMDbHelper settings.xml – Next episodes sort default recentlywatched',
    },
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': 'settings.xml',
        'old': '',
        'new': '',
        'already_patched_check': '<setting id="trakt_nextepisodesort">recentlywatched</setting>',
        'fallback_pattern': (r'<setting id="trakt_nextepisodesort"(?: default="true")?\s*'
                             r'(?:/>|>\s*(?:airdate)?\s*</setting>)'),
        'fallback_repl': '<setting id="trakt_nextepisodesort">recentlywatched</setting>',
        'not_found_ok': True,
        'description': 'TMDbHelper userdata settings.xml – trakt_nextepisodesort = recentlywatched',
    },
    # ── AF3: landscape widgets show a node's own icon (4.12.119) ──
    # TMDbHelper gives every folder / custom-node item its own fanart.jpg as
    # "landscape" art (basedir_item.py / basedir_nodes.py) and the item's icon
    # as "icon". AF3's Image_Landscape takes landscape first, so a horizontal
    # widget of nodes (genres, "My movies" ...) showed the same purple
    # TMDbHelper picture on every card and never the icon. One <value> before
    # the landscape line: TMDbHelper's fanart.jpg + an icon of the node's own
    # (not TMDbHelper's, not a Default* icon) -> the icon. TMDbHelper's own
    # menus (TMDbHelper icons) look as before. Both the generated includes and
    # the skinvariables template they are built from (so a rebuild keeps it).
] + [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': _rp,
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '.Art(landscape),plugin.video.themoviedb.helper) + String.EndsWith(',
        'fallback_pattern': (r'([ \t]*)(<value condition="!String\.IsEmpty\(((?:[^"()]|\([^"()]*\))*?)'
                             r'\.Art\(landscape\)\) \+ !Skin\.HasSetting\(DisableLandscapeArt\)">)'),
        'fallback_repl': (r'\1<value condition="String.Contains(\3.Art(landscape),plugin.video.themoviedb.helper) + '
                          r'String.EndsWith(\3.Art(landscape),fanart.jpg) + !String.IsEmpty(\3.Icon) + '
                          r'!String.Contains(\3.Icon,plugin.video.themoviedb.helper) + '
                          r'!String.StartsWith(\3.Icon,Default)">$INFO[\3.Icon]</value>\n\1\2'),
        'count': 0,
        'description': 'AF3 %s - landscape widgets use a node icon over TMDbHelper fanart.jpg' % _rp,
    } for _rp in (os.path.join('1080i', 'script-skinvariables-images-includes.xml'),
                  os.path.join('shortcuts', 'skinvariables-images.xml'))
] + [
    # ── Last Played: capture engine for TMDbHelper / Fen Light playback (3.2.11) ──
    # Stock 6.4.0 never recorded TMDbHelper -> player add-on playback on Kodi 21/22:
    # the dummy.mp4 splash fired the stop callback with empty data, the real stream
    # was read in onPlayBackStarted before its info settled and anything not typed
    # movie/episode was dropped ("videos" is off by default); the saved link was the
    # debrid URL, dead the next day. Whole service file is replaced (same JSON
    # format, so the stock addon.py lists it unchanged); the service is restarted
    # after a write so it takes effect without rebooting Kodi.
    # ── a4kSubtitles: quiet mode (3.2.11) ──
    # The build ships OpenSubtitles / SubDL / SubSource enabled without accounts,
    # so every search popped "requires authentication" / "requires API Key"
    # notifications (plus "IMDB ID is not provided" for plugin items). Those nags
    # now go to the log only; real messages still show. logger.debug() also
    # stops writing player_props / "no subtitles found for ..." at INFO level
    # unless Kodi's debug logging is on.
    {
        'addon_id': 'service.subtitles.a4ksubtitles',
        'rel_path': os.path.join('a4kSubtitles', 'lib', 'kodi.py'),
        'old': '',
        'new': '',
        'already_patched_check': '# -- a4kSubtitles quiet nags (by ABUKARIM TOOLS) --',
        'fallback_pattern': r'(def notification\(text, time=3000\):[^\n]*\n)',
        'fallback_repl': (
            r'\1'
            "    # -- a4kSubtitles quiet nags (by ABUKARIM TOOLS) --\n"
            "    _abk_t = str(text).lower()\n"
            "    if any(_k in _abk_t for _k in ('requires authentication', 'requires api key',\n"
            "                                   'authentication failed', 'imdb id is not provided',\n"
            "                                   'no downloads left', 'manual search is not supported')):\n"
            "        xbmc.log('a4kSubtitles (silenced): %s' % text, xbmc.LOGINFO)\n"
            "        return\n"
        ),
        'not_found_ok': True,
        'toggle': 'a4ksubs_quiet',
        'description': 'a4kSubtitles kodi.py - silence missing-account / API-key notifications',
    },
    {
        'addon_id': 'service.subtitles.a4ksubtitles',
        'rel_path': os.path.join('a4kSubtitles', 'lib', 'logger.py'),
        'old': 'def debug(message):\n    __log(message, notice_type)\n',
        'new': ('def debug(message):\n'
                '    # -- a4kSubtitles quiet debug (by ABUKARIM TOOLS) --\n'
                '    if not __get_debug_logenabled():\n'
                '        return\n'
                '    __log(message, notice_type)\n'),
        'already_patched_check': '# -- a4kSubtitles quiet debug (by ABUKARIM TOOLS) --',
        'not_found_ok': True,
        'toggle': 'a4ksubs_quiet',
        'description': 'a4kSubtitles logger.py - debug chatter only when Kodi debug logging is on',
    },
    # ── AF3: Subtitle Buttons (3.3.2, toggle 'af3_subtools') ──
    # Two OSD buttons right after the Subtitles button (6007) in the AF3 player
    # bar: DexSubtitles AutoSync (dexsync.png) and Subtitle Cycler
    # (subcycler.png). Icons are shipped into extras/icons; the DexSubtitles
    # launcher is shipped INTO service.subtitles.dexworld so it runs with that
    # add-on's context and its own autosync.py. The cycler button runs
    # script.subtitle.cycler, or - when it is missing/disabled - RunPlugin
    # mode=subtitle_cycler, which installs it from repository.taiseer first
    # (subtitle_tools.py). All not_found_ok: a missing skin/add-on is a skip.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('extras', 'icons', 'dexsync.png'),
        'toggle': 'af3_subtools',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_subtools', 'dexsync.png'),
        'description': 'AF3 Subtitle Buttons - DexSubtitles icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('extras', 'icons', 'subcycler.png'),
        'toggle': 'af3_subtools',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_subtools', 'subcycler.png'),
        'description': 'AF3 Subtitle Buttons - Subtitle Cycler icon',
    },
    {
        'addon_id': 'service.subtitles.dexworld',
        'rel_path': 'abk_osd_sync.py',
        'toggle': 'af3_subtools',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_subtools', 'abk_osd_sync.py'),
        'description': 'AF3 Subtitle Buttons - DexSubtitles OSD AutoSync launcher',
    },
    # ── AF3: AB Tools settings window in the skin's colours (4.8.23) ──
    # Kodi opens a script window from the ACTIVE skin's folder when the skin
    # has a file of that name, so this copy (same layout, AF3 theme colour
    # names) is what AF3 shows; other skins use the add-on's own copy.
    # Made by tools/gen_settings_window.py. Read when the window opens - no
    # skin reload needed. Always on; a missing AF3 is a skip.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'abk_settings.xml'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_settings', 'abk_settings.xml'),
        'no_skin_reload': True,
        'description': 'AF3: AB Tools settings window (theme colours)',
    },
    # 4.12.174: the picture view of the same page, in the theme colours too
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'abk_tiles.xml'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_settings', 'abk_tiles.xml'),
        'no_skin_reload': True,
        'description': 'AF3: AB Tools picture view (theme colours)',
    },
    # 5.1.0: the AB Tools page in AF3's own skin-settings layout (cards, a
    # group as a dialog) - built from AF3's includes, AF3 55.12.53+.
] + [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', _f),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_settings', _f),
        'no_skin_reload': True,
        'description': 'AF3: AB Tools skin-settings layout (%s)' % _f,
    } for _f in ('abk_af3.xml', 'abk_af3_group.xml')
] + [
    # its card icons: AB Tools' white glyphs, tinted by AF3 like its own
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('extras', 'icons', 'abk', _f),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'icons_glass', _f),
        'no_skin_reload': True,
        'description': 'AF3: AB Tools card icon %s' % _f,
    } for _f in sorted(os.listdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                'icons_glass'))) if _f.endswith('.png')
] + [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'toggle': 'af3_subtools',
        'not_found_ok': True,
        'old': _AF3_SUBTOOLS_ANCHOR,
        'new': _AF3_SUBTOOLS_ANCHOR + _AF3_SUBTOOLS_XML,
        'already_patched_check': '<!-- ABUKARIM: AF3 subtitle buttons -->',
        'fallback_pattern': r'(<param name="groupid">6107</param>[\s\S]*?</include>)',
        'fallback_repl': r'\1' + _AF3_SUBTOOLS_XML,   # XML has no backslashes
        'description': 'AF3 Subtitle Buttons - OSD buttons after Subtitles',
    },    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'toggle': 'af3_subtools',
        'not_found_ok': True,
        'old': _AF3_SUBTOOLS_POPUP_ANCHOR,
        'new': _AF3_SUBTOOLS_POPUP_XML + _AF3_SUBTOOLS_POPUP_ANCHOR,
        'already_patched_check': '<!-- ABUKARIM: AF3 subtitle buttons (popup slots) -->',
        'fallback_pattern': r'([ \t]*<include content="OSD_CustomDialog_FakeButton" condition="!\[\$PARAM\[button_8\]\]">)',
        'fallback_repl': _AF3_SUBTOOLS_POPUP_XML.replace('\\', '\\\\') + r'\1',
        'description': 'AF3 Subtitle Buttons - matching slots in OSD popups (no duplicate icons)',
    },
    # ── AF3: Disc Menu for ISO streams (4.7.36) ──
    # Always-on XML, gated in the skin by Skin.HasSetting(abk.discmenu)
    # (Toggles > AF3: Disc Menu for ISO Streams, af3_discmenu_toggle.py).
    # Lucent Look: glass buttons (Defs_OSD_Button), dark focused icon and
    # Lucent line icons (media/abk_lucent/icons/discmenu|normalplayer.png).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'discmenu.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'discmenu.png'),
        'description': 'AF3 Disc Menu - Lucent icon discmenu',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lucent', 'icons', 'normalplayer.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_lucent', 'icons', 'normalplayer.png'),
        'description': 'AF3 Disc Menu - Lucent icon normalplayer',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABUKARIM: disc menu icons -->',
        'fallback_pattern': '(<includes>[ \\t]*\\r?\\n)',
        'fallback_repl': '\\g<1>' + _AF3_DISCMENU_ICONVARS,
        'description': 'AF3 Disc Menu - icon variables (Includes_Images.xml)',
    },
    # 5.1.2: the Disc Menu button shows the Blu-ray mark (media/abk_lucent/
    # icons/discmenu.png) with every look, not AF3's compact disc without Lucent
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'not_found_ok': True,
        'old': ('    <variable name="ABK_LucentIcon_discmenu">\n'
                '        <value condition="Skin.HasSetting(abk.lucent)">abk_lucent/icons/discmenu.png</value>\n'
                '        <value>special://skin/extras/icons/compact-disc.png</value>\n'),
        'new': ('    <variable name="ABK_LucentIcon_discmenu">\n'
                '        <value>abk_lucent/icons/discmenu.png</value>  <!-- ABK 5.1.2: Blu-ray icon -->\n'),
        'already_patched_check': '<!-- ABK 5.1.2: Blu-ray icon -->',
        'description': 'AF3 Disc Menu - Blu-ray icon with every look (Includes_Images.xml)',
    },
    # 5.1.3: AB Tools in Kodi Settings > Customisation (Settings.xml, list
    # 8300), next to CoreELEC - opens the AB Tools page (or its list view)
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Settings.xml'),
        'not_found_ok': True,
        'old': ('                                        <onclick>RunAddon(service.coreelec.settings)</onclick>\n'
                '                                        <visible>System.AddonIsEnabled(service.coreelec.settings)</visible>\n'
                '                                    </item>\n'),
        'new': ('                                        <onclick>RunAddon(service.coreelec.settings)</onclick>\n'
                '                                        <visible>System.AddonIsEnabled(service.coreelec.settings)</visible>\n'
                '                                    </item>\n'
                '                                    <!-- ABUKARIM: AB Tools in Customisation -->\n'
                '                                    <item>\n'
                '                                        <label>ABUKARIM TOOLS</label>\n'
                '                                        <label2>plugin.program.abukarimtools</label2>\n'
                '                                        <icon>special://skin/extras/icons/abk/abtools.png</icon>\n'
                '                                        <onclick>RunAddon(plugin.program.abukarimtools)</onclick>\n'
                '                                        <visible>System.AddonIsEnabled(plugin.program.abukarimtools)</visible>\n'
                '                                    </item>\n'),
        'already_patched_check': '<!-- ABUKARIM: AB Tools in Customisation -->',
        'description': 'AF3 Settings > Customisation - AB Tools entry (Settings.xml)',
    },
    # 5.2.0: the entry opens the AB Tools page right over Settings (on its
    # "Start" cards) - Back returns to Settings, not to an empty Programs
    # listing as RunAddon left it
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Settings.xml'),
        'not_found_ok': True,
        'old': ('                                        <icon>special://skin/extras/icons/abk/abtools.png</icon>\n'
                '                                        <onclick>RunAddon(plugin.program.abukarimtools)</onclick>\n'),
        'new': ('                                        <icon>special://skin/extras/icons/abk/abtools.png</icon>\n'
                '                                        <onclick>RunPlugin(plugin://plugin.program.abukarimtools/?mode=settings_window&amp;from=settings)</onclick>  <!-- ABK 5.2.0: over Settings -->\n'),
        'already_patched_check': '<!-- ABK 5.2.0: over Settings -->',
        'description': 'AF3 Settings > Customisation - AB Tools opens over Settings (Settings.xml)',
    },
    # 4.7.37: drop the 4.7.36 buttons (AF3 icons only, no Lucent focus);
    # the v2 block below goes in at the same place.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': r'(</include>)\n\n {24}<!-- ABUKARIM: AF3 disc menu buttons -->[\s\S]*?<!-- /ABUKARIM: AF3 disc menu buttons -->',
        'fallback_repl': r'\1',
        'description': 'AF3 Disc Menu - remove the 4.7.36 buttons',
    },
    # 4.7.43: v2 (80 px icons) out; v3 sizes its icons like the OSD buttons
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': r'(</include>)\n\n {24}<!-- ABUKARIM: AF3 disc menu buttons v2 -->[\s\S]*?<!-- /ABUKARIM: AF3 disc menu buttons v2 -->',
        'fallback_repl': r'\1',
        'description': 'AF3 Disc Menu - remove the 4.7.36-4.7.42 buttons (v2)',
    },
    # 4.8.79: v3 out; v4 also shows on discs served by disc_stream (abkdisc)
    # and on disc links with no .iso that the rescue opened (abk.disc.source)
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': r'(</include>)\n\n {24}<!-- ABUKARIM: AF3 disc menu buttons v3 -->[\s\S]*?<!-- /ABUKARIM: AF3 disc menu buttons v3 -->',
        'fallback_repl': r'\1',
        'description': 'AF3 Disc Menu - remove the 4.7.43-4.8.78 buttons (v3)',
    },
    # 4.8.81: v4 out; v5 also shows on one .m2ts of a whole disc from a debrid torrent
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': r'(</include>)\n\n {24}<!-- ABUKARIM: AF3 disc menu buttons v4 -->[\s\S]*?<!-- /ABUKARIM: AF3 disc menu buttons v4 -->',
        'fallback_repl': r'\1',
        'description': 'AF3 Disc Menu - remove the 4.8.79-4.8.80 buttons (v4)',
    },
    # 4.12.107: v6 out; v7 picks the button by the path (see _AF3_DISCMENU_XML)
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': r'(</include>)\n\n {24}<!-- ABUKARIM: AF3 disc menu buttons v6 -->[\s\S]*?<!-- /ABUKARIM: AF3 disc menu buttons v6 -->',
        'fallback_repl': r'\1',
        'description': 'AF3 Disc Menu - remove the 4.12.87-4.12.106 buttons (v6)',
    },
    # 4.12.87: v5 out; v6 finds the .m2ts with a header after it (|User-Agent=...)
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': r'(</include>)\n\n {24}<!-- ABUKARIM: AF3 disc menu buttons v5 -->[\s\S]*?<!-- /ABUKARIM: AF3 disc menu buttons v5 -->',
        'fallback_repl': r'\1',
        'description': 'AF3 Disc Menu - remove the 4.8.81-4.12.86 buttons (v5)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': _AF3_DISCMENU_ANCHOR,
        'new': _AF3_DISCMENU_ANCHOR + _AF3_DISCMENU_XML,
        'already_patched_check': '<!-- ABUKARIM: AF3 disc menu buttons v7 -->',
        'description': 'AF3 Disc Menu - OSD buttons (disc menu / normal player) for ISO streams',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': _AF3_DISCMENU_ONLEFT_OLD,
        'new': _AF3_DISCMENU_ONLEFT_NEW,
        'already_patched_check': '<!-- ABUKARIM: AF3 disc menu buttons (left from the right bar) -->',
        'description': 'AF3 Disc Menu - right bar Left goes to the disc menu button',
    },
    # ── AF3: Subtitle Look button (4.6.2, toggle 'af3_substyle') ──
    # Icon into extras/icons, the button before Video settings in VideoOSD,
    # and a matching popup slot. revert_when_off takes both XML parts out
    # again when the switch is turned off.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('extras', 'icons', 'substyle.png'),
        'toggle': 'af3_substyle',
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_substyle', 'substyle.png'),
        'description': 'AF3 Subtitle Look - OSD icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'toggle': 'af3_substyle',
        'not_found_ok': True,
        'old': _AF3_SUBSTYLE_ANCHOR,
        'new': _AF3_SUBSTYLE_XML + _AF3_SUBSTYLE_ANCHOR,
        'already_patched_check': '<!-- ABUKARIM: AF3 subtitle look button -->',
        'revert_when_off': (_AF3_SUBSTYLE_XML + _AF3_SUBSTYLE_ANCHOR, _AF3_SUBSTYLE_ANCHOR),
        'description': 'AF3 Subtitle Look - OSD button (height, size, font)',
    },
    {
        # 4.12.55: a button patched by an older AB Tools gets the open-on-hover lines
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'toggle': 'af3_substyle',
        'not_found_ok': True,
        'old': _AF3_SUBSTYLE_HOVER_OLD,
        'new': ('                            <onclick>CancelAlarm(abk_subquick_hover,true)</onclick>\n'
                + _AF3_SUBSTYLE_HOVER_OLD.replace('                        </control>\n',
                                                  _AF3_SUBSTYLE_HOVER + '                        </control>\n')),
        'already_patched_check': 'ABK subquick hover',
        'description': 'AF3 Subtitle Look - open the panel on hover',
    },
    {
        # 4.12.58: the one-second wait of 4.12.55-57 goes
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'toggle': 'af3_substyle',
        'not_found_ok': True,
        'old': _AF3_SUBSTYLE_HOVER_V1,
        'new': _AF3_SUBSTYLE_HOVER,
        'already_patched_check': '<!-- ABK subquick hover v4 -->',
        'description': 'AF3 Subtitle Look - open the panel on focus (1 s)',
    },
    {
        # 4.12.65: the at-once opening of 4.12.58-64 waits two seconds again
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'toggle': 'af3_substyle',
        'not_found_ok': True,
        'old': _AF3_SUBSTYLE_HOVER_V2,
        'new': _AF3_SUBSTYLE_HOVER,
        'already_patched_check': '<!-- ABK subquick hover v4 -->',
        'description': 'AF3 Subtitle Look - open the panel on focus (1 s)',
    },
    {
        # 4.12.71: the two-second wait of 4.12.65-70 becomes one second
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'toggle': 'af3_substyle',
        'not_found_ok': True,
        'old': _AF3_SUBSTYLE_HOVER_V3,
        'new': _AF3_SUBSTYLE_HOVER,
        'already_patched_check': '<!-- ABK subquick hover v4 -->',
        'description': 'AF3 Subtitle Look - open the panel after 1 s on focus',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'toggle': 'af3_substyle',
        'not_found_ok': True,
        'old': _AF3_SUBTOOLS_POPUP_ANCHOR,
        'new': _AF3_SUBSTYLE_POPUP_XML + _AF3_SUBTOOLS_POPUP_ANCHOR,
        'already_patched_check': '<!-- ABUKARIM: AF3 subtitle look button (popup slot) -->',
        'revert_when_off': (_AF3_SUBSTYLE_POPUP_XML + _AF3_SUBTOOLS_POPUP_ANCHOR, _AF3_SUBTOOLS_POPUP_ANCHOR),
        'description': 'AF3 Subtitle Look - matching slot in OSD popups',
    },
    # ── Lucent theme for Fen Light, Red Light, POV & Umbrella ──
    # 3.4.39: a Toggles-menu feature with one switch per add-on (lucent_toggle.py),
    # gated by 'feature': 'lucent_<profile>' - no longer in the Apply Patches list.
    # Source results + scraping/resolving windows restyled after the Lucent theme
    # for Seren (djdirty60/Seren-Thema). One entry per add-on; lucent_sources.py
    # copies the helper/textures/XMLs, adds fenced hooks, and backs up the stock
    # XMLs so switching the toggle off restores them (see _revert_disabled).
    {'addon_id': 'plugin.video.fenlight', 'lucent': 'fenlight', 'feature': 'lucent_fenlight', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'sources_results.xml'),
     'old': '', 'new': '', 'description': 'Fen Light - Glass theme source windows'},
    {'addon_id': 'plugin.video.redlight', 'lucent': 'redlight', 'feature': 'lucent_redlight', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'sources_playback.xml'),
     'old': '', 'new': '', 'description': 'Red Light - Glass theme source windows'},
    {'addon_id': 'plugin.video.pov', 'lucent': 'pov', 'feature': 'lucent_pov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'sources_results.xml'),
     'old': '', 'new': '', 'description': 'POV - Glass theme source windows'},
    {'addon_id': 'plugin.video.umbrella', 'lucent': 'umbrella', 'feature': 'lucent_umbrella', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'source_results.xml'),
     'old': '', 'new': '', 'description': 'Umbrella - Glass theme source windows'},
    # 4.12.172: BetterPOV (POV's windows) and ArabLite (themed stream picker)
    {'addon_id': 'plugin.video.betterpov', 'lucent': 'betterpov', 'feature': 'lucent_betterpov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'sources_results.xml'),
     'old': '', 'new': '', 'description': 'BetterPOV - Glass theme source windows'},
    {'addon_id': 'plugin.video.arablite', 'lucent': 'arablite', 'feature': 'lucent_arablite', 'not_found_ok': True,
     'rel_path': 'default.py',
     'old': '', 'new': '', 'description': 'ArabLite - Glass theme stream picker'},
    # ── POV: metadata memory cache compares a text expiry with a number (4.5.2) ──
    # A movie's meta read back from metacache.db keeps its "expires" column as
    # text, is put in the memory cache (window property) that way, and the next
    # lookup of that title in the session raises TypeError "'<' not supported
    # between instances of 'str' and 'int'" in get_memory_cache - POV then
    # cannot open sources for it (CoreELEC report, kodi.log 2026-10-29).
    {'addon_id': 'plugin.video.pov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'caches', 'meta_cache.py'),
     'old': "\t\texpiry, meta = self.jsloads(cache_data)\n\t\tif expiry < current_time: return None\n",
     'new': "\t\texpiry, meta = self.jsloads(cache_data)\n\t\ttry:\n\t\t\tif int(expiry) < current_time: return None\n\t\texcept (TypeError, ValueError): return None  # ABK: text expiry from metacache.db\n",
     'already_patched_check': '# ABK: text expiry from metacache.db',
     'description': 'POV meta_cache.py - text expiry in the memory cache no longer breaks source search'},
    # ── Najd Smart Subtitles: no feedback screen after a movie / episode (5.2.14) ──
    # After playback ends (or stops past 60 %) Najd asks "how was the subtitle
    # timing?" (autoservice.py _after_episode -> _ask_timing). Taken out here,
    # whatever its own "ask_timing" setting says; subtitles work as before.
    {'addon_id': 'service.subtitles.najdsmart', 'not_found_ok': True,
     'rel_path': 'autoservice.py',
     'old': "        if setting_bool('ask_timing', True):\n            ans = self._ask_timing(fb['video'])\n",
     'new': "        if False and setting_bool('ask_timing', True):  # ABK: no Najd feedback screen after playback\n            ans = self._ask_timing(fb['video'])\n",
     'already_patched_check': '# ABK: no Najd feedback screen after playback',
     'fallback_pattern': r"( +)if setting_bool\('ask_timing', True\):\n",
     'fallback_repl': "\\1if False and setting_bool('ask_timing', True):  # ABK: no Najd feedback screen after playback\n",
     'description': 'Najd Smart Subtitles autoservice.py - no subtitle-timing question after playback'},
    # 4.5.4: the real cause - a metacache.db made by an older POV has its
    # columns in another order (... meta, expires instead of ... expires, meta).
    # POV inserts by position, so meta lands in "expires" and the timestamp in
    # "meta"; reading back gives a number as meta ("argument of type 'int' is
    # not a container or iterable" in get_title) or text as expiry. Insert by
    # column name, and treat a row that is not a meta dict as a cache miss so
    # POV fetches it again and the row is rewritten correctly.
    {'addon_id': 'plugin.video.pov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'caches', 'meta_cache.py'),
     'old': "SET_MOVIE_SHOW = 'INSERT OR REPLACE INTO metadata VALUES (?, ?, ?, ?, ?, ?)'\nSET_SEASON = 'INSERT INTO season_metadata VALUES (?, ?, ?)'\nSET_FUNCTION = 'INSERT INTO function_cache VALUES (?, ?, ?)'\n",
     'new': "SET_MOVIE_SHOW = 'INSERT OR REPLACE INTO metadata (db_type, tmdb_id, imdb_id, tvdb_id, expires, meta) VALUES (?, ?, ?, ?, ?, ?)'  # ABK: by column name\nSET_SEASON = 'INSERT OR REPLACE INTO season_metadata (tmdb_id, expires, meta) VALUES (?, ?, ?)'\nSET_FUNCTION = 'INSERT INTO function_cache (string_id, expires, data) VALUES (?, ?, ?)'\n",
     'already_patched_check': '# ABK: by column name',
     'description': 'POV meta_cache.py - write by column name (metacache.db from an older POV has another column order)'},
    {'addon_id': 'plugin.video.pov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'caches', 'meta_cache.py'),
     'old': "\t\tif not data: return None\n\t\tmeta, expiry = self.jsloads(data[0]), data[1]\n",
     'new': "\t\tif not data: return None\n\t\ttry: meta, expiry = self.jsloads(data[0]), int(data[1])\n\t\texcept (TypeError, ValueError): return None  # ABK: row written in the wrong columns\n\t\tif not isinstance(meta, (dict, list)): return None\n",
     'already_patched_check': '# ABK: row written in the wrong columns',
     'description': 'POV meta_cache.py - a row written in the wrong columns is a cache miss, not a crash'},
    {'addon_id': 'plugin.video.pov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'caches', 'meta_cache.py'),
     'old': "\t\tif not cache_data: return None\n\t\treturn self.jsloads(cache_data[0])\n",
     'new': "\t\tif not cache_data: return None\n\t\ttry: int(cache_data[1])\n\t\texcept (TypeError, ValueError): return None  # ABK: function row in the wrong columns\n\t\treturn self.jsloads(cache_data[0])\n",
     'already_patched_check': '# ABK: function row in the wrong columns',
     'description': 'POV meta_cache.py - function cache row written in the wrong columns is a miss'},
    # 4.10.8: POV rejects a whole debrid torrent as soon as one file ends in
    # .m2ts (raise Exception('_m2ts_check failed') in resolve_external_sources),
    # so full Blu-ray discs (BDMV/STREAM/*.m2ts) never play - Search All picks
    # of UHD disc releases fall through every candidate and end "pick not
    # played" (kodi.log 2026-11-18, The Odyssey 2026). For a movie, keep the
    # .m2ts files: POV's own sort-by-size then plays the largest (the main
    # feature), and the Disc Menu button can reopen it as a disc. Episodes keep
    # the stock rejection (a TV disc's largest .m2ts is not the episode asked for).
    {'addon_id': 'plugin.video.pov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'debrid.py'),
     'old': "\t\t\t\tif filename.endswith('.m2ts'): raise Exception('_m2ts_check failed')\n",
     'new': "\t\t\t\tif filename.endswith('.m2ts'):  # ABK: BDMV disc - play the largest .m2ts\n\t\t\t\t\tif season: raise Exception('_m2ts_check failed')\n\t\t\t\t\tselected_files_append(i); continue\n",
     'already_patched_check': '# ABK: BDMV disc - play the largest .m2ts',
     'description': 'POV debrid.py - full Blu-ray disc torrents play the main .m2ts instead of failing _m2ts_check'},
    # ── Search All (3.4.48): Toggles > Glass Theme > "Search All add-ons" ──
    # Red Light gets Fen Light's device-select modes back (Fen Light has them);
    # TMDbHelper gets the "AB Search All" player that opens resources/lib/ab_search.py.
    {'addon_id': 'plugin.video.redlight', 'lucent': 'redlight_search', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'router.py'),
     'old': '', 'new': '', 'description': 'Red Light - Search All bridge (app_list_sources / app_play_source)'},
    {'addon_id': 'plugin.video.fenlight', 'lucent': 'fenlight_search', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'sources.py'),
     'old': '', 'new': '', 'description': 'Fen Light - remove the 4.7.18 Search All next-episode hook'},
    {'addon_id': 'plugin.video.pov', 'lucent': 'pov_search', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'entry.py'),
     'old': '', 'new': '', 'description': 'POV - Search All bridge (app_list_sources / app_play_source)'},
    {'addon_id': 'plugin.video.betterpov', 'lucent': 'betterpov_search', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'entry.py'),
     'old': '', 'new': '', 'description': 'BetterPOV - Search All bridge (app_list_sources / app_play_source)'},
    # 4.12.127: BetterPOV's auto-start loading screen (windows/splash.py) - off.
    # It covers Kodi's Videos window while BetterPOV's Home opens at boot; Home
    # itself (run_home -> release_splash) works the same without it.
    {'addon_id': 'plugin.video.betterpov', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'entry.py'),
     'old': "\t\tif get_setting('home.enabled', 'true') == 'true':\n\t\t\ttry:\n\t\t\t\tfrom windows.splash import show_splash\n",
     'new': "\t\tif False and get_setting('home.enabled', 'true') == 'true':  # ABK: BetterPOV splash off\n\t\t\ttry:\n\t\t\t\tfrom windows.splash import show_splash\n",
     'already_patched_check': '# ABK: BetterPOV splash off',
     'fallback_pattern': r"if get_setting\('home\.enabled', 'true'\) == 'true':(?=\s*\n\s*try:\s*\n\s*from windows\.splash import show_splash)",
     'fallback_repl': "if False and get_setting('home.enabled', 'true') == 'true':  # ABK: BetterPOV splash off",
     'description': 'BetterPOV entry.py - no auto-start splash screen'},
    {'addon_id': 'plugin.video.umbrella', 'lucent': 'umbrella_search', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'modules', 'router.py'),
     'old': '', 'new': '', 'description': 'Umbrella - Search All bridge (app_list_sources / app_play_source)'},
    {'addon_id': 'plugin.video.dexhub', 'lucent': 'dexhub_search', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'plugin.py'),
     'old': '', 'new': '', 'description': 'Dex Hub - Search All bridge (app_list_sources / app_play_source)'},
    {'addon_id': 'plugin.video.themoviedb.helper', 'base': 'addon_data', 'feature': 'ab_search', 'not_found_ok': True,
     'rel_path': AB_SEARCH_PLAYER, 'inject_file': True, 'old': '', 'new': '',
     'inject_content': _AB_SEARCH_PLAYER_JSON,
     'description': 'TMDbHelper players/abukarim.search_all.json - AB Search All (every add-on in one list)'},
    # 4.6.32: AIOStreams' TMDbHelper player, installed and enabled while
    # plugin.video.aiostreams is installed (always on, content-compared, so a
    # player switched off in TMDbHelper is switched back on). Search All picks
    # AIOStreams up by itself (ab_search.ADDONS).
    {'addon_id': 'plugin.video.themoviedb.helper', 'base': 'addon_data', 'not_found_ok': True,
     'rel_path': os.path.join('players', 'aiostreams.json'), 'inject_file': True,
     'requires_addon': 'plugin.video.aiostreams', 'old': '', 'new': '',
     'inject_content': _AIOSTREAMS_PLAYER_JSON,
     'description': 'TMDbHelper players/aiostreams.json - AIOStreams player (installed and enabled)'},
    # 4.8.45: genre shortcut nodes rebuilt on TMDb discover (with_genres ids,
    # with_id=True) instead of Trakt most-played lists. Always on: shipped
    # under resources/tmdbhelper_nodes/ and forced into TMDbHelper's nodes/
    # folder, replacing a differing copy (byte-compare, so a settled box
    # writes nothing). Skipped while TMDbHelper is not installed.
    {'addon_id': 'plugin.video.themoviedb.helper', 'base': 'addon_data', 'not_found_ok': True,
     'rel_path': os.path.join('nodes', 'Movies Geners.json'), 'inject_file': True,
     'binary': True, 'replace': True, 'requires_addon': 'plugin.video.themoviedb.helper',
     'inject_source': os.path.join('resources', 'tmdbhelper_nodes', 'Movies Geners.json'),
     'old': '', 'new': '',
     'description': 'TMDbHelper nodes/Movies Geners.json - Movie genres on TMDb discover'},
    {'addon_id': 'plugin.video.themoviedb.helper', 'base': 'addon_data', 'not_found_ok': True,
     'rel_path': os.path.join('nodes', 'TV Shows Geners.json'), 'inject_file': True,
     'binary': True, 'replace': True, 'requires_addon': 'plugin.video.themoviedb.helper',
     'inject_source': os.path.join('resources', 'tmdbhelper_nodes', 'TV Shows Geners.json'),
     'old': '', 'new': '',
     'description': 'TMDbHelper nodes/TV Shows Geners.json - TV genres on TMDb discover'},
    # 4.6.33: TMDbHelper 6.20.1 (nextmeta.py get_item_queue) reads
    # sd.sync_succeeded on the Trakt module's TraktSyncDataGetterAllUnHidden
    # ShowsInProgress, which only gained it in script.module.tmdbhelper.sync.
    # trakt 1.2.1 (commit 61876b0, 2026-11-01). With 1.2.0 every "Next
    # episodes" widget load raised AttributeError (kodi.log 2026-11-01
    # 11:20 / 11:36). Back-port of the 1.2.1 property; 1.2.1+ already has
    # "def sync_succeeded", so the entry skips itself there.
    {'addon_id': 'script.module.tmdbhelper.sync.trakt', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'lib', 'tmdbhelper_sync_trakt', 'sync', 'datasync.py'),
     'old': ("    def get_keys(self):\n"
             "        return self.parent_getter.keys\n"
             "\n"
             "    @property\n"
             "    def parent_additional_keys(self):\n"),
     'new': ("    def get_keys(self):\n"
             "        return self.parent_getter.keys\n"
             "\n"
             "    # -- sync_succeeded back-port from 1.2.1 (by ABUKARIM TOOLS) --\n"
             "    @cached_property\n"
             "    def sync_succeeded(self):\n"
             "        return self.get_sync_succeeded()\n"
             "\n"
             "    def get_sync_succeeded(self):\n"
             "        if not getattr(self.parent_getter, 'sync_succeeded', True):\n"
             "            return False\n"
             "        return self.get_calendar_sync_succeeded()\n"
             "\n"
             "    def get_calendar_sync_succeeded(self):\n"
             "        from tmdbhelper.lib.addon.plugin import get_setting\n"
             "        if not get_setting('nextepisodes_usecalendar'):\n"
             "            return True\n"
             "        if not any(item['aired_episodes'] <= item['watched_episodes'] for item in self.parent_getter.items):\n"
             "            return True\n"
             "        return self.calendar_data is not None\n"
             "\n"
             "    @property\n"
             "    def parent_additional_keys(self):\n"),
     'already_patched_check': 'def sync_succeeded',
     'description': 'TMDbHelper Trakt sync datasync.py - sync_succeeded back-port (6.20.1 Next Episodes AttributeError)'},
    # 4.7.17: Trakt sign-in from TMDbHelper 6.20.x did nothing. The button runs
    # RunScript(script.module.tmdbhelper.sync.trakt,action=authenticate) and the
    # module's script.py imports tmdbhelper.lib..., but plugin.video.themoviedb.
    # helper is a pluginsource with no xbmc.python.module library, so Kodi never
    # puts its resources/ folder on sys.path for a script run: ModuleNotFoundError
    # 'tmdbhelper' (kodi.log 2026-11-05 09:56:19 / 09:58:40 / 09:59:56, AM9).
    # Inside TMDbHelper the import works because the plugin's own path is first.
    # Append (not insert) TMDbHelper's resources/ before run() imports anything.
    {'addon_id': 'script.module.tmdbhelper.sync.trakt', 'not_found_ok': True,
     'rel_path': os.path.join('resources', 'script.py'),
     'old': "from xbmc import executebuiltin\n",
     'new': ("from xbmc import executebuiltin\n"
             "\n"
             "\n"
             "# -- TMDbHelper path bootstrap (by ABUKARIM TOOLS) --\n"
             "def _abk_tmdbh_path():\n"
             "    import os\n"
             "    import sys\n"
             "    try:\n"
             "        import xbmcaddon\n"
             "        import xbmcvfs\n"
             "        base = xbmcvfs.translatePath(\n"
             "            xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path'))\n"
             "    except Exception:\n"
             "        return\n"
             "    res = os.path.join(base, 'resources')\n"
             "    if os.path.isdir(os.path.join(res, 'tmdbhelper')) and res not in sys.path:\n"
             "        sys.path.append(res)\n"
             "\n"
             "\n"
             "_abk_tmdbh_path()\n"
             "# -- end TMDbHelper path bootstrap --\n"),
     'already_patched_check': '# -- TMDbHelper path bootstrap (by ABUKARIM TOOLS) --',
     'description': 'TMDbHelper Trakt sync script.py - put TMDbHelper on sys.path (sign-in ModuleNotFoundError)'},
    # 4.7.17: 6.20.x moved the Trakt device-code dialog out of TMDbHelper into
    # this module (tmdbhelper_sync_trakt/api/authenticator.py), so the QR entry
    # on TMDbHelper's authenticator.py has nothing to patch any more. Same QR
    # window (qr_utils.py + trakt_auth_qr.xml injected into TMDbHelper above),
    # now on the module's poller. Keeps 1.2.6's contract: on_success() stores
    # the token and the authorization is returned. If the QR helpers cannot be
    # loaded it falls back to the stock text dialog.
    {'addon_id': 'script.module.tmdbhelper.sync.trakt', 'not_found_ok': True,
     'toggle': 'tmdbh_trakt_auth',
     'rel_path': os.path.join('resources', 'lib', 'tmdbhelper_sync_trakt', 'api', 'authenticator.py'),
     'old': ("    def poller(self):\n"
             "        authorization = None\n"
             "        while True:\n"),
     'new': ("    def poller(self):\n"
             "        # -- Trakt sync QR Auth patch (by ABUKARIM TOOLS) --\n"
             "        try:\n"
             "            import xbmcaddon as _xa\n"
             "            from tmdbhelper.lib.api.trakt.qr_utils import make_qr, remove_qr, get_qr_dialog\n"
             "            _tpath = _xa.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')\n"
             "        except Exception as _e:\n"
             "            kodi_log(f'Trakt QR unavailable ({_e}) - stock dialog', 1)\n"
             "            return self._abk_poller_stock()\n"
             "        _qr_url = self.verification_url or 'https://trakt.tv/activate'\n"
             "        _qr_url = _qr_url.rstrip('/') + '/' + str(self.user_code)\n"
             "        _qr_path = make_qr(_qr_url)\n"
             "        _dlg = get_qr_dialog(_tpath)\n"
             "        _dlg.show()\n"
             "        _dlg.setProperty('user_code', str(self.user_code))\n"
             "        _dlg.setProperty('qr_image', _qr_path)\n"
             "        _dlg.setProperty('progress_width', '530')\n"
             "        _dlg.setProperty('expires_label', 'Expires in %ss' % int(self.expires_in))\n"
             "        authorization = None\n"
             "        try:\n"
             "            while True:\n"
             "                if self.xbmc_monitor.abortRequested() or getattr(_dlg, 'is_canceled', False):\n"
             "                    self.state = 'aborted'\n"
             "                    break\n"
             "                self.progress += self.interval\n"
             "                _left = max(int(self.expires_in) - self.progress, 0)\n"
             "                _w = int(float(_left * 530) / self.expires_in) if self.expires_in else 0\n"
             "                _dlg.setProperty('progress_width', str(_w))\n"
             "                _dlg.setProperty('expires_label', 'Expires in %ss' % _left)\n"
             "                if self.expires_in <= self.progress:\n"
             "                    self.state = 'expired'\n"
             "                    break\n"
             "                authorization = self.trakt_api.get_authorisation_token(self.device_code)\n"
             "                if authorization:\n"
             "                    self.state = 'success'\n"
             "                    break\n"
             "                self.xbmc_monitor.waitForAbort(self.interval)\n"
             "        finally:\n"
             "            try:\n"
             "                _dlg.close()\n"
             "            except Exception:\n"
             "                pass\n"
             "            del _dlg\n"
             "            remove_qr(_qr_path)\n"
             "        if self.state == 'success':\n"
             "            self.on_success(authorization)\n"
             "            return authorization\n"
             "        self.auth_dialog_route()\n"
             "\n"
             "    def _abk_poller_stock(self):\n"
             "        # -- end Trakt sync QR Auth patch --\n"
             "        authorization = None\n"
             "        while True:\n"),
     'already_patched_check': '# -- Trakt sync QR Auth patch (by ABUKARIM TOOLS) --',
     'description': 'TMDbHelper Trakt sync authenticator.py - Trakt QR auth dialog (6.20.x)'},
    # 4.6.34: a4kSubtitles auto-download dies for the rest of the session.
    # TMDbHelper's play opens a dummy item for a split second; the service
    # sees a playing video with an IMDb id and searches, but by then nothing
    # plays: video.get_meta -> getPlayingFile() RuntimeError, "missing imdb
    # id", api.search() returns None and "for result in results" raises
    # TypeError in the service's main loop, which ends main_service.py
    # (kodi.log 2026-11-01 11:18:08, 11:54:34). None = no results.
    {'addon_id': 'service.subtitles.a4ksubtitles', 'not_found_ok': True,
     'rel_path': os.path.join('a4kSubtitles', 'service.py'),
     'old': "        results = api.search(params)\n        for result in results:\n",
     'new': "        results = api.search(params) or []  # ABK: search without a playing file returns None\n"
            "        for result in results:\n",
     'already_patched_check': '# ABK: search without a playing file returns None',
     'description': 'a4kSubtitles service.py - empty search no longer kills the auto-download service'},
    # 4.12.21: a4kSubtitles hash read on a slow stream (kodi.log 2026-11-22 17:28:46).
    # get_meta() hashes the first and last 64k of the playing file (OpenSubtitles
    # hash). On a usenet/debrid link the seek to the end can time out in Kodi's curl;
    # readBytes() then returns fewer than 8 bytes and struct.unpack raises
    # "unpack requires a buffer of 8 bytes" - caught by get_meta, but it prints a
    # full traceback to kodi.log every time. A short read now ends the hash cleanly
    # (no hash, as for a small file) and logs one line instead.
    {'addon_id': 'service.subtitles.a4ksubtitles', 'not_found_ok': True,
     'rel_path': os.path.join('a4kSubtitles', 'lib', 'video.py'),
     'old': "        except: chunk = file.read(__byte_size)\n"
            "        (value,) = struct.unpack(__longlong_format_char, chunk)\n",
     'new': "        except: chunk = file.read(__byte_size)\n"
            "        if len(chunk) < __byte_size:  # ABK: short read on a slow stream\n"
            "            raise EOFError('short read (%d bytes)' % len(chunk))\n"
            "        (value,) = struct.unpack(__longlong_format_char, chunk)\n",
     'already_patched_check': '# ABK: short read on a slow stream',
     'description': 'a4kSubtitles video.py - short read while hashing a stream ends the hash cleanly'},
    {'addon_id': 'service.subtitles.a4ksubtitles', 'not_found_ok': True,
     'rel_path': os.path.join('a4kSubtitles', 'lib', 'video.py'),
     'old': "            __set_size_and_hash(core, meta, filepath)\n"
            "        except:\n"
            "            import traceback\n"
            "            traceback.print_exc()\n",
     'new': "            __set_size_and_hash(core, meta, filepath)\n"
            "        except EOFError as _abk_e:  # ABK: stream too slow to hash\n"
            "            meta.filehash = ''\n"
            "            logger.info('file hash skipped: %s' % _abk_e)\n"
            "        except:\n"
            "            import traceback\n"
            "            traceback.print_exc()\n",
     'already_patched_check': '# ABK: stream too slow to hash',
     'description': 'a4kSubtitles video.py - a stream too slow to hash logs one line, not a traceback'},
]


# ── script.skinvariables: broken Arabic strings.po (3.3.6) ──
# kodi.log 2026-10-14 05:44:18: 13 x "POParser: missing msgstr line in entry"
# while loading resource.language.ar_sa. script.skinvariables 2.2.8 (taiseer999
# .github.io repo/zips) has the Arabic text on a SECOND msgid line instead of msgstr, so
# Kodi drops those entries and shows English. Each entry rewrites one string
# as a proper msgstr in Modern Standard Arabic (the old text also had English
# "to" / "as" and typos). Always-on bug fix (no toggle); idempotent through
# the msgstr sentinel; skips cleanly once upstream ships a fixed file.
# ── Arctic Fuse 3 on LibreELEC: LibreELEC start-up logo (3.4.2) ──
# User request 2026-10-14: on LibreELEC replace the AF3 start-up logo
# (Includes_Objects.xml Object_StartUp_Logo: CE.png + 'CoreELEC "NG"') with
# extras/icons/libreelec.png + "LibreELEC" at double size, which needs a
# font_logo_xlarge in Includes_Font.xml. Targeted edits, NOT the whole files:
# the supplied Includes_Font.xml / Includes_Objects.xml predate AF3 5.17.0 and
# would delete font_infotag_bold, font_title_info and Object_Statistics_Panel.
# 'os': 'libreelec' = only on LibreELEC (/etc/os-release ID), see _os_id().
# 3.4.19: also matches a logo block an earlier ABK platform patch wrote (its
# "<!-- ABK ... logo -->" marker), so a box that changes platform - CoreELEC 21
# NG upgraded to 22 NO, say - gets the new logo instead of keeping the old one.
_AF3_LOGO_RE = (r'<include name="Object_StartUp_Logo">\s*(?:<!-- ABK [^>]*? logo -->\s*)?'
                r'<control type="grouplist">.*?</control>\s*</control>')
_AF3_LE_LOGO = (
    '<include name="Object_StartUp_Logo">\n'
    '        <!-- ABK LibreELEC logo -->\n'
    '        <control type="grouplist">\n'
    '            <height>260</height>\n'
    '            <centertop>350</centertop>\n'   # 4.12.53: lower, ends where AF3's own logo ends (was 265)
    '            <orientation>vertical</orientation>\n'
    '            <align>center</align>\n'
    '            <control type="image">\n'
    '                <width>192</width>\n'
    '                <height>192</height>\n'
    '                <centerleft>50%</centerleft>\n'
    '                <aspectratio>keep</aspectratio>\n'
    '                <texture>special://skin/extras/icons/libreelec.png</texture>\n'
    '            </control>\n'
    '            <control type="label">\n'
    '                <height>60</height>\n'
    '                <textcolor>main_fg_100</textcolor>\n'
    '                <label>LibreELEC</label>\n'
    '                <font>font_logo_xlarge</font>\n'
    '                <align>center</align>\n'
    '            </control>\n'
    '        </control>')
_AF3_LE_FONT = (
    '\n            <!-- ABK LibreELEC logo font -->\n'
    '            <font>\n'
    '                <name>font_logo_xlarge</name>\n'
    '                <filename>Questrial-Regular.ttf</filename>\n'
    '                <size>110</size>\n'
    '            </font>')

PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'os': 'libreelec',
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': '<!-- ABK LibreELEC logo -->',
        # the FIRST grouplist of Object_StartUp_Logo (image + label)
        'fallback_pattern': _AF3_LOGO_RE,
        'fallback_repl': _AF3_LE_LOGO.replace('\\', '\\\\'),
        'regex_flags': re.S,
        'description': 'AF3 on LibreELEC - LibreELEC start-up logo',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Font.xml'),
        'os': 'libreelec',
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': '<!-- ABK LibreELEC logo font -->',
        'obsolete_if_contains': '<name>font_logo_xlarge</name>',
        'fallback_pattern': r'(<font>\s*<name>font_logo_large</name>.*?</font>)',
        'fallback_repl': r'\1' + _AF3_LE_FONT,
        'regex_flags': re.S,
        'description': 'AF3 on LibreELEC - font_logo_xlarge for the logo',
    },
]


# ── Arctic Fuse 3: one skin (Piers repo) for every platform (3.4.18) ──
# All three skins.json now install the SAME AF3 from taiseer999Piers.github.io
# (its start-up logo says CoreELEC "NO" = Piers / Kodi 22). On a Kodi 21.3 or a
# CoreELEC 21.3 "NG" box the two platform-specific bits are put back:
#   * Includes_Objects.xml Object_StartUp_Logo  -> kodi.png + KODI  /
#                                                  CE.png + CoreELEC "NG"
#   * extras/profiles/Mountains (1).jpg         -> Kodi / CoreELEC picture
# The logo is a TARGETED edit, not the supplied whole Includes_Objects.xml:
# those copies predate AF3 50.11.9 and would delete Object_StatisticsDots_Month
# (verified against the Piers repo source 2026-10-21) - the logo block is the
# only platform difference between them. 'platform' gate = _platform_id():
# 'kodi21' (not CoreELEC/LibreELEC, Kodi 21), 'coreelec21' (CoreELEC, Kodi 21),
# 3.4.19: 'kodi22' / 'coreelec22' (Kodi 22 and newer, e.g. 23 alpha) get the
# splash logo too - plain Kodi shows KODI, CoreELEC shows CoreELEC "NO"; the
# Mountains picture stays the skin's own Kodi 22 one there. LibreELEC (21 and
# 22) keeps its own logo patch above, which is not version-gated.
def _af3_logo_block(tag, icon, label):
    return (
        '<include name="Object_StartUp_Logo">\n'
        '        <!-- ABK %s logo -->\n'
        '        <control type="grouplist">\n'
        '            <height>128</height>\n'
        '            <centertop>420</centertop>\n'   # 4.12.53: AF3 upstream position (was 350)
        '            <orientation>vertical</orientation>\n'
        '            <align>center</align>\n'
        '            <control type="image">\n'
        '                <width>96</width>\n'
        '                <height>96</height>\n'
        '                <centerleft>50%%</centerleft>\n'
        '                <aspectratio>keep</aspectratio>\n'
        '                <texture>special://skin/extras/icons/%s</texture>\n'
        '            </control>\n'
        '            <control type="label">\n'
        '                <height>32</height>\n'
        '                <textcolor>main_fg_100</textcolor>\n'
        '                <shadowcolor>main_bg_30</shadowcolor>\n'
        '                <label>%s</label>\n'
        '                <font>font_logo_large</font>\n'
        '                <align>center</align>\n'
        '            </control>\n'
        '        </control>') % (tag, icon, label)


_AF3_PLATFORMS = (
    # platform id,  sentinel tag,   icon,       label,               asset folder
    ('kodi21',     'Kodi 21',      'kodi.png', 'KODI',              'kodi21'),
    ('coreelec21', 'CoreELEC NG',  'CE.png',   'CoreELEC "NG"',     'coreelec21'),
    ('kodi22',     'Kodi 22',      'kodi.png', 'KODI',              None),
    ('coreelec22', 'CoreELEC NO',  'CE.png',   'CoreELEC "NO"',     None),
)

for _pid, _tag, _icon, _label, _dir in _AF3_PLATFORMS:
    PATCHES += [
        {
            'addon_id': 'skin.arctic.fuse.3',
            'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
            'platform': _pid,
            'not_found_ok': True,
            'old': '', 'new': '',
            'already_patched_check': '<!-- ABK %s logo -->' % _tag,
            # the FIRST grouplist of Object_StartUp_Logo (image + label)
            'fallback_pattern': _AF3_LOGO_RE,
            'fallback_repl': _af3_logo_block(_tag, _icon, _label).replace('\\', '\\\\'),
            'regex_flags': re.S,
            'description': 'AF3 on %s - %s start-up logo' % (_tag, _label),
        },
    ]
    if _dir:
        PATCHES += [
        {
            'addon_id': 'skin.arctic.fuse.3',
            'rel_path': os.path.join('extras', 'profiles', 'Mountains (1).jpg'),
            'platform': _pid,
            'inject_file': True,
            'binary': True,
            'replace': True,
            'not_found_ok': True,
            'inject_source': os.path.join('resources', 'af3_platform', _dir,
                                          'Mountains (1).jpg'),
            'description': 'AF3 on %s - profile picture Mountains (1).jpg' % _tag,
        },
        ]


_SKINVARS_AR_FIX = (
    # id, Arabic (po-escaped: \n stays a literal backslash-n)
    ('32018', r'تمت إضافة\n[B]{}[/B]\nإلى\n[B]{}[/B]'),
    ('32025', r'أُضيف\n[B]{}[/B]\nبوصفه\n[B]{}[/B]'),
    ('32028', r'تم استيراد\n[B]{}[/B]\nإلى\n[B]{}[/B]'),
    ('32034', 'أدخل اسم تسمية المعلومات أو الخاصية المخصّصة لـ[LOWERCASE]{}[/LOWERCASE]'),
    ('32035', 'أدخل القيمة المخصّصة لـ[LOWERCASE]{}[/LOWERCASE] للمطابقة'),
    ('32036', 'أقل من <'),
    ('32037', 'أقل من أو يساوي <='),
    ('32038', 'يساوي =='),
    ('32039', 'لا يساوي !='),
    ('32040', 'أكبر من أو يساوي >='),
    ('32041', 'أكبر من >'),
    ('32043', '[COLOR=red][B]تحذير[/B][/COLOR]: لا يمكن التراجع عن هذا الإجراء.'),
    ('32084', '[B][COLOR=red]تحذير[/COLOR][/B]: ستُضيف هذه القائمة {item_count} '
              'عنصرًا جديدًا (مع تخطّي {skip_count} من العناصر المضافة سابقًا). '
              'لا يمكن التراجع عن هذا الإجراء.'),
)


def _skinvars_ar_entry(sid, ar):
    # sentinel: the msgctxt line is NOT in it (it never changes); the msgstr
    # up to the first escape is unique per entry and contains no backslash,
    # so it is a plain substring of both the output and fallback_repl.
    head = ar.split('\\')[0]
    sentinel = 'msgstr "%s%s' % (head, '"' if head == ar else '')
    return {
        'addon_id': 'script.skinvariables',
        'rel_path': os.path.join('resources', 'language', 'resource.language.ar_sa', 'strings.po'),
        'old': '',
        'new': '',
        'already_patched_check': sentinel,
        'fallback_pattern': (r'msgctxt "#%s"\r?\nmsgid ("[^\r\n]*")\r?\nmsg(?:id|str) "[^\r\n]*"' % sid),
        'fallback_repl': 'msgctxt "#%s"\nmsgid \\g<1>\nmsgstr "%s"' % (sid, ar.replace('\\', '\\\\')),
        'not_found_ok': True,
        'description': 'skinvariables ar_sa strings.po #%s - msgstr in MSA' % sid,
    }


PATCHES += [_skinvars_ar_entry(_sid, _ar) for _sid, _ar in _SKINVARS_AR_FIX]

# ── TMDbHelper: Taiseer's Arabic translation (4.12.32) ──
# resources/tmdbhelper_ar/strings.po (Fusha, 723 entries - every string of
# TMDbHelper 6.22.x) replaces plugin.video.themoviedb.helper's ar_sa
# strings.po. Byte-compared, so a settled box rewrites nothing; a TMDbHelper
# update that ships its own ar_sa file gets ours back on the next sweep.
PATCHES += [
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'language', 'resource.language.ar_sa', 'strings.po'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'inject_source': os.path.join('resources', 'tmdbhelper_ar', 'strings.po'),
        # 4.12.34: Kodi reads an add-on's strings.po once - say a restart is needed
        'restart_note': 32373,
        'description': 'TMDbHelper - Arabic strings.po (ar_sa, Fusha)',
    },
]


# ── TMDbHelper: crash after backing out of the player list (4.10.12) ──
# Kodi 22 RC2 crashed (SIGSEGV in CGUIListItem::FreeMemory on the
# LanguageInvoker thread, from PyGC_Collect at script exit) when the player
# list was cancelled: TMDbHelper returned "lib.player - Failure!" while the
# DialogSelect closing animation was still drawing the player ListItems, and
# the script's exit freed them under the GUI thread. The patch waits until
# the select dialog has finished closing before TMDbHelper goes on.
PATCHES += [
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'rel_path': os.path.join('resources', 'tmdbhelper', 'lib', 'player', 'dialog', 'standard.py'),
        'not_found_ok': True,
        'old': '        x = Dialog().select(\n            header or get_localized(32042),\n            [i.listitem for i in players_list],\n            useDetails=detailed\n        )\n',
        'new': "        x = Dialog().select(\n            header or get_localized(32042),\n            [i.listitem for i in players_list],\n            useDetails=detailed\n        )\n        try:  # ABUKARIM: let the select dialog finish closing before its listitems can be freed\n            import xbmc\n            _monitor = xbmc.Monitor()\n            for _ in range(40):\n                if not xbmc.getCondVisibility('Window.IsVisible(selectdialog)'):\n                    break\n                if _monitor.waitForAbort(0.05):\n                    break\n            xbmc.sleep(150)\n        except Exception:\n            pass\n",
        'already_patched_check': '# ABUKARIM: let the select dialog finish closing',
        'description': 'TMDbHelper - wait for the player list to close (Kodi 22 crash)',
    },
]


# ── script.skinvariables multisearch: context menu on search results (4.10.11) ──
# Python windows skip Kodi's media-window actions, so a long press / C on a
# search result did nothing (SkinVariables only handles Info there). The
# patch opens a menu: Information, Play/Open, and TMDbHelper's own context
# actions (Play with, Browse lists, Sync options, Refresh details, Add to library).
PATCHES += [
    {
        'addon_id': 'script.skinvariables',
        'rel_path': os.path.join('resources', 'lib', 'multisearch', 'window.py'),
        'not_found_ok': True,
        'old': '        if action_id == xbmcgui.ACTION_SHOW_INFO:\n            window.show_info(self.control_id)\n',
        'new': '        if action_id == xbmcgui.ACTION_SHOW_INFO:\n            window.show_info(self.control_id)\n        elif action_id in (xbmcgui.ACTION_CONTEXT_MENU, 101):  # ABUKARIM: context menu\n            window.show_context(self.control_id)\n',
        'already_patched_check': '# ABUKARIM: context menu\n',
        'description': 'SkinVariables multisearch - context menu key on results',
    },
    {
        'addon_id': 'script.skinvariables',
        'rel_path': os.path.join('resources', 'lib', 'multisearch', 'window.py'),
        'not_found_ok': True,
        'old': '    def stop(self):\n        """Store the search text for the session, drop the queued searches and wait for the running searches."""',
        'new': '    def show_context(self, control_id):  # ABUKARIM: context menu for search results\n        try:\n            result = self.get_selected_result(control_id)\n        except (IndexError, KeyError):\n            return\n        try:\n            import xbmcaddon\n            item = result.item\n            info = item.infolabels or {}\n            ids = item.uniqueids or {}\n            mediatype = info.get(\'mediatype\') or \'\'\n            tmdb_id = ids.get(\'tmdb\') or \'\'\n            tmdb_type = {\'movie\': \'movie\', \'tvshow\': \'tv\', \'season\': \'tv\', \'episode\': \'tv\', \'set\': \'collection\',\n                         \'actor\': \'person\', \'person\': \'person\'}.get(mediatype, \'\')\n            season, episode = info.get(\'season\'), info.get(\'episode\')\n            ext = []\n            if tmdb_id and tmdb_type:\n                th = xbmcaddon.Addon(\'plugin.video.themoviedb.helper\').getLocalizedString\n                base = \'tmdb_type=%s,tmdb_id=%s\' % (tmdb_type, tmdb_id)\n                if mediatype == \'episode\' and season not in (None, \'\', -1) and episode not in (None, \'\', -1):\n                    base += \',season=%s,episode=%s\' % (season, episode)\n                elif mediatype == \'season\' and season not in (None, \'\', -1):\n                    base += \',season=%s\' % season\n                run = \'RunScript(plugin.video.themoviedb.helper,%s,%s)\'\n                if mediatype in (\'movie\', \'episode\'):\n                    ext.append((th(32061),\n                                run % (\'play=%s\' % tmdb_type, \'tmdb_id=%s\' % tmdb_id + (\',season=%s,episode=%s\' % (season, episode) if mediatype == \'episode\' else \'\') + \',ignore_default=true\')))\n                ext.append((th(32235), run % (\'related_lists\', base)))\n                ext.append((th(32549), run % (\'sync_options\', base)))\n                ext.append((th(32233), run % (\'refresh_details\', base)))\n                if mediatype in (\'movie\', \'tvshow\', \'season\', \'episode\'):\n                    ext.append((xbmc.getLocalizedString(20444), run % (\'add_to_library\', \'tmdb_type=%s,tmdb_id=%s\' % (tmdb_type, tmdb_id))))\n            items = [(xbmc.getLocalizedString(19033), None), (xbmc.getLocalizedString(208) if not item.is_folder else xbmc.getLocalizedString(1024), result.builtin)] + ext\n            choice = xbmcgui.Dialog().contextmenu([label for label, _ in items])\n            if choice < 0:\n                return\n            if choice == 0:\n                xbmcgui.Dialog().info(result.listitem)\n            elif choice == 1:\n                self.open_result(control_id)\n            else:\n                xbmc.executebuiltin(items[choice][1])\n        except Exception as error:\n            xbmc.log(\'[AbukarimTools] multisearch context menu: %s\' % error, xbmc.LOGWARNING)\n\n    def stop(self):\n        """Store the search text for the session, drop the queued searches and wait for the running searches."""',
        'already_patched_check': '# ABUKARIM: context menu for search results',
        'description': 'SkinVariables multisearch - context menu for results',
    },
]


# ── script.skinvariables: ListItems kept after their window closes (4.12.120) ──
# Crash log 2026-12-02 15:31:00 (AM9 Pro, friend's box): SIGSEGV in
# __dynamic_cast <- CGUIControlLookup::RemoveLookup <- ~CGUIListItem <-
# ListItem::~ListItem <- PyGC_Collect <- CPythonInvoker::onExecutionDone, on the
# thread of the multisearch window (opened 15:05, closed 15:31). SkinVariables
# 2.3.15 keeps every result's ListItem on the item (self._listitem / _info_tag
# in filterdir/jsonrpc/items.py). They outlive the window; Kodi frees them in the
# exit GC, and the layout the list rendered on them still points at the freed
# list. Upstream fixed it after 2.3.15 (jurialmunkey d3ac1b2, issue #103,
# 2026-11-29, no new version yet) - these entries are that fix, and step aside
# once the installed copy has it (obsolete_if_contains).
def _abk_fix_text(name):
    try:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(root, 'resources', 'skinvariables_fix', name), 'r', encoding='utf-8') as f:
            return f.read()
    except Exception:
        return ''


PATCHES += [
    {
        'addon_id': 'script.skinvariables',
        'rel_path': os.path.join('resources', 'lib', 'filterdir', 'jsonrpc', 'items.py'),
        'not_found_ok': True,
        'old': ('        self._listitem = ListItem(label=self.label, label2=self.label2, path=self.path, offscreen=True)\n'
                '        self._listitem.setLabel2(self.label2)\n'
                '        self._listitem.setArt(self.artwork)\n'
                '        library = self.library_adapter\n'
                '        self._info_tag = library.get_info_tag(self._listitem)\n'
                '        library.set_info(self._info_tag, self)\n'
                '        self._listitem.setProperties(self.infoproperties)\n'
                '        return self._listitem\n'),
        'new': ('        # ABUKARIM: no kept ListItem (upstream #103) - the list owns it, nothing left for the exit GC\n'
                '        listitem = ListItem(label=self.label, label2=self.label2, path=self.path, offscreen=True)\n'
                '        listitem.setLabel2(self.label2)\n'
                '        listitem.setArt(self.artwork)\n'
                '        library = self.library_adapter\n'
                '        library.set_info(library.get_info_tag(listitem), self)\n'
                '        listitem.setProperties(self.infoproperties)\n'
                '        return listitem\n'),
        'already_patched_check': '# ABUKARIM: no kept ListItem (upstream #103)',
        'obsolete_if_contains': 'library.set_info(library.get_info_tag(listitem), self)',
        'description': 'SkinVariables - no ListItems kept after the window closes (multisearch exit crash)',
    },
    {
        # works with both preview.py versions: value objects get a new
        # ListItem per fill, plain ListItems (unpatched file) go in as before
        'addon_id': 'script.skinvariables',
        'rel_path': os.path.join('resources', 'lib', 'viewtypes', 'window.py'),
        'not_found_ok': True,
        'old': ('        for view_id, listitems in self.previews.items():\n'
                '            self.getControl(int(view_id)).addItems(list(listitems))\n'),
        'new': ('        # ABUKARIM: new ListItems for each fill (upstream #103)\n'
                '        for view_id, items in self.previews.items():\n'
                '            self.getControl(int(view_id)).addItems(\n'
                '                [i.get_listitem() if hasattr(i, \'get_listitem\') else i for i in items])\n'),
        'already_patched_check': '# ABUKARIM: new ListItems for each fill (upstream #103)',
        'obsolete_if_contains': 'New ListItems for each fill so the lists own them',
        'description': 'SkinVariables viewtypes - new ListItems for each fill',
    },
    {
        # whole file: 2.3.15 exactly -> the upstream fixed file (any other
        # content is left alone)
        'addon_id': 'script.skinvariables',
        'rel_path': os.path.join('resources', 'lib', 'viewtypes', 'preview.py'),
        'not_found_ok': True,
        'old': _abk_fix_text('preview_2.3.15.py'),
        'new': _abk_fix_text('preview_fixed.py'),
        'already_patched_check': '# ABUKARIM: upstream fix #103',
        'obsolete_if_contains': 'class PreviewListItem:',
        'description': 'SkinVariables viewtypes - preview values instead of kept ListItems',
    },
]



# ── AB Scrapers support for Fenlight & Umbrella (3.4.16) ──
# script.module.abscrapers merges CocoScrapers + Gears + Magneto behind one
# magneto-style API (abscrapers.sources()). Two things kept it out:
#  1. Fenlight's import_external_scrapers() hard-requires
#     <module>.modules.control.getProviderDefaults(); when that import fails it
#     returns False and Fenlight drops ALL external scrapers ("Error Importing
#     External Module"). Made tolerant: modules.control -> <module>.common ->
#     no defaults (only affects the "default providers only" scrape mode).
#  2. With no external module chosen yet, both add-ons refuse to scrape
#     externals. If AB Scrapers is installed and nothing was chosen, they now
#     fall back to it. A module the user picked by hand always wins.
_ABS_FEN_DEFAULTS_OLD = (
    "\t\t\tself.provider_defaults = [k.split('.')[1] for k, v in manual_function_import("
    "'%s.modules.control' % self.ext_name, 'getProviderDefaults')().items() if v == 'true']")
_ABS_FEN_DEFAULTS_NEW = (
    "\t\t\t# -- AB Scrapers support (by ABUKARIM TOOLS) --\r\n"
    "\t\t\ttry: _abk_defaults = manual_function_import('%s.modules.control' % self.ext_name, 'getProviderDefaults')()\r\n"
    "\t\t\texcept Exception:\r\n"
    "\t\t\t\ttry: _abk_defaults = manual_function_import('%s.common' % self.ext_name, 'getProviderDefaults')()\r\n"
    "\t\t\t\texcept Exception: _abk_defaults = {}\r\n"
    "\t\t\tself.provider_defaults = [k.split('.')[1] for k, v in _abk_defaults.items() if v == 'true']")
_ABS_FEN_INFO_OLD = "\tif module in ('empty_setting', ''): return None, ''"
_ABS_FEN_INFO_NEW = (
    "\tif module in ('empty_setting', ''):\r\n"
    "\t\t# -- AB Scrapers default external module (by ABUKARIM TOOLS) --\r\n"
    "\t\tif __import__('xbmc').getCondVisibility('System.HasAddon(script.module.abscrapers)'): return 'script.module.abscrapers', 'abscrapers'\r\n"
    "\t\treturn None, ''")
_ABS_UMB_OLD = (
    "\t\t\tif getSetting('external_provider.module', '') == '':\r\n"
    "\t\t\t\t#no external_provider_module\r\n"
    "\t\t\t\tcontrol.notification(message=control.lang(40447))\r\n"
    "\t\t\t\tself.sourceDict = internalSources()\r\n"
    "\t\t\t\tself.sourceDict.extend(cloudSources())\r\n"
    "\t\t\telse:\r\n"
    "\t\t\t\ttry:\r\n"
    "\t\t\t\t\tfrom sys import path\r\n"
    "\t\t\t\t\tpath.append(control.transPath('special://home/addons/%s/lib' % getSetting('external_provider.module', '')))\r\n"
    "\t\t\t\t\tfrom importlib import import_module\r\n"
    "\t\t\t\t\tfs_sources = getattr(import_module(getSetting('external_provider.name')), 'sources')\r\n")
_ABS_UMB_NEW = (
    "\t\t\t# -- AB Scrapers default external module (by ABUKARIM TOOLS) --\r\n"
    "\t\t\t_abk_mod, _abk_name = getSetting('external_provider.module', ''), getSetting('external_provider.name')\r\n"
    "\t\t\tif _abk_mod == '' and control.condVisibility('System.HasAddon(script.module.abscrapers)'): _abk_mod, _abk_name = 'script.module.abscrapers', 'abscrapers'\r\n"
    "\t\t\tif _abk_mod == '':\r\n"
    "\t\t\t\t#no external_provider_module\r\n"
    "\t\t\t\tcontrol.notification(message=control.lang(40447))\r\n"
    "\t\t\t\tself.sourceDict = internalSources()\r\n"
    "\t\t\t\tself.sourceDict.extend(cloudSources())\r\n"
    "\t\t\telse:\r\n"
    "\t\t\t\ttry:\r\n"
    "\t\t\t\t\tfrom sys import path\r\n"
    "\t\t\t\t\tpath.append(control.transPath('special://home/addons/%s/lib' % _abk_mod))\r\n"
    "\t\t\t\t\tfrom importlib import import_module\r\n"
    "\t\t\t\t\tfs_sources = getattr(import_module(_abk_name), 'sources')\r\n")

PATCHES += [
    {
        'addon_id': 'plugin.video.fenlight',
        'rel_path': os.path.join('resources', 'lib', 'modules', 'sources.py'),
        'toggle': 'abscrapers_support',
        'old': _ABS_FEN_DEFAULTS_OLD,
        'new': _ABS_FEN_DEFAULTS_NEW,
        'already_patched_check': '# -- AB Scrapers support (by ABUKARIM TOOLS) --',
        'fallback_pattern': (r"\t\t\tself\.provider_defaults = \[k\.split\('\.'\)\[1\] for k, v in "
                             r"manual_function_import\('%s\.modules\.control' % self\.ext_name, "
                             r"'getProviderDefaults'\)\(\)\.items\(\) if v == 'true'\]"),
        'fallback_repl': lambda _m: _ABS_FEN_DEFAULTS_NEW,
        'description': 'Fenlight sources.py - external module without modules.control (AB Scrapers) no longer disables external scrapers',
    },
    {
        'addon_id': 'plugin.video.fenlight',
        'rel_path': os.path.join('resources', 'lib', 'modules', 'settings.py'),
        'toggle': 'abscrapers_support',
        'old': _ABS_FEN_INFO_OLD,
        'new': _ABS_FEN_INFO_NEW,
        'already_patched_check': '# -- AB Scrapers default external module (by ABUKARIM TOOLS) --',
        'description': 'Fenlight settings.py - use AB Scrapers when no external module is chosen',
    },
    {
        'addon_id': 'plugin.video.umbrella',
        'rel_path': os.path.join('resources', 'lib', 'modules', 'sources.py'),
        'toggle': 'abscrapers_support',
        'not_found_ok': True,
        'old': _ABS_UMB_OLD,
        'new': _ABS_UMB_NEW,
        'already_patched_check': '# -- AB Scrapers default external module (by ABUKARIM TOOLS) --',
        'description': 'Umbrella sources.py - use AB Scrapers when no external module is chosen',
    },
    # 4.6.29: AB Scrapers' AIOStreams player in TMDbHelper (the same file its
    # "Install TMDbHelper player" menu writes), only while AB Scrapers is
    # installed. Content-compared inject: rewritten only if it changes.
    {
        'addon_id': 'plugin.video.themoviedb.helper',
        'base': 'addon_data',
        'rel_path': os.path.join('players', 'abscrapers.select.json'),
        'toggle': 'abscrapers_support',
        'requires_addon': 'script.module.abscrapers',
        'inject_file': True,
        'not_found_ok': True,
        'old': '',
        'new': '',
        'inject_content': _ABSCRAPERS_PLAYER_JSON,
        'description': 'TMDbHelper players/abscrapers.select.json - AB Scrapers (AIOStreams) player',
    },
]


# ── AB Scrapers: FORCE as the external scraper (4.6.30, toggle 'abscrapers_force') ──
# abscrapers_support only falls back to AB Scrapers when no module was chosen.
# This toggle makes Red Light, Fen Light and Umbrella use AB Scrapers ALWAYS -
# whatever module is picked in their settings, and with their external
# scrapers switched on - while script.module.abscrapers is installed (checked
# at run time, so uninstalling AB Scrapers just gives the add-on back its own
# choice). Every insert is ONE line ending in the marker below, so switching
# the toggle off strips them again (revert_regex) and the add-on is stock.
#   Fen Light / Red Light (same code base, regexes don't depend on the
#   fenlight./redlight. setting prefix):
#     settings.py external_scraper_info()   -> ('script.module.abscrapers', 'abscrapers')
#     settings.py active_internal_scrapers() -> 'external' always active
#     sources.py  import of <name>.sources_<name>: AB Scrapers has no such
#                 package, so a failed import now leaves ext_sources None and
#                 Fen Light takes its legacy path: abscrapers.sources(['torrents'])
#     kodi_utils.py external_scraper_settings() -> opens AB Scrapers' settings
#   Umbrella: control.setting() answers external_provider.module / .name and
#     provider.external.enabled itself, which covers every caller (sources.py,
#     client.py cfscrape fallback).
_ABS_FORCE_MARK = '# ABK: force AB Scrapers'
_ABS_HAS = "__import__('xbmc').getCondVisibility('System.HasAddon(script.module.abscrapers)')"
_ABS_FORCE_LINE_RE = r'[ \t]*[^\r\n]*# ABK: force AB Scrapers \(%s\)[ \t]*\r?\n'


def _abs_force_entry(addon_id, rel, tag, pattern, repl, desc, revert=None):
    return {
        'addon_id': addon_id,
        'rel_path': rel,
        'toggle': 'abscrapers_force',
        'requires_addon': 'script.module.abscrapers',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '%s (%s)' % (_ABS_FORCE_MARK, tag),
        'fallback_pattern': pattern,
        'fallback_repl': repl,
        'revert_regex': revert or [(_ABS_FORCE_LINE_RE % re.escape(tag), '')],
        'description': desc,
    }


def _abs_force_fen_family(aid, label):
    _settings = os.path.join('resources', 'lib', 'modules', 'settings.py')
    _sources = os.path.join('resources', 'lib', 'modules', 'sources.py')
    _kutils = os.path.join('resources', 'lib', 'modules', 'kodi_utils.py')
    return [
        _abs_force_entry(
            aid, _settings, 'module',
            r'(def external_scraper_info\(\):[ \t]*(\r?\n))',
            lambda m: (m.group(1) + "\tif %s: return 'script.module.abscrapers', 'abscrapers'  %s (module)%s"
                       % (_ABS_HAS, _ABS_FORCE_MARK, m.group(2))),
            '%s settings.py - external scraper module is always AB Scrapers' % label),
        _abs_force_entry(
            aid, _settings, 'external on',
            r'(def active_internal_scrapers\(\):(?:(?!\ndef )[\s\S])*?(\r?\n))(\treturn active\b)',
            lambda m: (m.group(1) + "\tif 'external' not in active and %s: active.append('external')  %s (external on)%s"
                       % (_ABS_HAS, _ABS_FORCE_MARK, m.group(2)) + m.group(3)),
            '%s settings.py - external scrapers always on (AB Scrapers)' % label),
        _abs_force_entry(
            aid, _sources, 'import',
            (r"([ \t]+)(self\.ext_sources = manual_module_import\('%s\.sources_%s' % "
             r"\(self\.ext_name, self\.ext_name\)\))[ \t]*(\r?\n)"),
            lambda m: ('%stry: %s  %s (import)%s%sexcept Exception: self.ext_sources = None  %s (import)%s'
                       % (m.group(1), m.group(2), _ABS_FORCE_MARK, m.group(3),
                          m.group(1), _ABS_FORCE_MARK, m.group(3))),
            '%s sources.py - AB Scrapers has no sources_<name> package: use the legacy sources() path' % label,
            revert=[(r'([ \t]+)try: (self\.ext_sources = [^\r\n]*?)  # ABK: force AB Scrapers \(import\)(\r?\n)'
                     r'[ \t]+except Exception: self\.ext_sources = None  # ABK: force AB Scrapers \(import\)\r?\n',
                     r'\1\2\3')]),
        _abs_force_entry(
            aid, _kutils, 'settings',
            r"(([ \t]+)external = get_property\('\w+\.external_scraper\.module'\)[ \t]*(\r?\n))",
            lambda m: (m.group(1) + "%sif %s: external = 'script.module.abscrapers'  %s (settings)%s"
                       % (m.group(2), _ABS_HAS, _ABS_FORCE_MARK, m.group(3))),
            '%s kodi_utils.py - "External Scraper Settings" opens AB Scrapers' % label),
    ]


PATCHES += _abs_force_fen_family('plugin.video.fenlight', 'Fen Light')
PATCHES += _abs_force_fen_family('plugin.video.redlight', 'Red Light')
PATCHES += [
    _abs_force_entry(
        'plugin.video.umbrella', os.path.join('resources', 'lib', 'modules', 'control.py'), 'umbrella',
        r'(def setting\(id, fallback=None\):[ \t]*(\r?\n))',
        lambda m: (m.group(1) + "\tif id in ('external_provider.module', 'external_provider.name', "
                   "'provider.external.enabled') and %s: return {'external_provider.module': "
                   "'script.module.abscrapers', 'external_provider.name': 'abscrapers', "
                   "'provider.external.enabled': 'true'}[id]  %s (umbrella)%s"
                   % (_ABS_HAS, _ABS_FORCE_MARK, m.group(2))),
        'Umbrella control.py - external provider is always AB Scrapers (and switched on)'),
]


# ── DexHub: Plugin Entry Fix (3.4.26, toggle 'dexhub_entry') ──
# Kodi 22 beta1 runs DexHub's xbmc.ui.screensaver library (screensaver.py)
# for plugin:// calls - kodi.log 2026-10-24: every Home widget / menu call
# (continue, nextup, emby_menu, silo_menu, providers) logged "Kodi ran the
# screensaver entry ... handed to default.py" and the invokers then sat in
# "waiting on thread". DexHub's own redirect hides the crash but not the
# misroute. Commenting the screensaver extension out of addon.xml leaves
# pluginsource as DexHub's only script entry, so Kodi has nothing else to
# pick. Cost: Dex Hub is no longer offered as a screensaver. Kodi reads
# addon.xml on UpdateLocalAddons, fired after the write ('rescan_addons').
# Toggle off -> revert_when_off restores the stock line.
_DEXHUB_SS_STOCK = '<extension point="xbmc.ui.screensaver" library="screensaver.py" />'
_DEXHUB_SS_OFF = ('<!-- ABK dexhub-ss-off: <extension point="xbmc.ui.screensaver" '
                  'library="screensaver.py" /> -->')

PATCHES += [
    {
        'addon_id': 'plugin.video.dexhub',
        'rel_path': 'addon.xml',
        # 4.12.84: always on - no longer listed in "choose what to patch"
        'old': _DEXHUB_SS_STOCK,
        'new': _DEXHUB_SS_OFF,
        'already_patched_check': 'ABK dexhub-ss-off',
        'fallback_pattern': r'<extension\s+point=["\']xbmc\.ui\.screensaver["\'][^>]*?/>',
        'fallback_repl': lambda _m: '<!-- ABK dexhub-ss-off: ' + _m.group(0) + ' -->',
        'revert_when_off': (_DEXHUB_SS_OFF, _DEXHUB_SS_STOCK),
        'rescan_addons': True,
        'not_found_ok': True,
        'description': 'DexHub addon.xml - screensaver extension off (Kodi 22 ran screensaver.py for plugin:// calls)',
    },
]


# ── DexHub: $EXP[dhs_legacy] outside skin.dexhub (4.12.87, always on) ──
# The Dex Hub interface on other skins (dexhub_browse*.xml in Default / AF2 /
# AF3) uses $EXP[dhs_legacy] in 16 focus animations per file, but that
# expression lives in skin.dexhub's includes only: elsewhere it is empty, so
# Kodi logs "Misplaced ]" / "Missing operand" for every row and the cards'
# focus zoom never runs (kodi.log 2026-11-30 18:01:35, CoreELEC + AF3). Its
# main term is put in its place - the "legacy" layout of the Dex Hub
# interface (home_preferences.py: homeui_layout_mode -> dhs.home.layout).
_DHS_LEGACY = '[String.IsEqual(Window(Home).Property(dhs.home.layout),legacy)]'

PATCHES += [
    {
        'addon_id': 'plugin.video.dexhub',
        'rel_path': os.path.join('resources', 'skins', _skin, '1080i', _xml),
        'old': '',
        'new': _DHS_LEGACY,
        'already_patched_check': _DHS_LEGACY,
        'fallback_pattern': re.escape('$EXP[dhs_legacy]'),
        'fallback_repl': lambda _m: _DHS_LEGACY,
        'count': 0,
        'not_found_ok': True,
        'description': 'DexHub %s/%s - $EXP[dhs_legacy] (skin.dexhub only) -> its layout condition' % (_skin, _xml),
    }
    for _skin in ('Default', 'skin.arctic.fuse.2', 'skin.arctic.fuse.3')
    for _xml in ('dexhub_browse.xml', 'dexhub_browse_l.xml', 'dexhub_browse_xl.xml')
]


# ── DexHub: Without Skin (4.12.49, toggle 'dexhub_noskin') ──
# Dex Hub 5.10.6xx opens its add-on icon as a "temporary skin session":
# temporary_skin.enter() switches Kodi to skin.dexhub (installing it from
# DexWorld first when missing, v5.10.610) and switches back on exit. Its
# initialize_defaults() also forces temporary_skin_on_launch=true once.
# Wanted: Dex Hub installed and used inside the skin in use (AF3 ...), never
# installing or switching to skin.dexhub. Four entries:
#   1. enter() returns False at once -> the normal launch runs: Dex Hub's own
#      Home UI window (resources/skins/Default) over the current skin.
#   2. initialize_defaults() writes 'false' instead of 'true'.
#   3. settings.xml default false, 4. a saved userdata 'true' -> 'false',
#      so Dex Hub's own option shows Off (it no longer does anything).
# The skin_use button / "Use Dex Hub skin" stay: a switch the user asks for.
# Toggle off -> 1-3 are reverted (the saved value stays false).
_DEXHUB_NOSKIN = 'ABK dexhub-noskin'
_DEXHUB_ENTER_STOCK = ('def enter(handle=-1, params=None):\n'
                       '    """Handle a foreground root launch only. False leaves normal launch alone."""\n')
_DEXHUB_ENTER_LINE = ('    return False  # %s (AB Tools): Dex Hub opens in the skin in use, '
                      'skin.dexhub is never installed or switched to\n' % _DEXHUB_NOSKIN)
_DEXHUB_INIT_STOCK = "addon.setSetting('temporary_skin_on_launch','true')"
_DEXHUB_INIT_OFF = "addon.setSetting('temporary_skin_on_launch','false')  # %s-init" % _DEXHUB_NOSKIN
_DEXHUB_SET_STOCK = '<setting id="temporary_skin_on_launch" type="bool" label="33903" default="true" />'
_DEXHUB_SET_OFF = ('<setting id="temporary_skin_on_launch" type="bool" label="33903" default="false" />'
                   '<!-- %s-default -->' % _DEXHUB_NOSKIN)

PATCHES += [
    {
        'addon_id': 'plugin.video.dexhub',
        'rel_path': os.path.join('resources', 'lib', 'temporary_skin.py'),
        'toggle': 'dexhub_noskin',
        'old': _DEXHUB_ENTER_STOCK,
        'new': _DEXHUB_ENTER_STOCK + _DEXHUB_ENTER_LINE,
        'already_patched_check': '# %s (AB Tools)' % _DEXHUB_NOSKIN,
        # docstring reworded upstream: insert after the def line (+ a one-line docstring)
        'fallback_pattern': (r'(def enter\(handle=-?\d*,\s*params=None\):[ \t]*\r?\n'
                             r'(?:[ \t]*(?:"""|\'\'\')[^\r\n]*(?:"""|\'\'\')[ \t]*\r?\n)?)'),
        'fallback_repl': lambda m: m.group(1) + _DEXHUB_ENTER_LINE,
        'revert_regex': [(r'[ \t]*return False  # ABK dexhub-noskin \(AB Tools\)[^\n]*\n', '')],
        'not_found_ok': True,
        'description': 'DexHub temporary_skin.py - no skin.dexhub session on launch (opens in the skin in use)',
    },
    {
        'addon_id': 'plugin.video.dexhub',
        'rel_path': os.path.join('resources', 'lib', 'temporary_skin.py'),
        'toggle': 'dexhub_noskin',
        'old': _DEXHUB_INIT_STOCK,
        'new': _DEXHUB_INIT_OFF,
        'already_patched_check': '# %s-init' % _DEXHUB_NOSKIN,
        'revert_when_off': (_DEXHUB_INIT_OFF, _DEXHUB_INIT_STOCK),
        'not_found_ok': True,
        'description': 'DexHub temporary_skin.py - one-time defaults keep "open in Dex Hub skin" off',
    },
    {
        'addon_id': 'plugin.video.dexhub',
        'rel_path': os.path.join('resources', 'settings.xml'),
        'toggle': 'dexhub_noskin',
        'old': _DEXHUB_SET_STOCK,
        'new': _DEXHUB_SET_OFF,
        'already_patched_check': '<!-- %s-default -->' % _DEXHUB_NOSKIN,
        'fallback_pattern': r'(<setting id="temporary_skin_on_launch"[^>]*?default=")true("[^>]*/>)',
        'fallback_repl': r'\g<1>false\g<2><!-- ABK dexhub-noskin-default -->',
        'revert_when_off': (_DEXHUB_SET_OFF, _DEXHUB_SET_STOCK),
        'not_found_ok': True,
        'description': 'DexHub settings.xml - "open in Dex Hub skin" default off',
    },
    {
        'addon_id': 'plugin.video.dexhub',
        'base': 'addon_data',
        'rel_path': 'settings.xml',
        'toggle': 'dexhub_noskin',
        'old': '',
        'new': '',
        'already_patched_check': '<setting id="temporary_skin_on_launch">false</setting>',
        'fallback_pattern': (r'<setting id="temporary_skin_on_launch"(?: default="true")?\s*'
                             r'(?:/>|>[^<]*</setting>)'),
        'fallback_repl': '<setting id="temporary_skin_on_launch">false</setting>',
        'not_found_ok': True,
        'description': 'DexHub userdata settings.xml - temporary_skin_on_launch = false',
    },
]


def _restart_note(patch):
    """4.12.34: a file Kodi only reads at start-up (an add-on's strings.po)
    was written - tell the user a Kodi restart is needed. Only on a real
    write: a settled box (byte-equal file) never gets here."""
    try:
        from resources.lib.i18n import T
        msg = T(patch['restart_note'])
        xbmc.log('[AbukarimTools] %s: %s' % (patch['addon_id'], msg), xbmc.LOGINFO)
        icon = xbmcvfs.translatePath('special://home/addons/%s/icon.png' % patch['addon_id'])
        xbmcgui.Dialog().notification('TMDbHelper' if 'themoviedb' in patch['addon_id'] else patch['addon_id'],
                                      msg, icon if os.path.isfile(icon) else xbmcgui.NOTIFICATION_INFO, 10000)
    except Exception as e:
        xbmc.log('[AbukarimTools] restart note failed: %s' % e, xbmc.LOGWARNING)


def _restart_addon(addon_id):
    """Disable + re-enable an add-on so a patched xbmc.service reloads now."""
    import json as _json
    for flag in (False, True):
        try:
            xbmc.executeJSONRPC(_json.dumps({'jsonrpc': '2.0', 'id': 1,
                                             'method': 'Addons.SetAddonEnabled',
                                             'params': {'addonid': addon_id, 'enabled': flag}}))
        except Exception:
            pass
        xbmc.sleep(500)

# ---------------------------------------------------------------------------
def _log(msg, level=None):
    xbmc.log('[AbukarimTools Patcher] %s' % msg,
             xbmc.LOGINFO if level is None else level)


def _trace(msg):
    xbmc.log('[AbukarimTools Trace] %s' % msg, xbmc.LOGDEBUG)


def _read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def _write(path, content):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


def _audit_sentinels():
    """Warn about entries whose already_patched_check can never match their own output.

    A sentinel that is not a substring of what the entry writes means the patch can
    never recognise its own work: every sweep retries it, fails to find 'old' (it was
    already replaced), and reports a failure forever. That is exactly what the RedLight
    busy-player entry did once RedLight joined the automatic sweeps. Cheap enough to run
    on every pass, and it turns a silent permanent failure into one obvious log line.
    """
    for patch in PATCHES:
        sentinel = patch.get('already_patched_check')
        if not sentinel:
            continue
        written = patch.get('new') or ''
        if not written and isinstance(patch.get('fallback_repl'), str):
            written = patch['fallback_repl']
        if written and sentinel not in written:
            _log('SENTINEL BUG: %s - already_patched_check is not a substring of what '
                 'this entry writes, so it will re-run and fail on every sweep.'
                 % patch['rel_path'], xbmc.LOGWARNING)



# ── AF3: Lucent Player (4.7.25) ──
# djdirty60's Lucent player (github.com/djdirty60/Lucent, GPL-2.0-or-later),
# ported to AF3: the OSD, seek bar / "YOU'RE WATCHING" pause card, buffering
# spinner and the Statistics window (Overview / Video / Audio) that replaces
# the PPI. Everything lives in our own files (Includes_ABK_LucentPlayer.xml,
# ABK_LucentPlayerInfo.xml, media/abk_lp/); the AF3 edits below only add
# includes and wrap AF3's own controls in a group, all gated on
# Skin.HasSetting(abk.lucentplayer) and !Pvr.IsPlayingTV, so with the bool off
# AF3 is unchanged and live TV always keeps AF3's own OSD. Always-on install;
# af3_lucentplayer_toggle flips the bool and reloads the skin.
# Regenerate the skin files with tools/lucent_player/port.py.
_LP_MEDIA = (
    'buttons/audio_fo.png',
    'buttons/audio_nf.png',
    'buttons/bookmark_fo.png',
    'buttons/bookmark_nf.png',
    'buttons/forward_fo.png',
    'buttons/forward_nf.png',
    'buttons/info_fo.png',
    'buttons/info_nf.png',
    'buttons/next_fo.png',
    'buttons/next_nf.png',
    'buttons/pause_fo.png',
    'buttons/pause_nf.png',
    'buttons/play_fo.png',
    'buttons/play_nf.png',
    'buttons/prev_fo.png',
    'buttons/prev_nf.png',
    'buttons/rewind_fo.png',
    'buttons/rewind_nf.png',
    'buttons/search_fo.png',
    'buttons/search_nf.png',
    'buttons/sleep_fo.png',
    'buttons/sleep_nf.png',
    'buttons/stats_fo.png',
    'buttons/stats_nf.png',
    'buttons/stop_fo.png',
    'buttons/stop_nf.png',
    'buttons/subtitles_fo.png',
    'buttons/subtitles_nf.png',
    'buttons/videosettings_fo.png',
    'buttons/videosettings_nf.png',
    'flags/1.0.png',
    'flags/1080P.png',
    'flags/2.0.png',
    'flags/4K.png',
    'flags/5.1.png',
    'flags/6.1.png',
    'flags/7.1.png',
    'flags/720P.png',
    'flags/8K.png',
    'flags/AAC.png',
    'flags/ATMOS.png',
    'flags/AV1.png',
    'flags/AVC.png',
    'flags/DD+.png',
    'flags/DD.png',
    'flags/DTS-HDHR.png',
    'flags/DTS-HDMA.png',
    'flags/DTS-X.png',
    'flags/DTS.png',
    'flags/DV.png',
    'flags/DV2.png',
    'flags/FLAC.png',
    'flags/HDR10+.png',
    'flags/HDR10.png',
    'flags/HEVC.png',
    'flags/HLG.png',
    'flags/MP3.png',
    'flags/OPUS.png',
    'flags/PCM.png',
    'flags/SD.png',
    'flags/TRUEHD.png',
    'flags/VP9.png',
    'flags/8-BIT.png',          # 4.9.9
    'flags/10-BIT.png',          # 4.9.9
    'flags/12-BIT.png',          # 4.9.9
    'flags/MKV.png',          # 4.9.9
    'flags/MP4.png',          # 4.9.9
    'flags/TS.png',          # 4.9.9
    'flags/AVI.png',          # 4.9.9
    'flags/MULTI.png',          # 4.9.9
    'mask_circle.png',
    'osd_grad_bottom.png',
    'osd_grad_left.png',
    'osd_grad_top.png',
    'panel.png',
    'panel_edge.png',
    'panel_shadow.png',
    'pill6.png',
    'pill64.png',
    'pinfo/badge_dv.png',
    'pinfo/bar7.png',
    'pinfo/dot.png',
    'pinfo/dvbar.png',
    'pinfo/gamut_2020.png',
    'pinfo/gamut_709.png',
    'pinfo/hero_teal.png',
    'pinfo/ic_aud.png',
    'pinfo/ic_net.png',
    'pinfo/ic_src.png',
    'pinfo/ic_sub.png',
    'pinfo/ic_sys.png',
    'pinfo/ic_vid.png',
    'pinfo/meter_cap.png',
    'pinfo/meter_fill.png',
    'pinfo/meter_track.png',
    'pinfo/res_1080.png',
    'pinfo/res_4k.png',
    'pinfo/res_sd.png',
    'pinfo/resviz.png',
    'pinfo/room.png',
    'pinfo/rr10.png',
    'pinfo/rr12.png',
    'pinfo/rr16.png',
    'pinfo/rr16_edge.png',
    'pinfo/rr22.png',
    'pinfo/rr28.png',
    'pinfo/rr28_edge.png',
    'pinfo/rr6.png',
    'pinfo/rr8.png',
    'rr20_glow.png',
    'slider_track26.png',
    'spinner.png',
    'svc/pill36.png',
    'svc/rr14.png',
    'white.png',
    'flags/ISO.png',
    'flags/REMUX.png',
    'flags/BLURAY.png',
    'flags/WEB.png',
    'flags/HDTV.png',
    'flags/PDTV.png',
    'flags/HD-RIP.png',
    'flags/DVDRIP.png',
    'flags/CAM.png',
    'flags/SCR.png',
    'flags/HC.png',
    'flags/IMAX.png',
)
_LP_FONTS = '\n            <!-- ABK Lucent Player fonts -->\n            <font><name>abk_lp_font10</name><filename>$PARAM[font_regular]</filename><size>22</size></font>\n            <font><name>abk_lp_font12</name><filename>$PARAM[font_regular]</filename><size>25</size></font>\n            <font><name>abk_lp_font12_bold</name><filename>$PARAM[font_bold]</filename><size>25</size></font>\n            <font><name>abk_lp_font13</name><filename>$PARAM[font_regular]</filename><size>28</size></font>\n            <font><name>abk_lp_font13_bold</name><filename>$PARAM[font_bold]</filename><size>28</size></font>\n            <font><name>abk_lp_font45</name><filename>$PARAM[font_bold]</filename><size>48</size></font>\n            <font><name>abk_lp_font_body</name><filename>$PARAM[font_regular]</filename><size>26</size><linespacing>1.15</linespacing></font>\n            <font><name>abk_lp_font_caps</name><filename>$PARAM[font_bold]</filename><size>22</size></font>\n            <font><name>abk_lp_font_clock</name><filename>$PARAM[font_bold]</filename><size>30</size></font>\n            <font><name>abk_lp_font_label_bold</name><filename>$PARAM[font_bold]</filename><size>25</size></font>\n            <font><name>abk_lp_font_pi_11b</name><filename>$PARAM[font_bold]</filename><size>11</size></font>\n            <font><name>abk_lp_font_pi_13b</name><filename>$PARAM[font_bold]</filename><size>13</size></font>\n            <font><name>abk_lp_font_pi_14b</name><filename>$PARAM[font_bold]</filename><size>14</size></font>\n            <font><name>abk_lp_font_pi_15</name><filename>$PARAM[font_regular]</filename><size>15</size></font>\n            <font><name>abk_lp_font_pi_16b</name><filename>$PARAM[font_bold]</filename><size>16</size></font>\n            <font><name>abk_lp_font_pi_17</name><filename>$PARAM[font_regular]</filename><size>17</size></font>\n            <font><name>abk_lp_font_pi_18s</name><filename>$PARAM[font_bold]</filename><size>18</size></font>\n            <font><name>abk_lp_font_pi_20b</name><filename>$PARAM[font_bold]</filename><size>20</size></font>\n            <font><name>abk_lp_font_pi_21b</name><filename>$PARAM[font_bold]</filename><size>21</size></font>\n            <font><name>abk_lp_font_pi_34b</name><filename>$PARAM[font_bold]</filename><size>34</size></font>\n            <font><name>abk_lp_font_pi_arrow</name><filename>$PARAM[font_regular]</filename><size>26</size></font>\n            <font><name>abk_lp_font_pi_badge</name><filename>$PARAM[font_bold]</filename><size>15</size></font>\n            <font><name>abk_lp_font_pi_core</name><filename>$PARAM[font_regular]</filename><size>13</size></font>\n            <font><name>abk_lp_font_pi_hint</name><filename>$PARAM[font_regular]</filename><size>17</size></font>\n            <font><name>abk_lp_font_pi_kick</name><filename>$PARAM[font_bold]</filename><size>15</size></font>\n            <font><name>abk_lp_font_pi_m</name><filename>$PARAM[font_regular]</filename><size>18</size></font>\n            <font><name>abk_lp_font_pi_mb</name><filename>$PARAM[font_bold]</filename><size>18</size></font>\n            <font><name>abk_lp_font_pi_row</name><filename>$PARAM[font_regular]</filename><size>19</size></font>\n            <font><name>abk_lp_font_pi_rowb</name><filename>$PARAM[font_bold]</filename><size>19</size></font>\n            <font><name>abk_lp_font_pi_sub</name><filename>$PARAM[font_regular]</filename><size>16</size></font>\n            <font><name>abk_lp_font_pi_tab</name><filename>$PARAM[font_bold]</filename><size>19</size></font>\n            <font><name>abk_lp_font_pi_time</name><filename>$PARAM[font_regular]</filename><size>22</size></font>\n            <font><name>abk_lp_font_pi_title</name><filename>$PARAM[font_bold]</filename><size>30</size></font>\n'
_LP_PPI = '<!-- ABK_LP_PPI -->\n    <onload condition="Skin.HasSetting(abk.lucentplayer) + Player.HasVideo + !Pvr.IsPlayingTV">RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/lucent_playerinfo.py,open)</onload>\n    <onload condition="Skin.HasSetting(abk.lucentplayer) + Player.HasVideo + !Pvr.IsPlayingTV">Dialog.Close(playerprocessinfo,true)</onload>'

PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', _f),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent_player', _f),
        'description': 'AF3 Lucent Player - %s' % _f,
    } for _f in ('Includes_ABK_LucentPlayer.xml', 'ABK_LucentPlayerInfo.xml')
]
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lp', *_m.split('/')),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent_player', 'media', *_m.split('/')),
        'description': 'AF3 Lucent Player - texture %s' % _m,
    } for _m in _LP_MEDIA
]
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes.xml'),
        'not_found_ok': True,
        'old': '    <include file="Includes_OSD.xml" />',
        'new': '    <include file="Includes_OSD.xml" />\n    <include file="Includes_ABK_LucentPlayer.xml" />  <!-- ABUKARIM: Lucent Player -->',
        'already_patched_check': 'Includes_ABK_LucentPlayer.xml',
        'description': 'AF3 Lucent Player - register Includes_ABK_LucentPlayer.xml',
    },
    {
        # Lucent's sizes, the active fontset's own font files (Arabic-safe).
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Font.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'ABK Lucent Player fonts',
        'fallback_pattern': r'(<include name="Font_Default">[\s\S]*?<definition>)',
        'fallback_repl': r'\1' + _LP_FONTS,
        'description': 'AF3 Lucent Player - fonts (every fontset)',
    },
    # 4.7.26: AF3 keeps its own OSD buttons; only the Lucent OSD include is
    # added. The first two entries undo the 4.7.25 wrapper (that hid the AF3
    # buttons) on skins patched by 4.7.25.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<!-- ABK_LP_WRAP -->\n        <include condition="Skin.HasSetting(abk.lucentplayer)">ABK_LP_VideoOSD</include>\n        <control type="group">\n            <visible>!Skin.HasSetting(abk.lucentplayer) | Pvr.IsPlayingTV</visible>',
        'new': '<!-- ABK_LP_OSD2 -->\n        <include condition="Skin.HasSetting(abk.lucentplayer)">ABK_LP_VideoOSD</include>\n        <control type="group">',
        'already_patched_check': 'ABK_LP_OSD2',
        'description': 'AF3 Lucent Player - OSD: AF3 buttons back (4.7.25 skins)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<onload condition="Skin.HasSetting(abk.lucentplayer) + !Pvr.IsPlayingTV">SetFocus(7103)</onload>\n    ',
        'new': '',
        'already_patched_check': None,
        'description': 'AF3 Lucent Player - OSD: AF3 default focus back (4.7.25 skins)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '    <controls>',
        'new': '    <controls>\n        <!-- ABK_LP_OSD2 -->\n        <include condition="Skin.HasSetting(abk.lucentplayer)">ABK_LP_VideoOSD</include>',
        'already_patched_check': 'ABK_LP_VideoOSD',
        'description': 'AF3 Lucent Player - OSD',
    },
    # 4.12.20: AF3's button row a little lower with the Lucent Player on
    # (ABK_LP_OSDRowLower, a conditional slide), in the OSD and in the popups
    # that redraw the row, so it does not jump when one opens.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'count': 0,
        'already_patched_check': 'ABK_LP_OSDRowLower',
        'fallback_pattern': r'(<control type="grouplist" id="609[12]">\s*<centerbottom>80</centerbottom>)',
        'fallback_repl': r'\1\n                        <include>ABK_LP_OSDRowLower</include>',
        'description': 'AF3 Lucent Player - OSD button row a little lower',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'count': 0,
        'already_patched_check': 'ABK_LP_OSDRowLower',
        'fallback_pattern': r'(<height>120</height>\s*<(?:left|right)>-20</(?:left|right)>\s*<centerbottom>80</centerbottom>)',
        'fallback_repl': r'\1\n                <include>ABK_LP_OSDRowLower</include>',
        'description': 'AF3 Lucent Player - OSD popups: button row a little lower',
    },
    {
        # Statistics button (the Lucent PPI) in the AF3 OSD, before the PPI button.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_LP_STATS -->',
        'fallback_pattern': r'(\n[ \t]*<control type="button" id="6009">)',
        'fallback_repl': ('\n\t\t<!-- ABK_LP_STATS -->'
                          '\n\t\t<control type="button" id="6013">'
                          '\n\t\t\t<include>Defs_OSD_Button</include>'
                          '\n\t\t\t<visible>Skin.HasSetting(abk.lucentplayer)</visible>'
                          '\n\t\t\t<onclick>CancelAlarm(osd_timeout,true)</onclick>'
                          '\n\t\t\t<onclick>RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/lucent_playerinfo.py,open)</onclick>'
                          '\n\t\t</control>'
                          '\n\t\t<include content="OSD_Button_Icon_Overlay" condition="Skin.HasSetting(abk.lucentplayer)">'
                          '\n\t\t\t<param name="icon">abk_lp/af3/stats.png</param>'
                          '\n\t\t\t<param name="id">6013</param>'
                          '\n\t\t\t<param name="groupid">6113</param>'
                          '\n\t\t\t<param name="itemgap">osd_itemgap</param>'
                          '\n\t\t</include>\\1'),
        'description': 'AF3 Lucent Player - Statistics button in the AF3 OSD',
    },
    {
        # 4.7.27: the OSD pop-ups (audio, subtitles, info...) draw their own
        # copy of the button row; without a slot for the Statistics button the
        # focused button showed twice, one place apart.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '                <include content="OSD_CustomDialog_FakeButton" condition="![$PARAM[button_9]]">',
        'new': '                <!-- ABK_LP_STATS slot -->\n                <control type="button" id="6013">\n                    <width>80</width>\n                    <texturefocus />\n                    <texturenofocus />\n                    <font />\n                    <label />\n                    <visible>Skin.HasSetting(abk.lucentplayer)</visible>\n                    <onfocus>Close</onfocus>\n                    <onfocus>SetFocus(6013)</onfocus>\n                </control>\n                <include content="OSD_CustomDialog_FakeButton" condition="![$PARAM[button_9]]">',
        'already_patched_check': '<!-- ABK_LP_STATS slot -->',
        'description': 'AF3 Lucent Player - Statistics button slot in the OSD pop-ups',
    },

    # ── 4.7.42: AF3 Lucent Look - smaller OSD button circles ──
    # AF3's OSD buttons are 80 px circles (Defs_OSD_Button) with the icon
    # drawn on top by OSD_Button_Icon_Overlay (size 80, border 12 = 56 px
    # icon). With Lucent Look on (abk.lucent: translucent circles, white focus
    # circle) they are 64 px circles with a 44 px icon (border 10). The OSD
    # pop-ups' copies of the row (real and placeholder buttons) and the Lucent
    # Player Statistics slot follow, so the focused circle stays in place.
    # Include conditions: the Lucent Look switch already reloads the skin.
    # Lucent Look off = stock AF3 sizes.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Defaults.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_LUCENT_OSDBTN size -->',
        'fallback_pattern': (r'(<include name="Defs_OSD_Button">[^<]*(?:<param [^>]*>[^<]*</param>\s*)*<definition>\s*)'
                             r'<height>80</height>\s*<width>80</width>'),
        'fallback_repl': (r'\1<!-- ABK_LUCENT_OSDBTN size -->\n'
                          r'            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Size_Small</include>\n'
                          r'            <include condition="!Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Size_Stock</include>'),
        'description': 'AF3 Lucent Look - OSD buttons: smaller circles',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Defaults.xml'),
        'not_found_ok': True,
        'old': '    <include name="Defs_OSD_Button">',
        'new': ('    <!-- ABK_LUCENT_OSDBTN sizes -->\n'
                '    <include name="ABK_Lucent_OSDBtn_Size_Small">\n'
                '        <height>64</height>\n'
                '        <width>64</width>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSDBtn_Size_Stock">\n'
                '        <height>80</height>\n'
                '        <width>80</width>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSDBtn_Width_Small">\n'
                '        <width>64</width>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSDBtn_Width_Stock">\n'
                '        <width>80</width>\n'
                '    </include>\n'
                '    <include name="Defs_OSD_Button">'),
        'already_patched_check': '<!-- ABK_LUCENT_OSDBTN sizes -->',
        'description': 'AF3 Lucent Look - OSD buttons: size includes',
    },
    {   # the icon overlay: a wrapper picks 64/10 (Lucent Look) or the caller's / stock 80/12
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '    <include name="OSD_Button_Icon_Overlay">\n        <param name="size">80</param>\n        <param name="bordersize">12</param>',
        'new': ('    <!-- ABK_LUCENT_OSDBTN overlay -->\n'
                '    <include name="OSD_Button_Icon_Overlay">\n'
                '        <param name="size">80</param>\n'
                '        <param name="bordersize">12</param>\n'
                '        <param name="itemgap">40</param>\n'
                '        <param name="visible">true</param>\n'
                '        <param name="flipx">false</param>\n'
                '        <param name="icon_colordiffuse">panel_fg_70</param>\n'
                '        <param name="iconoffset_condition">false</param>\n'
                '        <param name="itemgap_mod">-</param>\n'
                '        <definition>\n'
                '            <include content="ABK_Lucent_OSD_Button_Icon_Overlay_Base" condition="Skin.HasSetting(abk.lucent)">\n'
                '                <param name="size">64</param>\n'
                '                <param name="bordersize">10</param>\n                <param name="icon">$PARAM[icon]</param>\n                <param name="id">$PARAM[id]</param>\n                <param name="groupid">$PARAM[groupid]</param>\n                <param name="itemgap">$PARAM[itemgap]</param>\n                <param name="visible">$PARAM[visible]</param>\n                <param name="flipx">$PARAM[flipx]</param>\n                <param name="icon_colordiffuse">$PARAM[icon_colordiffuse]</param>\n                <param name="iconoffset_condition">$PARAM[iconoffset_condition]</param>\n                <param name="itemgap_mod">$PARAM[itemgap_mod]</param>\n'
                '            </include>\n'
                '            <include content="ABK_Lucent_OSD_Button_Icon_Overlay_Base" condition="!Skin.HasSetting(abk.lucent)">\n'
                '                <param name="size">$PARAM[size]</param>\n'
                '                <param name="bordersize">$PARAM[bordersize]</param>\n                <param name="icon">$PARAM[icon]</param>\n                <param name="id">$PARAM[id]</param>\n                <param name="groupid">$PARAM[groupid]</param>\n                <param name="itemgap">$PARAM[itemgap]</param>\n                <param name="visible">$PARAM[visible]</param>\n                <param name="flipx">$PARAM[flipx]</param>\n                <param name="icon_colordiffuse">$PARAM[icon_colordiffuse]</param>\n                <param name="iconoffset_condition">$PARAM[iconoffset_condition]</param>\n                <param name="itemgap_mod">$PARAM[itemgap_mod]</param>\n'
                '            </include>\n'
                '        </definition>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSD_Button_Icon_Overlay_Base">\n'
                '        <param name="size">80</param>\n'
                '        <param name="bordersize">12</param>'),
        'already_patched_check': '<!-- ABK_LUCENT_OSDBTN overlay -->',
        'fallback_pattern': (r'[ \t]*<include name="OSD_Button_Icon_Overlay">\s*'
                             r'<param name="size">80</param>\s*<param name="bordersize">12</param>'),
        'fallback_repl': None,          # = 'new' (set below the list)
        'description': 'AF3 Lucent Look - OSD buttons: smaller icons',
    },
    {   # the OSD pop-ups' placeholder buttons keep the row spacing
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': ('    <include name="OSD_CustomDialog_FakeButton">\n'
                '        <control type="button" id="600$PARAM[id]">\n'
                '            <width>80</width>'),
        'new': ('    <include name="OSD_CustomDialog_FakeButton">\n'
                '        <control type="button" id="600$PARAM[id]">\n'
                '            <!-- ABK_LUCENT_OSDBTN fake -->\n'
                '            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Small</include>\n'
                '            <include condition="!Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Stock</include>'),
        'already_patched_check': '<!-- ABK_LUCENT_OSDBTN fake -->',
        # 4.12.66: AF3 3.5.12 gave the include params and a <definition>, kept by \1
        'fallback_pattern': (r'([ \t]*<include name="OSD_CustomDialog_FakeButton">'
                             r'(?:\s*<param name="\w+">[^<]*</param>)*(?:\s*<definition>)?'
                             r'\s*<control type="button" id="600\$PARAM\[id\]">)\s*<width>80</width>'),
        'fallback_repl': ('\\1\n'
                          '            <!-- ABK_LUCENT_OSDBTN fake -->\n'
                          '            <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Small</include>\n'
                          '            <include condition="!Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Stock</include>'),
        'description': 'AF3 Lucent Look - OSD pop-ups: placeholder buttons follow the size',
    },
    {   # the Lucent Player Statistics slot in the pop-ups follows too
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': ('<!-- ABK_LP_STATS slot -->\n'
                '                <control type="button" id="6013">\n'
                '                    <width>80</width>'),
        'new': ('<!-- ABK_LP_STATS slot -->\n'
                '                <control type="button" id="6013">\n'
                '                    <!-- ABK_LUCENT_OSDBTN stats -->\n'
                '                    <include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Small</include>\n'
                '                    <include condition="!Skin.HasSetting(abk.lucent)">ABK_Lucent_OSDBtn_Width_Stock</include>'),
        'already_patched_check': '<!-- ABK_LUCENT_OSDBTN stats -->',
        'description': 'AF3 Lucent Look - OSD pop-ups: Statistics slot follows the size',
    },
    # 4.8.4: AF3 OSD info - the landscape thumbnail slot takes no space when
    # the thumbnail is off. The bottom-aligned info list was already full with
    # it (about 230 px of nothing when OSD.DisableLandscapeOnInfo is set), so a
    # taller plot (Plot Text Size: Large) overflowed it and Kodi laid it out
    # from the top - the ratings row slid down over the codec pills.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABUKARIM: osd landscape slot -->',
        'fallback_pattern': (r'(<include name="OSD_Progress_Details_Extended">[\s\S]*?<include>OSD_Progress_Details_Grouplist_Def</include>'
                             r'\s*<control type="group">)(\s*)(<left>40</left>\s*<height>view_landscape_item_h</height>)'),
        'fallback_repl': r'\1\2<visible>$PARAM[landscape_visible]</visible>  <!-- ABUKARIM: osd landscape slot -->\2\3',
        'description': 'AF3 OSD info - no empty landscape slot (room for a 3-line plot)',
    },
    # 4.7.43: our own popup slots (DexSync / Cycler / Subtitle Look) follow
    # the size too - at 80 px they put the popup's focused circle 16 px off
    # per slot (doubled circle). One-time rewrite of the 4.6.x-4.7.42 text.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': _AF3_SUBTOOLS_POPUP_XML_V1,
        'new': _AF3_SUBTOOLS_POPUP_XML,
        'already_patched_check': None,
        'description': 'AF3 Lucent Look - subtitle buttons popup slots follow the size',
    },
    # ── 5.2.86: Hades PPI in the Glass Player ──
    # 6017 between Statistics (6013) and the player process info (6009): opens
    # script.hades.ppi.ce, installed by addon_portal.ensure_hades() on CoreELEC 22
    # only. It stands in for the subtitle sync button (6010): the first three
    # entries take that one out of a skin patched before 5.2.86.
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '                            <visible>' + _AF3_SYNC_VIS_OLD + '</visible>\n',
        'new': '                            <visible>' + _AF3_SYNC_VIS + '</visible>\n',
        'already_patched_check': None,
        'description': 'AF3 Glass Player - Hades PPI replaces the subtitle sync button',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '<include content="OSD_Button_Icon_Overlay" condition="' + _AF3_SYNC_VIS_OLD + '">',
        'new': '<include content="OSD_Button_Icon_Overlay" condition="' + _AF3_SYNC_VIS + '">',
        'already_patched_check': None,
        'description': 'AF3 Glass Player - Hades PPI replaces the subtitle sync icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': _AF3_SUBTOOLS_POPUP_XML_V2,
        'new': _AF3_SUBTOOLS_POPUP_XML,
        'already_patched_check': None,
        'description': 'AF3 Glass Player - no subtitle sync slot in the OSD pop-ups with Hades PPI',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_HADES -->',
        'fallback_pattern': r'(\n[ \t]*<control type="button" id="6009">)',
        'fallback_repl': ('\n\t\t<!-- ABK_HADES -->'
                          '\n\t\t<control type="button" id="6017">'
                          '\n\t\t\t<include>Defs_OSD_Button</include>'
                          '\n\t\t\t<visible>' + _AF3_HADES_VIS + '</visible>'
                          '\n\t\t\t<onclick>CancelAlarm(osd_timeout,true)</onclick>'
                          '\n\t\t\t<onclick>RunScript(script.hades.ppi.ce)</onclick>'
                          '\n\t\t\t<onclick>Close</onclick>'
                          '\n\t\t</control>'
                          '\n\t\t<include content="OSD_Button_Icon_Overlay" condition="' + _AF3_HADES_VIS + '">'
                          '\n\t\t\t<param name="icon">abk_lp/af3/hades.png</param>'
                          '\n\t\t\t<param name="id">6017</param>'
                          '\n\t\t\t<param name="groupid">6117</param>'
                          '\n\t\t\t<param name="itemgap">osd_itemgap</param>'
                          '\n\t\t</include>\\1'),
        'description': 'AF3 Glass Player - Hades PPI button in the AF3 OSD',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '                <include content="OSD_CustomDialog_FakeButton" condition="![$PARAM[button_9]]">',
        'new': ('                <!-- ABK_HADES slot -->\n'
                '                <control type="button" id="6017">\n'
                + _OSDBTN_SLOT_WIDTH +
                '                    <texturefocus />\n'
                '                    <texturenofocus />\n'
                '                    <font />\n'
                '                    <label />\n'
                '                    <visible>' + _AF3_HADES_VIS + '</visible>\n'
                '                    <onfocus>Close</onfocus>\n'
                '                    <onfocus>SetFocus(6017)</onfocus>\n'
                '                </control>\n'
                '                <include content="OSD_CustomDialog_FakeButton" condition="![$PARAM[button_9]]">'),
        'already_patched_check': '<!-- ABK_HADES slot -->',
        'description': 'AF3 Glass Player - Hades PPI button slot in the OSD pop-ups',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lp', 'af3', 'hades.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent_player', 'af3', 'hades.png'),
        'description': 'AF3 Glass Player - Hades PPI button icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': _AF3_SUBSTYLE_POPUP_XML_V1,
        'new': _AF3_SUBSTYLE_POPUP_XML,
        'already_patched_check': None,
        'description': 'AF3 Lucent Look - subtitle look popup slot follows the size',
    },
    {   # icon size / offset includes for hand-drawn button icons (Disc Menu)
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Defaults.xml'),
        'not_found_ok': True,
        'old': '    <include name="Defs_OSD_Button">',
        'new': ('    <!-- ABK_LUCENT_OSDBTN icon sizes -->\n'
                '    <include name="ABK_Lucent_OSDBtn_Icon_Small">\n'
                '        <bordersize>10</bordersize>\n'
                '        <height>64</height>\n'
                '        <width>64</width>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSDBtn_Icon_Stock">\n'
                '        <bordersize>12</bordersize>\n'
                '        <height>80</height>\n'
                '        <width>80</width>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSDBtn_IconLeft_Small">\n'
                '        <left>-64</left>\n'
                '    </include>\n'
                '    <include name="ABK_Lucent_OSDBtn_IconLeft_Stock">\n'
                '        <left>-80</left>\n'
                '    </include>\n'
                '    <include name="Defs_OSD_Button">'),
        'already_patched_check': '<!-- ABK_LUCENT_OSDBTN icon sizes -->',
        'description': 'AF3 Lucent Look - OSD buttons: icon size includes',
    },
    {
        # 4.7.29: AF3 furniture codec logos (home widgets, info, OSD) -> the
        # Lucent pills (ABK_LP_FlagsRow) while Lucent Player is on.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'ABK_LP_FlagsRow',
        'fallback_pattern': (r'(<param name="infolabel_audiochannels">ListItem\.AudioChannels</param>\n)([\s\S]*?)'
                             r'(            <control type="grouplist">\n                <visible>!String\.IsEmpty\(\$PARAM\[infolabel_videoresolution\]\) \+ \[\$PARAM\[visible\]\] \+ !Skin\.HasSetting\(Furniture\.DisableCodecLogos\))(</visible>)'),
        'fallback_repl': ('\\1'
                          '        <param name="infolabel_hdrtype">ListItem.HdrType</param>\n'
                          '        <param name="infolabel_filename">ListItem.FileName</param>\n'
                          '        <param name="infolabel_filenameandpath">ListItem.FileNameAndPath</param>\n'
                          '\\2'
                          '            <!-- ABUKARIM: Lucent Player pills -->\n'
                          '            <include content="ABK_LP_FlagsRow" condition="Skin.HasSetting(abk.lucentplayer)">\n'
                          '                <param name="il_videoresolution">$PARAM[infolabel_videoresolution]</param>\n'
                          '                <param name="il_hdrtype">$PARAM[infolabel_hdrtype]</param>\n'
                          '                <param name="il_videocodec">$PARAM[infolabel_videocodec]</param>\n'
                          '                <param name="il_audiocodec">$PARAM[infolabel_audiocodec]</param>\n'
                          '                <param name="il_audiochannels">$PARAM[infolabel_audiochannels]</param>\n'
                          '                <param name="il_filename">$PARAM[infolabel_filename]</param>\n'
                          '                <param name="il_filenameandpath">$PARAM[infolabel_filenameandpath]</param>\n'
                          '                <param name="visible">!String.IsEmpty($PARAM[infolabel_videoresolution]) + [$PARAM[visible]] + !Skin.HasSetting(Furniture.DisableCodecLogos)</param>\n'
                          '            </include>\n'
                          '\\3 + !Skin.HasSetting(abk.lucentplayer)\\4'),
        'description': 'AF3 Lucent Player - Lucent pills for the furniture codec logos',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '                    <param name="infolabel_audiochannels">VideoPlayer.AudioChannels</param>\n',
        'new': ('                    <param name="infolabel_audiochannels">VideoPlayer.AudioChannels</param>\n'
                '                    <param name="infolabel_hdrtype">VideoPlayer.HdrType</param>  <!-- ABK_LP -->\n'
                '                    <param name="infolabel_filename">Player.Filename</param>\n'
                '                    <param name="infolabel_filenameandpath">Player.FilenameAndPath</param>\n'),
        'already_patched_check': '<param name="infolabel_hdrtype">VideoPlayer.HdrType</param>  <!-- ABK_LP -->',
        'description': 'AF3 Lucent Player - furniture pills: OSD reads the playing video',
    },
    {
        # 4.7.30: pill size per place; smaller in the OSD pop-up panels
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'abk_lp_width',
        'fallback_pattern': (r'(<param name="infolabel_filenameandpath">ListItem\.FileNameAndPath</param>\n)([\s\S]*?'
                             r'<include content="ABK_LP_FlagsRow" condition="Skin\.HasSetting\(abk\.lucentplayer\)">\n)'),
        'fallback_repl': ('\\1'
                          '        <param name="abk_lp_width">132</param>\n'
                          '        <param name="abk_lp_height">51</param>\n'
                          '        <param name="abk_lp_itemgap">12</param>\n'
                          '\\2'
                          '                <param name="width">$PARAM[abk_lp_width]</param>\n'
                          '                <param name="height">$PARAM[abk_lp_height]</param>\n'
                          '                <param name="itemgap">$PARAM[abk_lp_itemgap]</param>\n'),
        'description': 'AF3 Lucent Player - furniture pills: size parameters',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': '                    <param name="infolabel_filenameandpath">Player.FilenameAndPath</param>\n',
        'new': ('                    <param name="infolabel_filenameandpath">Player.FilenameAndPath</param>\n'
                '                    <param name="abk_lp_width">80</param>\n'
                '                    <param name="abk_lp_height">31</param>\n'
                '                    <param name="abk_lp_itemgap">8</param>\n'),
        'already_patched_check': 'abk_lp_width',
        'description': 'AF3 Lucent Player - furniture pills: smaller in the OSD panels',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_lp', 'af3', 'stats.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'lucent_player', 'af3', 'stats.png'),
        'description': 'AF3 Lucent Player - Statistics button icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogSeekBar.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_LP_WRAP -->',
        'fallback_pattern': r'<controls>([\s\S]*)</controls>',
        'fallback_repl': ('<controls>\n        <!-- ABK_LP_WRAP -->\n'
                          '        <include condition="Skin.HasSetting(abk.lucentplayer)">ABK_LP_SeekBar</include>\n'
                          '        <control type="group">\n            <visible>!Skin.HasSetting(abk.lucentplayer) | Pvr.IsPlayingTV</visible>'
                          '\\1        </control>\n    </controls>'),
        'description': 'AF3 Lucent Player - seek bar and pause card',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoFullScreen.xml'),
        'not_found_ok': True,
        'old': '    <controls>',
        'new': '    <controls>\n        <include condition="Skin.HasSetting(abk.lucentplayer)">ABK_LP_FullScreen</include>  <!-- ABK_LP -->',
        'already_patched_check': '<!-- ABK_LP -->',
        'description': 'AF3 Lucent Player - buffering',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogFullScreenInfo.xml'),
        'not_found_ok': True,
        'old': '    <controls>',
        'new': '    <controls>\n        <include condition="Skin.HasSetting(abk.lucentplayer)">ABK_LP_FullScreenInfo</include>  <!-- ABK_LP -->',
        'already_patched_check': '<!-- ABK_LP -->',
        'description': 'AF3 Lucent Player - info card',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1152_OSD_VideoInfoOverlay.xml'),
        'not_found_ok': True,
        'old': '    <visible>$EXP[Exp_OSD_QuickInfo]</visible>',
        'new': '    <visible>$EXP[Exp_OSD_QuickInfo]</visible>\n    <visible>!Skin.HasSetting(abk.lucentplayer) | Pvr.IsPlayingTV</visible>  <!-- ABK_LP -->',
        'already_patched_check': '<!-- ABK_LP -->',
        'description': 'AF3 Lucent Player - hide the AF3 quick-info overlay',
    },
    {
        # PPI -> Lucent Statistics. The same block is in
        # resources/ppi_af3/skin_legacy/DialogPlayerProcessInfo.xml, so the
        # ppi_af3 whole-file replace and this entry never fight.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogPlayerProcessInfo.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_LP_PPI -->',
        'fallback_pattern': r'(<window[^>]*>)',
        'fallback_repl': r'\1\n    ' + _LP_PPI,
        'description': 'AF3 Lucent Player - PPI opens Lucent Statistics',
    },
    {
        # 4.7.32: Lucent 1.33.6 passthrough note above AF3's own volume bar
        # (include added by tools/lucent_player/af3_volume.py).
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogVolumeBar.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_LP_VOL -->',
        'fallback_pattern': r'(<controls>)',
        'fallback_repl': (r'\1\n        <include condition="Skin.HasSetting(abk.lucentplayer)">'
                          r'ABK_LP_VolumePassthrough</include>  <!-- ABK_LP_VOL -->'),
        'description': 'AF3 Lucent Player - passthrough note on the volume bar',
    },
    {
        # 4.7.35: the OSD always shows AF3's own expanded info (window 1153:
        # logo, format tags, stars / date / certificate / runtime / studio,
        # genre, plot, IMDb / RT / Trakt, ends at) while Lucent Player is on,
        # whatever AF3's "Expanded info on OSD" setting says. The Lucent title
        # block steps aside while 1153 is visible (af3_layout.py).
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1153_OSD_VideoInfoOverlayTop.xml'),
        'not_found_ok': True,
        'old': '[Window.IsVisible(videoosd) + Skin.HasSetting(OSD.DisplayInfoOnControls)]</visible>',
        'new': ('[Window.IsVisible(videoosd) + [Skin.HasSetting(OSD.DisplayInfoOnControls) | '
                '[Skin.HasSetting(abk.lucentplayer) + !Pvr.IsPlayingTV]]]</visible>  <!-- ABK_LP_1153 -->'),
        'already_patched_check': '<!-- ABK_LP_1153 -->',
        # 5.2.72: AF3 3.8.8 checks Window.IsActive(videoosd) here
        'fallback_pattern': r'\[Window\.(IsVisible|IsActive)\(videoosd\) \+ Skin\.HasSetting\(OSD\.DisplayInfoOnControls\)\]</visible>',
        'fallback_repl': (lambda m: '[Window.%s(videoosd) + [Skin.HasSetting(OSD.DisplayInfoOnControls) | '
                          '[Skin.HasSetting(abk.lucentplayer) + !Pvr.IsPlayingTV]]]</visible>  <!-- ABK_LP_1153 -->' % m.group(1)),
        'description': 'AF3 Lucent Player - OSD shows the AF3 expanded info',
    },
]

# 4.7.42: entries whose regex fallback writes the same text as 'new' (a
# function, so nothing in 'new' is read as a regex backreference)
for _p in PATCHES:
    if 'fallback_repl' in _p and _p['fallback_repl'] is None:
        _p['fallback_repl'] = (lambda _m, _t=_p['new']: _t)


def _apply_patch(patch):
    """
    Apply a single patch dict.
    Returns (success: bool, message: str)
    """
    # 3.2.7: "once" entries (remote) run a single time per box, then never
    # again - a whole-file replace must not keep reverting later edits.
    if patch.get('once'):
        from resources.lib import remote_patches
        if remote_patches.once_done(patch):
            return True, '[%s] Applied once already – skipping.' % patch['addon_id']
    # Resolve base dir: default is addons/, optionally addon_data/ for userdata targets.
    if patch.get('base') == 'addon_data':
        addon_path = os.path.join(ADDON_DATA, patch['addon_id'])
        # addon_data dir may not exist yet (addon never run); inject_file creates it.
        if not os.path.isdir(addon_path) and not patch.get('inject_file'):
            # Optional userdata target (e.g. a4kSubtitles never opened, so no
            # addon_data settings.xml yet): the addon default governs, so skip
            # cleanly instead of counting a failure.
            if patch.get('not_found_ok'):
                return True, '[%s] addon_data not present \u2013 skipping (optional).' % patch['addon_id']
            return False, '[%s] addon_data not found: %s' % (patch['addon_id'], addon_path)
    else:
        # Prefer Kodi's own registry: robust across platforms, portable installs,
        # and non-default addon directories (e.g. macOS test environments).
        addon_path = (_resolve_addon_dir(patch['addon_id'])
                      or os.path.join(ADDONS_DIR, patch['addon_id']))
        if not os.path.isdir(addon_path):
            # Optional target (e.g. a skin that may not be installed): skip
            # cleanly instead of counting a failure, so a toggle spanning two
            # addons doesn't report errors when only one is present.
            if patch.get('not_found_ok'):
                return True, '[%s] Addon not present – skipping (optional).' % patch['addon_id']
            return False, '[%s] Addon not found: %s' % (patch['addon_id'], addon_path)

    # requires_addon (4.6.29): the entry only makes sense next to another add-on
    # (a TMDbHelper player JSON for AB Scrapers): skip cleanly while it is missing.
    _need = patch.get('requires_addon')
    if _need and not (_resolve_addon_dir(_need) or os.path.isdir(os.path.join(ADDONS_DIR, _need))):
        return True, '[%s] %s not installed - skipping.' % (patch['addon_id'], _need)
    if _need and patch.get('base') == 'addon_data' and not (
            _resolve_addon_dir(patch['addon_id']) or os.path.isdir(os.path.join(ADDONS_DIR, patch['addon_id']))):
        return True, '[%s] not installed - skipping.' % patch['addon_id']

    # Lucent theme entries are whole-feature installs handled by their own module.
    if patch.get('lucent'):
        from resources.lib import lucent_sources
        return lucent_sources.apply(addon_path, patch['lucent'])

    # Version window (remote entries, optional on built-ins): a patch written
    # for 3.4.x must never touch 3.5.0.
    if patch.get('min_version') or patch.get('max_version'):
        from resources.lib import remote_patches
        ok_v, ver = remote_patches.version_ok(patch, addon_path)
        if not ok_v:
            return True, ('[%s] Version %s outside %s..%s – patch not applicable, '
                          'skipping.' % (patch['addon_id'], ver,
                                         patch.get('min_version') or '*',
                                         patch.get('max_version') or '*'))

    # skip_if_present: the upstream add-on has since shipped the feature this
    # patch used to inject, so the patch is obsolete on this build. When the
    # named file exists inside the add-on, treat the patch as already satisfied
    # and skip cleanly (not a failure) instead of hunting for a match string
    # that no longer exists. Example: Seren 3.4.25+ ships native Trakt QR auth
    # (resources/skins/Default/1080i/qr_auth_window.xml), replacing our
    # trakt.py injection entirely.
    for rel in (patch.get('skip_if_present') or ()):
        if os.path.isfile(os.path.join(addon_path, rel)):
            return True, ('[%s] Native support present (%s) – patch obsolete, '
                          'skipping.' % (patch['addon_id'], rel))

    # Resolve target: support a list of candidate paths (rel_path_alternates)
    # so a single entry can cover multiple upstream file layouts.  When a list
    # is given, use the first candidate whose file exists; when none exist,
    # fall back to the primary rel_path so the "not found" error still names
    # the primary location.
    candidates = list(patch.get('rel_path_alternates') or ())
    candidates.insert(0, patch['rel_path'])
    target = None
    for cand in candidates:
        c = os.path.join(addon_path, cand)
        if os.path.isfile(c):
            target = c
            break
    if target is None:
        target = os.path.join(addon_path, patch['rel_path'])
    # 3.2.6: structured JSON edits (remote patches.json "json_edit") - match
    # items by key instead of text, so formatting differences don't matter.
    if patch.get('json_edit'):
        from resources.lib import remote_patches
        return remote_patches.apply_json_edit(patch, target)
    # inject_file: ينشئ الملف مباشرة قبل أي فحص
    if patch.get('inject_file'):
        b64 = patch.get('inject_content_b64', '')
        # Binary payloads (e.g. PNG textures) must be written as raw bytes.
        # Source is either an inline base64 blob (inject_content_b64) or, for
        # large assets, a file shipped inside this add-on (inject_source, a path
        # relative to the add-on root) so patcher.py stays readable.
        if patch.get('binary'):
            src_rel = patch.get('inject_source')
            if src_rel and src_rel.replace('\\', '/').startswith('resources/icons_glass/'):
                try:                            # 5.2.16: skin-style icon set chosen
                    from resources.lib import glass_look
                    src_rel = glass_look.card_source(src_rel)
                except Exception:
                    pass
            if src_rel:
                src_abs = os.path.join(
                    xbmcvfs.translatePath('special://home/addons/'
                                          'plugin.program.abukarimtools/'),
                    src_rel)
                try:
                    with open(src_abs, 'rb') as _sf:
                        payload = _sf.read()
                except Exception as e:
                    return False, ('[%s] Source asset missing (%s): %s'
                                   % (patch['addon_id'], src_rel, e))
            else:
                payload = base64.b64decode(b64)
            # Idempotent replacement: if the target already holds exactly this
            # payload, skip (so the watchdog doesn't rewrite it every sweep).
            # 'replace' patches overwrite differing content; without 'replace'
            # an existing non-empty file is left as-is (create-only behaviour).
            if os.path.isfile(target):
                try:
                    with open(target, 'rb') as _cur:
                        current = _cur.read()
                except Exception:
                    current = None
                if current == payload:
                    return True, '[%s] Already present – skipping.' % patch['addon_id']
                if not patch.get('replace') and current:
                    return True, '[%s] Already present – skipping.' % patch['addon_id']
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, 'wb') as _bf:
                _bf.write(payload)
            if patch.get('restart_addon'):
                _restart_addon(patch['addon_id'])
            if patch.get('restart_note'):
                _restart_note(patch)
                return True, ('[%s] File injected OK: %s - restart Kodi to apply.'
                              % (patch['addon_id'], patch['description']))
            return True, '[%s] File injected OK: %s' % (patch['addon_id'], patch['description'])
        inject_content = base64.b64decode(b64).decode('utf-8') if b64 else patch.get('inject_content', '')
        # 4.7.5: a text file shipped inside this add-on (inject_source), like the binary branch.
        if not b64 and patch.get('inject_source'):
            src_abs = os.path.join(
                xbmcvfs.translatePath('special://home/addons/plugin.program.abukarimtools/'),
                patch['inject_source'])
            try:
                with open(src_abs, 'r', encoding='utf-8') as _sf:
                    inject_content = _sf.read()
            except Exception as e:
                return False, ('[%s] Source file missing (%s): %s'
                               % (patch['addon_id'], patch['inject_source'], e))
        already_check = patch.get('already_patched_check', '')
        if os.path.isfile(target) and already_check and already_check in _read(target):
            return True, '[%s] Already patched – skipping.' % patch['addon_id']
        # Sentinel-less injections (the player JSONs, trakt_auth_qr.xml) used to be
        # rewritten on EVERY pass, so each sweep reported "4 written" and the watchdog
        # popped "Patches re-applied after add-on update" every 30 minutes even though
        # nothing had changed. Compare the content instead: identical file, nothing to do.
        if os.path.isfile(target) and _read(target) == inject_content:
            return True, '[%s] Already patched – skipping.' % patch['addon_id']
        # 4.12.55: say WHAT changed the file since the last pass, so a file
        # rewritten on every boot (TMDbHelper players/direct.fenlight.select.json,
        # "1 written" each boot) shows who reverts it.
        if os.path.isfile(target):
            try:
                cur = _read(target)
                a, b = cur.splitlines(), inject_content.splitlines()
                i = next((n for n in range(max(len(a), len(b)))
                          if (a[n] if n < len(a) else None) != (b[n] if n < len(b) else None)), -1)
                _log('[%s] %s differs at line %d (mtime %s): have %r, want %r'
                     % (patch['addon_id'], os.path.basename(target), i + 1,
                        time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(target))),
                        (a[i] if 0 <= i < len(a) else '<eof>')[:160],
                        (b[i] if 0 <= i < len(b) else '<eof>')[:160]))
            except Exception:
                pass
        else:
            _log('[%s] %s missing - writing it' % (patch['addon_id'], os.path.basename(target)))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        _write(target, inject_content)
        return True, '[%s] File injected OK: %s' % (patch['addon_id'], patch['description'])

    if not os.path.isfile(target):
        # 4.7.14: an optional entry whose file is gone (upstream moved it, as
        # TMDbHelper 6.20 did with api/trakt/authenticator.py) is a skip, not a
        # failure on every sweep.
        if patch.get('not_found_ok'):
            return True, ('[%s] %s not in this version – patch not applicable, '
                          'skipping.' % (patch['addon_id'], patch['rel_path']))
        return False, '[%s] Target file not found: %s' % (patch['addon_id'], patch['rel_path'])

    # 4.8.51: 'remove_file' entries delete a file AB Tools itself put there
    # earlier and no longer ships (the 4.8.48 AF3 colour themes)
    if patch.get('remove_file'):
        try:
            os.remove(target)
            return True, '[%s] Patched OK: %s' % (patch['addon_id'], patch['description'])
        except Exception as e:
            return False, '[%s] cannot remove %s: %s' % (patch['addon_id'], patch['rel_path'], e)

    content = _read(target)

    # Check if already patched — use explicit sentinel if provided, else 'new' string
    already_check = patch.get('already_patched_check', patch['new'])
    if already_check is not None and already_check in content:
        return True, '[%s] Already patched – skipping.' % patch['addon_id']

    # target_sha256: the entry was written against specific upstream file(s).
    # Any other content means upstream changed it - stay out (not a failure).
    if patch.get('target_sha256'):
        from resources.lib import remote_patches
        if not remote_patches.sha_ok(patch, target):
            return True, ('[%s] %s changed upstream (sha256 mismatch) – patch '
                          'not applicable, skipping.' % (patch['addon_id'], patch['rel_path']))

    # obsolete_if_contains: upstream has since fixed this itself, so the file no
    # longer contains our 'old' anchor and never will. Unlike skip_if_present
    # (which keys on a file existing), this keys on a marker string inside the
    # target file — the fingerprint of the upstream fix. When present, the patch
    # is obsolete on this build: skip cleanly instead of reporting a permanent
    # "Patch string not found" failure on every sweep. Example: TMDbHelper
    # rewrote trakt_stats.py get_items() with its own recursive dict/int guard,
    # replacing our dict-guard comprehension patch entirely.
    obsolete_markers = patch.get('obsolete_if_contains')
    if obsolete_markers:
        if isinstance(obsolete_markers, str):
            obsolete_markers = (obsolete_markers,)
        if all(m in content for m in obsolete_markers):
            return True, ('[%s] Upstream fix present in %s – patch obsolete, '
                          'skipping.' % (patch['addon_id'], patch['rel_path']))

    # Exact match replacement (skip when old is empty, e.g. regex-only entries)
    if patch['old'] and patch['old'] in content:
        content = content.replace(patch['old'], patch['new'], 1)
        _write(target, content)
        return True, '[%s] Patched OK: %s' % (patch['addon_id'], patch['description'])

    # Exact match – CRLF normalised
    content_lf = content.replace('\r\n', '\n')
    old_lf = patch['old'].replace('\r\n', '\n')
    if old_lf and old_lf in content_lf:
        patched = content_lf.replace(old_lf, patch['new'].replace('\r\n', '\n'), 1)
        _write(target, patched)
        return True, '[%s] Patched OK (LF): %s' % (patch['addon_id'], patch['description'])

    # Fallback: regex replacement
    pattern = patch.get('fallback_pattern')
    repl    = patch.get('fallback_repl')
    if pattern and repl is not None:     # 4.8.51: '' = remove what matches
        _count = patch.get('count', 1)
        # No re.DOTALL by default (3.1.0.15): patterns that must cross lines
        # say so explicitly with [\s\S] / \n. DOTALL turned '.*' into a
        # multi-line wildcard, which is what made the TinyPPI fonts.py pattern
        # backtrack exponentially and freeze Kodi. An entry can still opt in
        # with 'regex_flags': re.DOTALL.
        new_content, n = re.subn(pattern, repl, content, count=_count,
                                 flags=patch.get('regex_flags', 0))
        if n:
            _write(target, new_content)
            return True, '[%s] Patched OK (regex): %s' % (patch['addon_id'], patch['description'])

    if patch.get('not_found_ok'):
        return True, '[%s] Already patched – skipping.' % patch['addon_id']

    return False, '[%s] Patch string not found in %s' % (patch['addon_id'], patch['rel_path'])


# 4.12.105: AF3 OSD panel background (Toggles > "AF3: OSD Panel Background",
# af3_osdpanel.py). Always-on and inert until the skin bools are set:
#  - abk.osdpanel     a see-through rounded box behind the audio / subtitle /
#                     video lists of the OSD (Custom_1146/1147/1148, all built
#                     from OSD_Stream_Row). The box is sized to the list: one
#                     image per row count (1-4, 5+ = the full 5-row list), and
#                     it moves with the list's own short-list slide.
#  - abk.osdspeedbg   the same box behind the playback speed ruler (1149) and
#                     the DialogSlider ruler (audio / subtitle offset).
#  - colours          Skin.String abk.osdpanel.colour / abk.osdspeed.colour
#                     (AARRGGBB, the opacity in the alpha byte).
# The Lucent Player flags row hides while a ruler is open (unless the skin
# bool abk.speedflags is set) - that is in Includes_ABK_LucentPlayer.xml.
_OSDPANEL_TEX = 'abk_osd/panel_round.png'
_OSDPANEL_ROWS = ''.join(
    '                <control type="image">\n'
    '                    <right>-72</right>\n'
    '                    <width>832</width>\n'
    '                    <top>100</top>\n'
    '                    <height>%d</height>\n'
    '                    <texture border="28" colordiffuse="$VAR[ABK_OSDPanel_Colour]">%s</texture>\n'
    '                    <visible>%s</visible>\n'
    '                </control>\n' % (100 + 80 * n, _OSDPANEL_TEX, cond)
    for n, cond in ((1, 'Integer.IsEqual(Container($PARAM[id]).NumItems,1)'),
                    (2, 'Integer.IsEqual(Container($PARAM[id]).NumItems,2)'),
                    (3, 'Integer.IsEqual(Container($PARAM[id]).NumItems,3)'),
                    (4, 'Integer.IsEqual(Container($PARAM[id]).NumItems,4)'),
                    (5, 'Integer.IsGreater(Container($PARAM[id]).NumItems,4)')))
_OSDPANEL_INCLUDES = (
    '    <!-- ABUKARIM: OSD panel background (AB Tools "AF3: OSD Panel Background") -->\n'
    '    <variable name="ABK_OSDPanel_Colour">\n'
    '        <value condition="!String.IsEmpty(Skin.String(abk.osdpanel.colour))">$INFO[Skin.String(abk.osdpanel.colour)]</value>\n'
    '        <value>99000000</value>\n'
    '    </variable>\n'
    '    <variable name="ABK_OSDSpeed_Colour">\n'
    '        <value condition="!String.IsEmpty(Skin.String(abk.osdspeed.colour))">$INFO[Skin.String(abk.osdspeed.colour)]</value>\n'
    '        <value>99000000</value>\n'
    '    </variable>\n'
    '    <!-- Behind an OSD_Stream_Row list: heading (top 120) + one 80px row per item + 20px margins,\n'
    '         sliding with the list (OSD_Stream_ListSlide) when it has fewer than five rows -->\n'
    '    <include name="ABK_OSD_StreamPanelBg">\n'
    '        <definition>\n'
    '            <control type="group">\n'
    '                <visible>Skin.HasSetting(abk.osdpanel)</visible>\n'
    '                <include content="OSD_Stream_ListSlide">\n'
    '                    <param name="id">$PARAM[id]</param>\n'
    '                </include>\n'
    + _OSDPANEL_ROWS +
    '            </control>\n'
    '        </definition>\n'
    '    </include>\n'
    '    <!-- Behind a DialogSlider ruler (DialogSlider_RulerGroup: 720 x 200, baseline at 140) -->\n'
    '    <include name="ABK_OSD_SpeedBg">\n'
    '        <control type="image">\n'
    '            <left>-60</left>\n'
    '            <right>-60</right>\n'
    '            <top>40</top>\n'
    '            <height>150</height>\n'
    '            <texture border="28" colordiffuse="$VAR[ABK_OSDSpeed_Colour]">' + _OSDPANEL_TEX + '</texture>\n'
    '            <visible>Skin.HasSetting(abk.osdspeedbg)</visible>\n'
    '        </control>\n'
    '    </include>\n'
    '\n')
_OSDPANEL_ROW_ANCHOR = ('            <control type="group">\n'
                        '                <include content="OSD_Stream_ListSlide">\n'
                        '                    <param name="id">$PARAM[id]</param>\n'
                        '                </include>\n'
                        '                <include content="DialogSettings_OSD_Heading">')
_OSDPANEL_ROW_ANCHOR_381 = ('            <control type="group">\n'
                            '                <include content="OSD_Stream_ListSlide">\n'
                            '                    <param name="id">$PARAM[id]</param>\n'
                            '                </include>\n'
                            '                <include content="OSD_Heading">')
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_osd', 'panel_round.png'),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'af3_osdpanel', 'panel_round.png'),
        'description': 'AF3 OSD panel background - texture',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '    <include name="ABK_OSD_DimLeft">',
        'new': _OSDPANEL_INCLUDES + '    <include name="ABK_OSD_DimLeft">',
        'already_patched_check': '<include name="ABK_OSD_StreamPanelBg">',
        'description': 'AF3 OSD panel background - includes',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': _OSDPANEL_ROW_ANCHOR,
        'new': ('            <include content="ABK_OSD_StreamPanelBg">  <!-- ABUKARIM: OSD panel background -->\n'
                '                <param name="id">$PARAM[id]</param>\n'
                '            </include>\n' + _OSDPANEL_ROW_ANCHOR),
        'already_patched_check': '<!-- ABUKARIM: OSD panel background -->',
        'description': 'AF3 OSD panel background - audio / subtitle / video lists',
    },
    {   # 5.2.28: AF3 3.8.1 (d882c45) renamed DialogSettings_OSD_Heading -> OSD_Heading
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_OSD.xml'),
        'not_found_ok': True,
        'old': _OSDPANEL_ROW_ANCHOR_381,
        'new': ('            <include content="ABK_OSD_StreamPanelBg">  <!-- ABUKARIM: OSD panel background -->\n'
                '                <param name="id">$PARAM[id]</param>\n'
                '            </include>\n' + _OSDPANEL_ROW_ANCHOR_381),
        'already_patched_check': '<!-- ABUKARIM: OSD panel background -->',
        'description': 'AF3 OSD panel background - audio / subtitle / video lists (3.8.1)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1149_OSD_PlaybackSpeed.xml'),
        'not_found_ok': True,
        'old': '            <include content="DialogSlider_RulerGroup">\n',
        'new': ('            <include content="DialogSlider_RulerGroup">\n'
                '                <include>ABK_OSD_SpeedBg</include>  <!-- ABUKARIM: speed bar background -->\n'),
        'already_patched_check': '<!-- ABUKARIM: speed bar background -->',
        'description': 'AF3 OSD panel background - playback speed ruler',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_DialogSlider.xml'),
        'not_found_ok': True,
        'old': '    <include name="DialogSlider_Ruler">\n        <include content="DialogSlider_RulerGroup">\n',
        'new': ('    <include name="DialogSlider_Ruler">\n        <include content="DialogSlider_RulerGroup">\n'
                '            <include>ABK_OSD_SpeedBg</include>  <!-- ABUKARIM: speed bar background -->\n'),
        'already_patched_check': '<!-- ABUKARIM: speed bar background -->',
        'description': 'AF3 OSD panel background - offset sliders ruler',
    },
]

# 4.12.109: the same box behind the OSD settings dialogs (audio / subtitle /
# video settings: DialogSettings over fullscreen video, DialogSettings_OSD -
# the box was only behind the stream lists, the user saw the film's plot
# through "Audio settings"), and the opacity of the round OSD buttons:
# Skin.String(abk.osdbutton.colour) (AARRGGBB, white), empty = the look's own
# (Lucent Look 15 % white, stock AF3 none). Both read live.
_OSDPANEL_EXTRA_INCLUDES = (
    '    <!-- ABUKARIM: OSD settings panel + button opacity (4.12.109) -->\n'
    '    <variable name="ABK_OSDButton_Colour">\n'
    '        <value condition="!String.IsEmpty(Skin.String(abk.osdbutton.colour))">$INFO[Skin.String(abk.osdbutton.colour)]</value>\n'
    '        <value condition="Skin.HasSetting(abk.lucent)">26FFFFFF</value>\n'
    '        <value>00FFFFFF</value>\n'
    '    </variable>\n'
    '    <include name="ABK_OSD_ButtonBack">\n'
    '        <texturenofocus colordiffuse="$VAR[ABK_OSDButton_Colour]">common/circle.png</texturenofocus>\n'
    '    </include>\n'
    '    <!-- Behind DialogSettings_OSD: heading (top 120) + five 80px rows (grouplist 5) + margins -->\n'
    '    <include name="ABK_OSD_SettingsPanelBg">\n'
    '        <control type="image">\n'
    '            <right>-72</right>\n'
    '            <width>832</width>\n'
    '            <top>100</top>\n'
    '            <height>500</height>\n'
    '            <texture border="28" colordiffuse="$VAR[ABK_OSDPanel_Colour]">' + _OSDPANEL_TEX + '</texture>\n'
    '            <visible>Skin.HasSetting(abk.osdpanel)</visible>\n'
    '        </control>\n'
    '    </include>\n'
    '\n')
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '    <include name="ABK_OSD_DimLeft">',
        'new': _OSDPANEL_EXTRA_INCLUDES + '    <include name="ABK_OSD_DimLeft">',
        'already_patched_check': '<include name="ABK_OSD_SettingsPanelBg">',
        'description': 'AF3 OSD panel background - settings panel / button opacity includes',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Dialog_DialogSettings.xml'),
        'not_found_ok': True,
        'old': ('            <include>DialogSettings_OSD_Heading</include>\n'
                '            <include>DialogSettings_OSD_List</include>'),
        'new': ('            <include>ABK_OSD_SettingsPanelBg</include>  <!-- ABUKARIM: OSD settings panel -->\n'
                '            <include>DialogSettings_OSD_Heading</include>\n'
                '            <include>DialogSettings_OSD_List</include>'),
        'already_patched_check': '<!-- ABUKARIM: OSD settings panel -->',
        # 5.2.28: AF3 3.8.1 (d882c45) dropped DialogSettings_OSD - the OSD settings
        # open as the standard dialog with its own background panel, so there is
        # nothing to put behind them there (not_found_ok: skipped)
        'description': 'AF3 OSD panel background - audio / subtitle / video settings',
    },
    {   # first texturenofocus wins: placed before the Lucent Look one
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Defaults.xml'),
        'not_found_ok': True,
        'old': ('<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSD_Button_Textures</include>'
                '  <!-- ABUKARIM: Lucent OSD buttons -->'),
        'new': ('<include>ABK_OSD_ButtonBack</include>  <!-- ABUKARIM: OSD button opacity -->\n            '
                '<include condition="Skin.HasSetting(abk.lucent)">ABK_Lucent_OSD_Button_Textures</include>'
                '  <!-- ABUKARIM: Lucent OSD buttons -->'),
        'already_patched_check': '<!-- ABUKARIM: OSD button opacity -->',
        'description': 'AF3 OSD buttons - opacity of the round button background',
    },
]

# ---------------------------------------------------------------------------
# Toggle groups
# ---------------------------------------------------------------------------
# Patches are grouped into a small number of user-facing TOGGLES. The user
# picks which toggles to apply from a checklist shown at the start of the
# "Apply Patches" run (the toggle step is a mandatory pre-step to patching —
# there is no separate menu item). Their choice is persisted to addon_data as a
# JSON list of DISABLED toggle ids (storing the disabled set means a toggle
# added in a future build defaults to ENABLED without the user re-ticking it).
#
# Each patch is mapped to a toggle by (addon_id, rel_path) in _TOGGLE_OF below.
# Patches NOT in that map have no toggle: they would be ALWAYS-ON fixes that
# apply on every run regardless of the checklist and are never shown as toggles.
# (Currently every patch belongs to a toggle, so there are none; the mechanism
# stays so a future always-on fix can be added just by omitting it from the map.)
#
# Every apply path — "Apply Patches" and the auto-patch watchdog — funnels
# through _select(), which drops patches whose toggle is disabled, so a toggle
# the user turned off stays off everywhere, including after an add-on update
# re-triggers the watchdog.

import json

# 4.12.16: Najd shows its subtitle status with the standard notification
# (DialogNotification). AF3 draws the toast header (Control 401 = the add-on
# name) in font_main_bold (28) - large for a status line over the video. For
# Najd's toasts only, the header comes from a smaller label (font_tiny_bold);
# every other notification is unchanged. The message line (402) stays as is.
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'not_found_ok': True,
        'old': '    <include name="Furniture_Busy_Main">\n',
        'new': ('    <!-- ABK_NAJD_TOAST: Najd notification header is drawn smaller in DialogNotification.xml -->\n'
                '    <variable name="ABK_NajdToast_Header">\n'
                '        <value condition="String.Contains(Control.GetLabel(401),نجد)"></value>\n'
                '        <value>$INFO[Control.GetLabel(401)]</value>\n'
                '    </variable>\n'
                '\n'
                '    <include name="Furniture_Busy_Main">\n'),
        'already_patched_check': 'ABK_NajdToast_Header',
        'description': 'AF3 notifications - Najd header variable',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogNotification.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_NAJD_TOAST -->',
        'fallback_pattern': (r'(\n([ \t]*)<include content="Furniture_Busy_Main">\n[\s\S]*?)'
                             r'<param name="mainlabel">\$INFO\[Control\.GetLabel\(401\)\]</param>'
                             r'([\s\S]*?\n\2</include>\n)'),
        'fallback_repl': ('\\1<param name="mainlabel">$VAR[ABK_NajdToast_Header]</param>\\3'
                          '\n\\2<!-- ABK_NAJD_TOAST -->\n'
                          '\\2<control type="label">\n'
                          '\\2    <visible>String.Contains(Control.GetLabel(401),نجد)</visible>\n'
                          '\\2    <right>100</right>\n'
                          '\\2    <height>40</height>\n'
                          '\\2    <centertop>25</centertop>\n'
                          '\\2    <font>font_tiny_bold</font>\n'
                          '\\2    <textcolor>main_fg_90</textcolor>\n'
                          '\\2    <shadowcolor>main_bg_30</shadowcolor>\n'
                          '\\2    <label>$INFO[Control.GetLabel(401)]</label>\n'
                          '\\2    <align>right</align>\n'
                          '\\2</control>\n'),
        'description': 'AF3 notifications - smaller header for Najd subtitle status',
    },
    # 4.12.42: AF3 lifts its notifications 70 / 80 px over its own seek bar
    # and OSD; the Lucent Player's time row sits higher, so a notification
    # (Najd's subtitle status) covered "-time left / duration". One more
    # 80 px while the Lucent seek bar is up (the OSD keeps AF3's own lift on
    # top of it).
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'not_found_ok': True,
        'old': '    <include name="Furniture_Reposition">\n',
        'new': '    <include name="Furniture_Reposition">\n' + '        <!-- ABK_LP_TOAST_LIFT -->\n        <animation effect="slide" start="0" end="0,-80" time="300" tween="sine" easing="inout" condition="Skin.HasSetting(abk.lucentplayer) + !Pvr.IsPlayingTV + Window.IsActive(DialogSeekBar.xml) + Window.IsActive(VideoFullScreen.xml) + ![Window.IsVisible(DialogSubtitles.xml) | Window.IsVisible(DialogSettings.xml) | Window.IsVisible(DialogSelect.xml) | Window.IsVisible(DialogPlayerProcessInfo.xml) | Window.IsVisible(FileBrowser.xml) | Window.IsVisible(DialogContextMenu.xml) | Window.IsVisible(DialogSlider.xml) | Window.IsVisible(1149) | Window.IsVisible(1193)]">Conditional</animation>\n',
        'already_patched_check': 'ABK_LP_TOAST_LIFT',
        'description': 'AF3 Lucent Player - notifications above the Lucent time row',
    },
]

# 4.8.67: NewPipe search / Trending / Live / Trailers came back empty with
# pagination off. routes._build_paged passes limit=None ("show all") and
# yt._video_results compares len(results) >= None -> TypeError, swallowed by
# _build_paged (debug-only log) -> 0 items although the scrape got hundreds.
PATCHES += [
    {
        'addon_id': 'plugin.video.newpipe',
        'rel_path': os.path.join('resources', 'lib', 'yt.py'),
        'not_found_ok': True,
        'old': "        results.append((item, '', ''))\n        if len(results) >= limit:\n            break\n",
        'new': "        results.append((item, '', ''))\n        # -- NewPipe no-limit fix (by ABUKARIM TOOLS) --\n        if limit and len(results) >= limit:\n            break\n",
        'already_patched_check': '# -- NewPipe no-limit fix (by ABUKARIM TOOLS) --',
        'fallback_pattern': r'\n(\s*)if len\(results\) >= limit:',
        'fallback_repl': r'\n\1# -- NewPipe no-limit fix (by ABUKARIM TOOLS) --\n\1if limit and len(results) >= limit:',
        'description': 'NewPipe - search/Trending/Live/Trailers empty when pagination is off',
    },
]

# 4.12.18: AF3 "Stacked" widgets froze the GUI (Kodi core AB-BA deadlock,
# crashlogs 2026-11-22 10:57 / 11:47). Their <content target> was
# $INFO[Window.Property(WidgetMeta.<id>.Target)]. When a widget refresh was
# queued while one was running (fast scrolling: the stacked row's path follows
# the focused item of the row above), Kodi's job worker started the next job
# from CDirectoryProvider::OnJobComplete() while holding the provider lock and
# evaluated that target -> needs the GUI window lock. The render thread holds
# the GUI lock and waits for the provider lock in Update()/IsUpdating() -> hang.
# A static target is never evaluated through the GUI, so the worker never
# blocks. Value: the skin sets WidgetMeta.*.Target to "videos" for everything
# except music artist/album/song items; Piers is a video build.
# Always-on (no toggle): this is a freeze fix, not a look.
_ABK_STATIC_TARGET_RE = r'\$INFO\[Window\.Property\(WidgetMeta\.[^)\]]*\.Target\)\]'
PATCHES += [
    {
        # The generated widgets file the skin actually loads. It is rebuilt
        # by skinvariables when the menu changes; the next sweep re-applies.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'script-skinvariables-generator-includes-.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'fallback_pattern': _ABK_STATIC_TARGET_RE,
        'fallback_repl': 'videos',
        'count': 0,
        'description': 'AF3 - static target for Stacked widgets (GUI freeze fix, generated includes)',
    },
    {
        # The generator rule, so a menu rebuild writes the static target.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('shortcuts', 'generator', 'data', 'setup', 'widgets_row.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'fallback_pattern': _ABK_STATIC_TARGET_RE,
        'fallback_repl': 'videos',
        'count': 0,
        'description': 'AF3 - static target for Stacked widgets (GUI freeze fix, generator rule)',
    },
]

# 4.12.155: POV MDBList watched/watchlist badges + AF3 watched/watchlist indicators
# (Taiseer's Kodi.py autopatch script, items 1-8b, as two Toggles).
PATCHES += [
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'indexers', 'mdblist_api.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'fallback_pattern': '/scrobble/clear',
        'fallback_repl': '/scrobble/stop',
        'count': 0,
        'description': 'POV mdblist_api.py - MDbList scrobble 404 (/scrobble/clear -> /scrobble/stop)',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'af_watched.png'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'inject_file': True,
        'binary': True,
        'inject_source': os.path.join('resources', 'media', 'pov_badges', 'af_watched.png'),
        'old': '',
        'new': '',
        'description': 'POV media/af_watched.png - AF3 badge icon',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'skins', 'Default', 'media', 'af_watchlist.png'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'inject_file': True,
        'binary': True,
        'inject_source': os.path.join('resources', 'media', 'pov_badges', 'af_watchlist.png'),
        'old': '',
        'new': '',
        'description': 'POV media/af_watchlist.png - AF3 badge icon',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'windows', 'extras.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': 'from caches import watched_cache as ws',
        'new': 'from caches import watched_cache as ws\nfrom indexers import mdblist_api',
        'already_patched_check': 'from indexers import mdblist_api',
        'description': 'POV extras.py - import mdblist_api',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'windows', 'extras.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': "\t\tname_key = 'title' if self.is_movie else 'name'\n\t\trelease_key = 'release_date' if self.is_movie else 'first_air_date'\n\t\titem_list = []\n\t\tfor item in data:\n\t\t\ttry:\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif poster_path: thumbnail = tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\telse: thumbnail = poster_empty\n\t\t\t\tyear = self.get_release_year(item[release_key])\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tlistitem.setProperty('tikiskins.extras.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.tmdb_id', str(item['id']))\n\t\t\t\titem_list.append(listitem)",
        'new': "\t\tname_key = 'title' if self.is_movie else 'name'\n\t\trelease_key = 'release_date' if self.is_movie else 'first_air_date'\n\t\twatched_info = ws.get_watched_info_movie(self.watched_indicators) if self.is_movie else {}\n\t\ttry: watchlist_ids = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', 'movie' if self.is_movie else 'tv')}\n\t\texcept: watchlist_ids = set()\n\t\titem_list = []\n\t\tfor item in data:\n\t\t\ttry:\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif poster_path: thumbnail = tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\telse: thumbnail = poster_empty\n\t\t\t\tyear = self.get_release_year(item[release_key])\n\t\t\t\tplaycount = ws.get_watched_status_movie(watched_info, str(item['id']))[0] if self.is_movie else 0\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tlistitem.setProperty('tikiskins.extras.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.tmdb_id', str(item['id']))\n\t\t\t\tlistitem.setProperty('tikiskins.extras.watched', 'true' if playcount == 1 else 'false')\n\t\t\t\tlistitem.setProperty('tikiskins.extras.watchlist', 'true' if str(item['id']) in watchlist_ids else 'false')\n\t\t\t\titem_list.append(listitem)",
        'already_patched_check': 'tikiskins.extras.watchlist',
        'revert_when_off': ("\t\tname_key = 'title' if self.is_movie else 'name'\n\t\trelease_key = 'release_date' if self.is_movie else 'first_air_date'\n\t\twatched_info = ws.get_watched_info_movie(self.watched_indicators) if self.is_movie else {}\n\t\ttry: watchlist_ids = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', 'movie' if self.is_movie else 'tv')}\n\t\texcept: watchlist_ids = set()\n\t\titem_list = []\n\t\tfor item in data:\n\t\t\ttry:\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif poster_path: thumbnail = tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\telse: thumbnail = poster_empty\n\t\t\t\tyear = self.get_release_year(item[release_key])\n\t\t\t\tplaycount = ws.get_watched_status_movie(watched_info, str(item['id']))[0] if self.is_movie else 0\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tlistitem.setProperty('tikiskins.extras.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.tmdb_id', str(item['id']))\n\t\t\t\tlistitem.setProperty('tikiskins.extras.watched', 'true' if playcount == 1 else 'false')\n\t\t\t\tlistitem.setProperty('tikiskins.extras.watchlist', 'true' if str(item['id']) in watchlist_ids else 'false')\n\t\t\t\titem_list.append(listitem)", "\t\tname_key = 'title' if self.is_movie else 'name'\n\t\trelease_key = 'release_date' if self.is_movie else 'first_air_date'\n\t\titem_list = []\n\t\tfor item in data:\n\t\t\ttry:\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif poster_path: thumbnail = tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\telse: thumbnail = poster_empty\n\t\t\t\tyear = self.get_release_year(item[release_key])\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tlistitem.setProperty('tikiskins.extras.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.extras.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.extras.tmdb_id', str(item['id']))\n\t\t\t\titem_list.append(listitem)"),
        'description': 'POV extras.py - watched + MDBList watchlist properties',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'windows', 'people.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': 'from indexers import metadata, tmdb_api\n',
        'new': 'from caches import watched_cache as ws\nfrom indexers import metadata, tmdb_api, mdblist_api\n',
        'already_patched_check': 'watched_cache as ws',
        'description': 'POV people.py - import watched_cache + mdblist_api',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'windows', 'people.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': 'from modules.settings import extras_enable_scrollbars',
        'new': 'from modules.settings import watched_indicators, extras_enable_scrollbars',
        'already_patched_check': 'watched_indicators',
        'description': 'POV people.py - import watched_indicators',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'windows', 'people.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': "\t\tname_key = 'title' if mediatype == 'movie' else 'name'\n\t\trelease_key = 'release_date' if mediatype == 'movie' else 'first_air_date'\n\t\tfor item in sorted(data, key=lambda x: x.get(release_key) or '', reverse=True):\n\t\t\ttry:\n\t\t\t\ttmdb_id = item['id']\n\t\t\t\tif tmdb_id in used_ids: continue\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif not poster_path: thumbnail = backup_thumbnail\n\t\t\t\telse: thumbnail = tmdb_api.tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\tyear = item.get(release_key)\n\t\t\t\tif year not in (None, ''):\n\t\t\t\t\ttry: year = year.split('-')[0]\n\t\t\t\t\texcept: pass\n\t\t\t\telse: year = 'N/A'\n\t\t\t\tlistitem.setProperty('tikiskins.person.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.person.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.person.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.person.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.person.tmdb_id', str(tmdb_id))\n\t\t\t\tused_ids_append(tmdb_id)\n\t\t\t\tyield listitem",
        'new': "\t\tname_key = 'title' if mediatype == 'movie' else 'name'\n\t\trelease_key = 'release_date' if mediatype == 'movie' else 'first_air_date'\n\t\tw_ind = watched_indicators()\n\t\twatched_info = ws.get_watched_info_movie(w_ind) if mediatype == 'movie' else {}\n\t\ttry: watchlist_ids = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', mediatype)}\n\t\texcept: watchlist_ids = set()\n\t\tfor item in sorted(data, key=lambda x: x.get(release_key) or '', reverse=True):\n\t\t\ttry:\n\t\t\t\ttmdb_id = item['id']\n\t\t\t\tif tmdb_id in used_ids: continue\n\t\t\t\tplaycount = ws.get_watched_status_movie(watched_info, str(tmdb_id))[0] if mediatype == 'movie' else 0\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif not poster_path: thumbnail = backup_thumbnail\n\t\t\t\telse: thumbnail = tmdb_api.tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\tyear = item.get(release_key)\n\t\t\t\tif year not in (None, ''):\n\t\t\t\t\ttry: year = year.split('-')[0]\n\t\t\t\t\texcept: pass\n\t\t\t\telse: year = 'N/A'\n\t\t\t\tlistitem.setProperty('tikiskins.person.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.person.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.person.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.person.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.person.tmdb_id', str(tmdb_id))\n\t\t\t\tlistitem.setProperty('tikiskins.person.watched', 'true' if playcount == 1 else 'false')\n\t\t\t\tlistitem.setProperty('tikiskins.person.watchlist', 'true' if str(tmdb_id) in watchlist_ids else 'false')\n\t\t\t\tused_ids_append(tmdb_id)\n\t\t\t\tyield listitem",
        'already_patched_check': 'tikiskins.person.watchlist',
        'revert_when_off': ("\t\tname_key = 'title' if mediatype == 'movie' else 'name'\n\t\trelease_key = 'release_date' if mediatype == 'movie' else 'first_air_date'\n\t\tw_ind = watched_indicators()\n\t\twatched_info = ws.get_watched_info_movie(w_ind) if mediatype == 'movie' else {}\n\t\ttry: watchlist_ids = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', mediatype)}\n\t\texcept: watchlist_ids = set()\n\t\tfor item in sorted(data, key=lambda x: x.get(release_key) or '', reverse=True):\n\t\t\ttry:\n\t\t\t\ttmdb_id = item['id']\n\t\t\t\tif tmdb_id in used_ids: continue\n\t\t\t\tplaycount = ws.get_watched_status_movie(watched_info, str(tmdb_id))[0] if mediatype == 'movie' else 0\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif not poster_path: thumbnail = backup_thumbnail\n\t\t\t\telse: thumbnail = tmdb_api.tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\tyear = item.get(release_key)\n\t\t\t\tif year not in (None, ''):\n\t\t\t\t\ttry: year = year.split('-')[0]\n\t\t\t\t\texcept: pass\n\t\t\t\telse: year = 'N/A'\n\t\t\t\tlistitem.setProperty('tikiskins.person.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.person.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.person.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.person.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.person.tmdb_id', str(tmdb_id))\n\t\t\t\tlistitem.setProperty('tikiskins.person.watched', 'true' if playcount == 1 else 'false')\n\t\t\t\tlistitem.setProperty('tikiskins.person.watchlist', 'true' if str(tmdb_id) in watchlist_ids else 'false')\n\t\t\t\tused_ids_append(tmdb_id)\n\t\t\t\tyield listitem", "\t\tname_key = 'title' if mediatype == 'movie' else 'name'\n\t\trelease_key = 'release_date' if mediatype == 'movie' else 'first_air_date'\n\t\tfor item in sorted(data, key=lambda x: x.get(release_key) or '', reverse=True):\n\t\t\ttry:\n\t\t\t\ttmdb_id = item['id']\n\t\t\t\tif tmdb_id in used_ids: continue\n\t\t\t\tlistitem = self.make_listitem()\n\t\t\t\tposter_path = item['poster_path']\n\t\t\t\tif not poster_path: thumbnail = backup_thumbnail\n\t\t\t\telse: thumbnail = tmdb_api.tmdb_image_base % (self.poster_resolution, poster_path)\n\t\t\t\tyear = item.get(release_key)\n\t\t\t\tif year not in (None, ''):\n\t\t\t\t\ttry: year = year.split('-')[0]\n\t\t\t\t\texcept: pass\n\t\t\t\telse: year = 'N/A'\n\t\t\t\tlistitem.setProperty('tikiskins.person.name', item[name_key])\n\t\t\t\tlistitem.setProperty('tikiskins.person.release_date', year)\n\t\t\t\tlistitem.setProperty('tikiskins.person.vote_average', '%.1f' % item['vote_average'])\n\t\t\t\tlistitem.setProperty('tikiskins.person.thumbnail', thumbnail)\n\t\t\t\tlistitem.setProperty('tikiskins.person.tmdb_id', str(tmdb_id))\n\t\t\t\tused_ids_append(tmdb_id)\n\t\t\t\tyield listitem"),
        'description': 'POV people.py - watched + MDBList watchlist properties',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'extras.xml'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'af_watched.png',
        'fallback_pattern': '(\\s*<texture>\\$INFO\\[ListItem\\.Property\\(tikiskins\\.extras\\.thumbnail\\)\\]</texture>\\s*</control>)',
        'fallback_repl': '\\1\\n                    <control type="image">\n                        <left>189</left>\n                        <top>13</top>\n                        <width>34</width>\n                        <height>34</height>\n                        <texture colordiffuse="FF00E676">af_watched.png</texture>\n                        <visible>String.IsEqual(ListItem.Property(tikiskins.extras.watched),true)</visible>\n                    </control>\n                    <control type="image">\n                        <left>13</left>\n                        <top>13</top>\n                        <width>34</width>\n                        <height>34</height>\n                        <texture colordiffuse="FF00B0FF">af_watchlist.png</texture>\n                        <visible>String.IsEqual(ListItem.Property(tikiskins.extras.watchlist),true)</visible>\n                    </control>',
        'count': 0,
        'revert_regex': [('\\n[ \\t]*<control type="image">\\n(?:[ \\t]*<(?:left|top|width|height)>\\d+</(?:left|top|width|height)>\\n){4}[ \\t]*<texture colordiffuse="FF00(?:E676|B0FF)">af_watch(?:ed|list)\\.png</texture>\\n[ \\t]*<visible>[^\\n]*</visible>\\n[ \\t]*</control>', '')],
        'description': 'POV extras.xml - watched / watchlist badges',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'skins', 'Default', '1080i', 'people.xml'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'af_watched.png',
        'fallback_pattern': '(\\s*<texture>\\$INFO\\[ListItem\\.Property\\(tikiskins\\.person\\.thumbnail\\)\\]</texture>\\s*</control>)',
        'fallback_repl': '\\1\\n                    <control type="image">\n                        <left>189</left>\n                        <top>13</top>\n                        <width>34</width>\n                        <height>34</height>\n                        <texture colordiffuse="FF00E676">af_watched.png</texture>\n                        <visible>String.IsEqual(ListItem.Property(tikiskins.person.watched),true)</visible>\n                    </control>\n                    <control type="image">\n                        <left>13</left>\n                        <top>13</top>\n                        <width>34</width>\n                        <height>34</height>\n                        <texture colordiffuse="FF00B0FF">af_watchlist.png</texture>\n                        <visible>String.IsEqual(ListItem.Property(tikiskins.person.watchlist),true)</visible>\n                    </control>',
        'count': 0,
        'revert_regex': [('\\n[ \\t]*<control type="image">\\n(?:[ \\t]*<(?:left|top|width|height)>\\d+</(?:left|top|width|height)>\\n){4}[ \\t]*<texture colordiffuse="FF00(?:E676|B0FF)">af_watch(?:ed|list)\\.png</texture>\\n[ \\t]*<visible>[^\\n]*</visible>\\n[ \\t]*</control>', '')],
        'description': 'POV people.xml - watched / watchlist badges',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'menus', 'movies.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'from indexers import mdblist_api',
        'fallback_pattern': '\\A',
        'fallback_repl': 'from indexers import mdblist_api\n',
        'description': 'POV movies.py - import mdblist_api',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'menus', 'movies.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': "\t\t\tprops = {'pov_sort_order': string(position), 'watchedprogress': progress}",
        'new': "\t\t\tprops = {'pov_sort_order': string(position), 'watchedprogress': progress}\n\t\t\ttry:\n\t\t\t\tif not hasattr(self, '_mdbl_wl'): self._mdbl_wl = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', 'movie')}\n\t\t\t\tif str(tmdb_id) in self._mdbl_wl: props['watchlist_rank'] = '1'\n\t\t\texcept: pass",
        'already_patched_check': '_mdbl_wl',
        'revert_when_off': ("\t\t\tprops = {'pov_sort_order': string(position), 'watchedprogress': progress}\n\t\t\ttry:\n\t\t\t\tif not hasattr(self, '_mdbl_wl'): self._mdbl_wl = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', 'movie')}\n\t\t\t\tif str(tmdb_id) in self._mdbl_wl: props['watchlist_rank'] = '1'\n\t\t\texcept: pass", "\t\t\tprops = {'pov_sort_order': string(position), 'watchedprogress': progress}"),
        'description': 'POV movies.py - watchlist_rank for Home widgets',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'menus', 'tvshows.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'from indexers import mdblist_api',
        'fallback_pattern': '\\A',
        'fallback_repl': 'from indexers import mdblist_api\n',
        'description': 'POV tvshows.py - import mdblist_api',
    },
    {
        'addon_id': 'plugin.video.pov',
        'rel_path': os.path.join('resources', 'lib', 'menus', 'tvshows.py'),
        'toggle': 'pov_mdbl_badges',
        'not_found_ok': True,
        'old': "\t\t\tprops = {\n\t\t\t\t'pov_sort_order': string(position), 'unwatchedepisodes': string(total_unwatched),\n\t\t\t\t'totalseasons': string(total_seasons), 'totalepisodes': string(total_aired_eps),\n\t\t\t\t'watchedepisodes': string(total_watched), 'watchedprogress': string(int(watchedprogress))\n\t\t\t}",
        'new': "\t\t\tprops = {\n\t\t\t\t'pov_sort_order': string(position), 'unwatchedepisodes': string(total_unwatched),\n\t\t\t\t'totalseasons': string(total_seasons), 'totalepisodes': string(total_aired_eps),\n\t\t\t\t'watchedepisodes': string(total_watched), 'watchedprogress': string(int(watchedprogress))\n\t\t\t}\n\t\t\ttry:\n\t\t\t\tif not hasattr(self, '_mdbl_wl'): self._mdbl_wl = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', 'tv')}\n\t\t\t\tif str(tmdb_id) in self._mdbl_wl: props['watchlist_rank'] = '1'\n\t\t\texcept: pass",
        'already_patched_check': '_mdbl_wl',
        'revert_when_off': ("\t\t\tprops = {\n\t\t\t\t'pov_sort_order': string(position), 'unwatchedepisodes': string(total_unwatched),\n\t\t\t\t'totalseasons': string(total_seasons), 'totalepisodes': string(total_aired_eps),\n\t\t\t\t'watchedepisodes': string(total_watched), 'watchedprogress': string(int(watchedprogress))\n\t\t\t}\n\t\t\ttry:\n\t\t\t\tif not hasattr(self, '_mdbl_wl'): self._mdbl_wl = {str(i['id']) for i in mdblist_api.mdbl_collection_watchlist_items('watchlist', 'tv')}\n\t\t\t\tif str(tmdb_id) in self._mdbl_wl: props['watchlist_rank'] = '1'\n\t\t\texcept: pass", "\t\t\tprops = {\n\t\t\t\t'pov_sort_order': string(position), 'unwatchedepisodes': string(total_unwatched),\n\t\t\t\t'totalseasons': string(total_seasons), 'totalepisodes': string(total_aired_eps),\n\t\t\t\t'watchedepisodes': string(total_watched), 'watchedprogress': string(int(watchedprogress))\n\t\t\t}"),
        'description': 'POV tvshows.py - watchlist_rank for Home widgets',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '<texture colordiffuse="FF00B0FF">special://skin/extras/icons/circle-plus.png</texture>',
        'new': '<texture colordiffuse="FF00B0FF">special://skin/extras/icons/bookmark.png</texture>',
        'description': 'AF3 Includes_Objects.xml - blue bookmark watchlist icon',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Settings.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'count': 0,
        'regex_flags': re.M,
        # 5.0.1: the Statistics "watched on" dialog and the Watched page need
        # sync_watchedon - this entry now only puts back lines that 4.12.16x-5.0
        # commented out; it never comments them again.
        'fallback_pattern': '^([ \\t]*)<!-- ((?:(?!-->).)*sync_watchedon(?:(?!-->).)*) -->$',
        'fallback_repl': '\\1\\2',
        'description': 'AF3 Includes_Settings.xml - sync_watchedon restored',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Images.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '    <variable name="Image_Overlay_List">\n        <value condition="ListItem.IsPlaying">indicator/play.png</value>\n        <value condition="$EXP[Exp_HasWatchedProgress]" />\n        <value condition="!Skin.HasSetting(Indicator.DisableWatched) + [String.IsEqual(ListItem.Overlay,OverlayWatched.png) | [!Integer.IsEqual(ListItem.PlayCount,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,set) | String.IsEqual(ListItem.DBType,video) | String.IsEqual(ListItem.DBType,episode)]]]">indicator/checkmark-fo.png</value>\n        <value condition="!String.IsEmpty(ListItem.Property(Item.Info)) + !String.IsEmpty(ListItem.DBID) + !Skin.HasSetting(Indicator.DisableLibrary)">indicator/library.png</value>\n        <value condition="ListItem.IsCollection + !Skin.HasSetting(Indicator.DisableCollection)">indicator/movieset.png</value>\n        <value condition="ListItem.IsFolder">indicator/folder.png</value>\n        <value condition="!String.IsEmpty(ListItem.DBID)">indicator/library.png</value>\n        <value>indicator/dot.png</value>\n    </variable>',
        'new': '    <variable name="Color_Overlay_List">\n        <value condition="!Skin.HasSetting(Indicator.DisableWatched) + [String.IsEqual(ListItem.Overlay,OverlayWatched.png) | [!Integer.IsEqual(ListItem.PlayCount,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,set) | String.IsEqual(ListItem.DBType,video) | String.IsEqual(ListItem.DBType,episode)]]]">FF00E676</value>\n        <value condition="!String.IsEmpty(ListItem.Property(watchlist_rank))">FF00B0FF</value>\n        <value condition="String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)">FFFF5252</value>\n        <value>main_fg_100</value>\n    </variable>\n\n    <variable name="Image_Overlay_List">\n        <value condition="ListItem.IsPlaying">indicator/play.png</value>\n        <value condition="$EXP[Exp_HasWatchedProgress]" />\n        <value condition="!Skin.HasSetting(Indicator.DisableWatched) + [String.IsEqual(ListItem.Overlay,OverlayWatched.png) | [!Integer.IsEqual(ListItem.PlayCount,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,set) | String.IsEqual(ListItem.DBType,video) | String.IsEqual(ListItem.DBType,episode)]]]">special://skin/extras/icons/circle-check.png</value>\n        <value condition="!String.IsEmpty(ListItem.Property(watchlist_rank))">special://skin/extras/icons/circle-plus.png</value>\n        <value condition="!String.IsEmpty(ListItem.Property(Item.Info)) + !String.IsEmpty(ListItem.DBID) + !Skin.HasSetting(Indicator.DisableLibrary)">indicator/library.png</value>\n        <value condition="ListItem.IsCollection + !Skin.HasSetting(Indicator.DisableCollection)">indicator/movieset.png</value>\n        <value condition="ListItem.IsFolder">indicator/folder.png</value>\n        <value condition="!String.IsEmpty(ListItem.DBID)">indicator/library.png</value>\n        <value condition="String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)">special://skin/extras/icons/circle-xmark.png</value>\n        <value>indicator/dot.png</value>\n    </variable>',
        'already_patched_check': 'Color_Overlay_List',
        'revert_when_off': ('    <variable name="Color_Overlay_List">\n        <value condition="!Skin.HasSetting(Indicator.DisableWatched) + [String.IsEqual(ListItem.Overlay,OverlayWatched.png) | [!Integer.IsEqual(ListItem.PlayCount,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,set) | String.IsEqual(ListItem.DBType,video) | String.IsEqual(ListItem.DBType,episode)]]]">FF00E676</value>\n        <value condition="!String.IsEmpty(ListItem.Property(watchlist_rank))">FF00B0FF</value>\n        <value condition="String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)">FFFF5252</value>\n        <value>main_fg_100</value>\n    </variable>\n\n    <variable name="Image_Overlay_List">\n        <value condition="ListItem.IsPlaying">indicator/play.png</value>\n        <value condition="$EXP[Exp_HasWatchedProgress]" />\n        <value condition="!Skin.HasSetting(Indicator.DisableWatched) + [String.IsEqual(ListItem.Overlay,OverlayWatched.png) | [!Integer.IsEqual(ListItem.PlayCount,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,set) | String.IsEqual(ListItem.DBType,video) | String.IsEqual(ListItem.DBType,episode)]]]">special://skin/extras/icons/circle-check.png</value>\n        <value condition="!String.IsEmpty(ListItem.Property(watchlist_rank))">special://skin/extras/icons/circle-plus.png</value>\n        <value condition="!String.IsEmpty(ListItem.Property(Item.Info)) + !String.IsEmpty(ListItem.DBID) + !Skin.HasSetting(Indicator.DisableLibrary)">indicator/library.png</value>\n        <value condition="ListItem.IsCollection + !Skin.HasSetting(Indicator.DisableCollection)">indicator/movieset.png</value>\n        <value condition="ListItem.IsFolder">indicator/folder.png</value>\n        <value condition="!String.IsEmpty(ListItem.DBID)">indicator/library.png</value>\n        <value condition="String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)">special://skin/extras/icons/circle-xmark.png</value>\n        <value>indicator/dot.png</value>\n    </variable>', '    <variable name="Image_Overlay_List">\n        <value condition="ListItem.IsPlaying">indicator/play.png</value>\n        <value condition="$EXP[Exp_HasWatchedProgress]" />\n        <value condition="!Skin.HasSetting(Indicator.DisableWatched) + [String.IsEqual(ListItem.Overlay,OverlayWatched.png) | [!Integer.IsEqual(ListItem.PlayCount,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,set) | String.IsEqual(ListItem.DBType,video) | String.IsEqual(ListItem.DBType,episode)]]]">indicator/checkmark-fo.png</value>\n        <value condition="!String.IsEmpty(ListItem.Property(Item.Info)) + !String.IsEmpty(ListItem.DBID) + !Skin.HasSetting(Indicator.DisableLibrary)">indicator/library.png</value>\n        <value condition="ListItem.IsCollection + !Skin.HasSetting(Indicator.DisableCollection)">indicator/movieset.png</value>\n        <value condition="ListItem.IsFolder">indicator/folder.png</value>\n        <value condition="!String.IsEmpty(ListItem.DBID)">indicator/library.png</value>\n        <value>indicator/dot.png</value>\n    </variable>'),
        'description': 'AF3 Includes_Images.xml - green watched / blue watchlist / red unwatched overlay',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '                    <include content="Object_ColorDiffuse" condition="$PARAM[selected]"><param name="colordiffuse">$VAR[ColorSelected]</param></include>\n                    <colordiffuse>main_fg_100</colordiffuse>\n                    <texture>$VAR[Image_Overlay_List]</texture>',
        'new': '                    <colordiffuse>$VAR[Color_Overlay_List]</colordiffuse>\n                    <texture>$VAR[Image_Overlay_List]</texture>',
        'already_patched_check': '<colordiffuse>$VAR[Color_Overlay_List]</colordiffuse>',
        'revert_when_off': ('                    <colordiffuse>$VAR[Color_Overlay_List]</colordiffuse>\n                    <texture>$VAR[Image_Overlay_List]</texture>', '                    <include content="Object_ColorDiffuse" condition="$PARAM[selected]"><param name="colordiffuse">$VAR[ColorSelected]</param></include>\n                    <colordiffuse>main_fg_100</colordiffuse>\n                    <texture>$VAR[Image_Overlay_List]</texture>'),
        'description': 'AF3 Includes_Objects.xml - Color_Overlay_List on the list indicator',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '<visible>[$PARAM[playing]] | [$PARAM[episodes]] | [$PARAM[timers]] | [$PARAM[progress]] | [$PARAM[watched]] | [$PARAM[library]] | [$PARAM[collection]]</visible>',
        'new': '<visible>[$PARAM[playing]] | [$PARAM[episodes]] | [$PARAM[timers]] | [$PARAM[progress]] | [$PARAM[watched]] | [$PARAM[library]] | [$PARAM[collection]] | !String.IsEmpty(ListItem.Property(watchlist_rank))</visible>',
        'revert_when_off': ('<visible>[$PARAM[playing]] | [$PARAM[episodes]] | [$PARAM[timers]] | [$PARAM[progress]] | [$PARAM[watched]] | [$PARAM[library]] | [$PARAM[collection]] | !String.IsEmpty(ListItem.Property(watchlist_rank))</visible>', '<visible>[$PARAM[playing]] | [$PARAM[episodes]] | [$PARAM[timers]] | [$PARAM[progress]] | [$PARAM[watched]] | [$PARAM[library]] | [$PARAM[collection]]</visible>'),
        'description': 'AF3 Includes_Objects.xml - indicator visible for watchlist items',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'count': 0,
        # commented out (not deleted) so the toggle can put it back
        'fallback_pattern': r'^([ \t]*)(<visible>Skin\.HasSetting\(Indicator\.TraktWatchlist\)</visible>)$',
        'fallback_repl': r'\1<!-- abk: \2 -->',
        'regex_flags': re.M,
        'revert_regex': [(r'<!-- abk: (<visible>Skin\.HasSetting\(Indicator\.TraktWatchlist\)</visible>) -->', r'\1')],
        'description': 'AF3 Includes_Objects.xml - watchlist badge without the Trakt setting',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Objects.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': 'special://skin/extras/icons/watchlist\\.png',
        'fallback_repl': 'special://skin/extras/icons/bookmark.png',
        'description': 'AF3 Includes_Objects.xml - bookmark icon for the watchlist badge',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Layouts.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': 'condition="\\$PARAM\\[indicator\\]\\ \\+\\ \\[Skin\\.HasSetting\\(Indicator\\.TraktWatchlist\\)\\ \\|\\ Skin\\.HasSetting\\(Indicator\\.TraktFavourites\\)\\]"',
        'fallback_repl': 'condition="$PARAM[indicator]"',
        'revert_regex': [('<include\\ content="Object_TraktOverlays"\\ condition="\\$PARAM\\[indicator\\]">', '<include content="Object_TraktOverlays" condition="$PARAM[indicator] + [Skin.HasSetting(Indicator.TraktWatchlist) | Skin.HasSetting(Indicator.TraktFavourites)]">')],
        'description': 'AF3 Includes_Layouts.xml - Trakt overlays always active',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_DialogInfo.xml'),
        'toggle': 'af3_watch_indicators',
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': '<param\\ name="indicator">false</param>',
        'fallback_repl': '<param name="indicator">true</param>',
        'description': 'AF3 Includes_DialogInfo.xml - indicator on',
    },
]



# ── 4.12.157-161: AF3 Nuvio (Dex Hub) Top Bar - REMOVED in 4.12.162 ──
# The bar is gone from AB Tools. These always-on entries take every hook it
# left in AF3 back out of boxes that had it (hooks first, then its files), so
# AF3's own top menu, Search and Power are back exactly as the skin ships them.
# A fresh AF3 (55.12.47+) has none of this - every entry is then a no-op.
_DEXBAR_ON_RE = r'Skin\.HasSetting\(abk\.dexbar\)'
_DEXBAR_MEDIA = ('bar.png', 'bar_outline.png', 'pill_l.png', 'pill_r.png', 'capsule_outline.png')
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Home.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': (r'<include name="Home_Switcher_Horz">  <!-- ABUKARIM: Dex Hub Top Bar -->\s*'
                             r'<include condition="' + _DEXBAR_ON_RE + r'">ABK_DexBar</include>\s*'
                             r'<include condition="!' + _DEXBAR_ON_RE + r'">ABK_Home_Switcher_Horz_AF3</include>\s*'
                             r'</include>\s*<include name="ABK_Home_Switcher_Horz_AF3">'),
        'fallback_repl': '<include name="Home_Switcher_Horz">',
        'description': 'AF3 Nuvio Top Bar removed - switcher hook out',
    },
    {
        # 4.12.157-159 "Search last" hooks (boxes that never got 4.12.160)
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Home.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': r'<!-- ABUKARIM: Dex Hub Top Bar order -->\s*<include content="Home_ControlList_Item_MultiSearch" condition="[^"]*">',
        'fallback_repl': '<include content="Home_ControlList_Item_MultiSearch">',
        'description': 'AF3 Nuvio Top Bar removed - Search first again (4.12.157)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Home.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': (r'\s*<include content="(?:ABK_DexBar_ControlList_Search|Home_ControlList_Item_MultiSearch)" '
                             r'condition="Skin\.HasSetting\(abk\.dexbar\) \+ !Skin\.HasSetting\(HomeSwitcher\.Vertical\)">'
                             r'\s*<param name="mod">\$PARAM\[mod\]</param>\s*</include>'),
        'fallback_repl': '',
        'description': 'AF3 Nuvio Top Bar removed - last Search item out (4.12.157-159)',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Home.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': (r'<param name="abk_dexsearch">false</param>  <!-- ABUKARIM: Dex Hub Top Bar -->\s*'
                             r'(<definition>[\s\S]*?)<visible>\$PARAM\[mod\]\[\[\$PARAM\[visible\]\] \+ \[\$PARAM\[abk_dexsearch\][^\n]*</visible>'),
        'fallback_repl': r'\1<visible>$PARAM[mod][$PARAM[visible]]</visible>',
        'description': 'AF3 Nuvio Top Bar removed - item visibility back to AF3 (4.12.159)',
    },
    {
        # 4.12.160: Power item hide
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Home.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': (r'\r?\n[ \t]*<visible>!' + _DEXBAR_ON_RE
                             + r' \| Skin\.HasSetting\(HomeSwitcher\.Vertical\)</visible>  <!-- ABUKARIM: Nuvio bar - no Power -->'),
        'fallback_repl': '',
        'description': 'AF3 Nuvio Top Bar removed - Power item back',
    },
    {
        # 4.12.161: Exp_Hubs_Power_IsEnabled back to AF3's own expression
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Expressions.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': (r'(<expression name="Exp_Hubs_Power_IsEnabled">)\[([^<]*)\] \+ !\['
                             + _DEXBAR_ON_RE + r' \+ !Skin\.HasSetting\(HomeSwitcher\.Vertical\)\]'
                             r'(</expression>)  <!-- ABUKARIM: Nuvio bar - Power off -->'),
        'fallback_repl': r'\1\2\3',
        'description': 'AF3 Nuvio Top Bar removed - Power expression back',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes.xml'),
        'not_found_ok': True,
        'old': '', 'new': '',
        'already_patched_check': None,
        'count': 0,
        'fallback_pattern': r'\r?\n[ \t]*<include file="Includes_ABK_DexBar\.xml" ?/>[^\n]*',
        'fallback_repl': '',
        'description': 'AF3 Nuvio Top Bar removed - Includes_ABK_DexBar.xml unregistered',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_ABK_DexBar.xml'),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Nuvio Top Bar removed - Includes_ABK_DexBar.xml deleted',
    },
] + [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_dexbar', _m),
        'remove_file': True,
        'not_found_ok': True,
        'old': '', 'new': '',
        'description': 'AF3 Nuvio Top Bar removed - texture %s deleted' % _m,
    } for _m in _DEXBAR_MEDIA
]

# Ordered list of (toggle_id, display label). Order = order shown in the dialog.
TOGGLE_GROUPS = [
    ('tmdbh_trakt_auth', 'TMDbHelper Trakt Auth QR'),
    ('tmdbh_mpaa_ksa',   'MPAA for KSA'),
    ('pov_mdbl_badges',  'POV: MDBList Watched & Watchlist'),
    ('af3_watch_indicators', 'AF3: Watched / Watchlist Indicators'),
    ('tmdbh_stability',  'TMDbHelper: Stability'),
    ('tmdbh_genre_lang', 'TMDbHelper: Genres Follow Language'),
    ('tinyppi_codecs',   'TinyPPI: Codec Badges'),
    ('tinyppi_audio',    'TinyPPI: Audio Badges'),
    ('tinyppi_arabic',   'PPI Arabic'),
    ('ppi_af3',          'PPI AF3 Dialog (native)'),
    ('af3_vplot',        'AF3: Vertical Plot (Home, OSD & Views)'),
    ('af3_highlight',    'AF3: Highlight Genre & Widget Titles'),
    ('redlight_fixes',   'RedLight: Fix Sound & Theme'),
    ('fenlight_volume',  'Fenlight: Kill Volume Auto-Drop'),
    ('fenlight_tmdbh',   'Fenlight: TMDbHelper Playback Fix'),
    ('abscrapers_support', 'AB Scrapers: Fenlight & Umbrella Support + AIOStreams Player'),
    ('abscrapers_force', 'AB Scrapers: Force as External Scraper (Red Light, Fen Light, Umbrella)'),
    ('a4ksubs_utf8',     'a4kSubtitles: UTF-8 Subtitles Fix'),
    ('a4ksubs_quiet',    'a4kSubtitles: Hide Account/API-Key Nags'),
    ('af3_subtools',     'AF3: Subtitle Buttons (DexSubtitles Sync & Cycler)'),
    ('af3_substyle',     'AF3: Subtitle Look Button (Dex Hub look: font, size, colour, delay, sync...)'),
    ('dexhub_noskin',    'DexHub: Without Skin (opens in the skin in use, no skin.dexhub)'),
    # 4.8.17: no patch entries - the state of the Toggles menu switch
    # "AF3: Classic OSD Flags" (af3_classicflags_toggle.py); listed so the
    # phone setup / presets keep it as a known id. 4.8.77: the switch is gone
    # (now "Off" in AF3: OSD Flags Style); an old Off is migrated once.
    ('af3_classicflags', 'AF3: Classic OSD Flags'),
]
_TOGGLE_LABELS = dict(TOGGLE_GROUPS)

# (addon_id, rel_path) -> toggle_id. rel_path uses os.path.join so it matches
# the same construction in PATCHES on every platform. Any patch not listed here
# is always-on (no toggle).
_TOGGLE_OF = {
    # TMDbHelper Trakt Auth QR — the four QR entries
    ('plugin.video.themoviedb.helper',
     os.path.join('resources', 'tmdbhelper', 'lib', 'api', 'trakt', 'qr_utils.py')):      'tmdbh_trakt_auth',
    ('plugin.video.themoviedb.helper',
     os.path.join('resources', 'skins', 'Default', '1080i', 'trakt_auth_qr.xml')):        'tmdbh_trakt_auth',
    ('plugin.video.themoviedb.helper',
     os.path.join('resources', 'skins', 'Default', 'media', 'white.png')):                'tmdbh_trakt_auth',
    ('plugin.video.themoviedb.helper',
     os.path.join('resources', 'tmdbhelper', 'lib', 'api', 'trakt', 'authenticator.py')): 'tmdbh_trakt_auth',
    # MPAA for KSA — the certification fallback
    ('plugin.video.themoviedb.helper',
     os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'database',
                  'basemeta_factories', 'concrete_classes', 'info.py')):     'tmdbh_mpaa_ksa',
    # TMDbHelper: Stability — dead-player guard (getPlayingFile RuntimeError on teardown)
    ('plugin.video.themoviedb.helper',
     os.path.join('resources', 'tmdbhelper', 'lib', 'monitor', 'player.py')): 'tmdbh_stability',
    # TinyPPI: Codec Badges — the three HDR badge PNGs
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'SDR.png')):        'tinyppi_codecs',
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'HDR10.png')):      'tinyppi_codecs',
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'HDR10Plus.png')):  'tinyppi_codecs',
    # TinyPPI: Audio Badges — the five Dolby audio badges
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_Digital.png')):             'tinyppi_audio',
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_Digital_Plus.png')):        'tinyppi_audio',
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_Digital_Plus_Atmos.png')):  'tinyppi_audio',
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_TrueHD.png')):               'tinyppi_audio',
    ('script.tinyppi',
     os.path.join('resources', 'skins', 'Default', 'media', 'codecs', 'Dolby_TrueHD_Atmos.png')):         'tinyppi_audio',
    # Fenlight: Kill Volume Auto-Drop
    ('plugin.video.fenlight',
     os.path.join('resources', 'lib', 'modules', 'kodi_utils.py')):          'fenlight_volume',
    # RedLight: Fix Sound & Theme — all three RedLight entries
    ('plugin.video.redlight',
     os.path.join('resources', 'lib', 'modules', 'kodi_utils.py')):          'redlight_fixes',
    ('plugin.video.redlight',
     os.path.join('resources', 'skins', 'Default', '1080i', 'sources_results.xml')): 'redlight_fixes',
    # a4kSubtitles: UTF-8 Subtitles Fix
    ('service.subtitles.a4ksubtitles',
     os.path.join('a4kSubtitles', 'download.py')):                           'a4ksubs_utf8',
}

_SELECTION_FILE = os.path.join(
    ADDON_DATA, 'plugin.program.abukarimtools', 'patch_toggles.json')


def _toggle_of(patch):
    """Return the toggle id for a patch, or None if it is an always-on fix.

    An explicit ``'toggle'`` on the entry wins, so two entries that share the
    same (addon_id, rel_path) — e.g. the PPI Arabic and classic PPI whole-file
    replacements of script-tinyppi-main.xml — can each carry their own toggle
    (the (addon_id, rel_path) map below can only hold one value per path).
    Legacy entries with no 'toggle' fall back to the path map.
    """
    if patch.get('toggle'):
        return patch['toggle']
    return _TOGGLE_OF.get((patch['addon_id'], patch.get('rel_path', '')))


def _all_patches():
    """Built-in PATCHES merged with abukarim/patches.json (cached, no network).

    Remote entries can add patches and kill built-ins (see remote_patches.py);
    any problem there falls back to the built-in list unchanged.
    """
    try:
        from resources.lib import remote_patches
        return remote_patches.merged(PATCHES, _toggle_of)
    except Exception as e:
        _log('remote patch merge failed (built-ins only): %s' % e, xbmc.LOGWARNING)
        return list(PATCHES)


def _toggle_groups():
    groups = list(TOGGLE_GROUPS)
    try:
        from resources.lib import remote_patches
        known = {t for t, _l in groups}
        groups += [(t, l) for t, l in remote_patches.extra_toggles() if t not in known]
    except Exception:
        pass
    return groups


def _load_disabled():
    """Return the set of disabled TOGGLE ids (empty set on any problem)."""
    try:
        with open(_SELECTION_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            return set(data)
    except Exception:
        pass
    return set()


def _save_disabled(disabled_toggles):
    """Persist the disabled-toggle set. Best-effort; never raises."""
    try:
        os.makedirs(os.path.dirname(_SELECTION_FILE), exist_ok=True)
        with open(_SELECTION_FILE, 'w', encoding='utf-8') as f:
            json.dump(sorted(disabled_toggles), f, indent=2)
        return True
    except Exception as e:
        _log('Could not save patch toggles: %s' % e, xbmc.LOGWARNING)
        return False


def _feature_on(name):
    """Is a Toggles-menu feature switched on? Unknown features count as off."""
    if name.startswith('lucent_'):
        try:
            from resources.lib import lucent_toggle
            return lucent_toggle.enabled(name[len('lucent_'):])
        except Exception:
            return False
    if name == 'ab_search':
        try:
            from resources.lib import lucent_toggle
            return lucent_toggle.search_on()
        except Exception:
            return False
    if name == 'af3_trailers':
        try:
            from resources.lib.af3_trailers import config as _trailers_config
            return _trailers_config.load().get('enabled', False)
        except Exception:
            return False
    return False


_OS_ID = []


def _os_id():
    """'libreelec', 'coreelec', ... from /etc/os-release ID, '' elsewhere
    (desktop / Android). Cached."""
    if not _OS_ID:
        osid, text = '', ''
        try:
            with open('/etc/os-release', 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
            for line in text.splitlines():
                if line.startswith('ID='):
                    osid = line.split('=', 1)[1].strip().strip('"').lower()
                    break
        except Exception:
            pass
        # 3.4.3: community builds ("LibreELEC (community)", kodi.log
        # 2026-10-14 19:42) - trust NAME / any line too, not only ID
        low = text.lower()
        for known in ('libreelec', 'coreelec'):
            if osid != known and known in low and not (osid in ('libreelec', 'coreelec')):
                osid = known
        _OS_ID.append(osid)
        _log('OS id: %s' % (osid or 'other'))
    return _OS_ID[0]


_PLATFORM_ID = []


def _platform_id():
    """'kodi21', 'coreelec21', 'libreelec21', 'coreelec22', 'kodi22', ...:
    the OS family (_os_id(); anything else = plain 'kodi') + Kodi's major
    version from System.BuildVersion. Cached."""
    if not _PLATFORM_ID:
        osid = _os_id()
        fam = osid if osid in ('coreelec', 'libreelec') else 'kodi'
        try:
            major = int(re.match(r'\d+', xbmc.getInfoLabel('System.BuildVersion')).group(0))
        except Exception:
            major = 0
        # 3.4.19: Kodi 22 and every newer build (23 alpha ...) = the Piers
        # generation, so one 'kodi22' / 'coreelec22' tag covers them.
        if major > 22:
            major = 22
        _PLATFORM_ID.append('%s%d' % (fam, major))
        _log('Platform id: %s' % _PLATFORM_ID[0])
    return _PLATFORM_ID[0]


def _select(group=None, addon_ids=None, respect_selection=True):
    """Return the patch entries to apply, optionally narrowed to addon ids.

    Always-on fixes (no toggle) are always included. Grouped patches are
    included only when their toggle is enabled. When respect_selection is False
    the toggle filter is skipped (the full set is returned); the `group`
    parameter is kept for signature compatibility but is unused now that
    grouping is derived from _TOGGLE_OF rather than a per-entry 'group' key.
    """
    selected = _all_patches()
    if addon_ids:
        wanted   = set(addon_ids)
        # 4.6.32: an entry gated by requires_addon also runs when THAT add-on
        # moves (AIOStreams installed -> its TMDbHelper player goes in now).
        selected = [p for p in selected if p['addon_id'] in wanted
                    or p.get('requires_addon') in wanted]
    # Feature-gated entries (e.g. the AF3 auto-trailers skin patch) apply only
    # while that feature is switched on from its Toggles menu entry.
    selected = [p for p in selected
                if not p.get('feature') or _feature_on(p['feature'])]
    # 3.4.2: OS-gated entries ('os': 'libreelec' / 'coreelec' / ...)
    selected = [p for p in selected if not p.get('os') or p['os'] == _os_id()]
    # 3.4.18: platform-gated entries ('platform': 'kodi21' / 'coreelec21' ...)
    selected = [p for p in selected if not p.get('platform')
                or _platform_id() in ((p['platform'],) if isinstance(p['platform'], str)
                                      else tuple(p['platform']))]
    if respect_selection:
        disabled = _load_disabled()
        if disabled:
            selected = [p for p in selected
                        if _toggle_of(p) is None or _toggle_of(p) not in disabled]
    # Supersede: when an ACTIVE entry declares 'supersedes', drop any other
    # still-selected entry that writes the SAME (addon_id, rel_path) and belongs
    # to one of the superseded toggles. This stops two whole-file 'replace'
    # entries for one file (classic PPI vs PPI Arabic on script-tinyppi-main.xml)
    # from thrashing each other every sweep — the superseding file already
    # contains the superseded one's edits.
    superseded = {}  # (addon_id, rel_path) -> set of toggle ids it supersedes
    for p in selected:
        for tid in p.get('supersedes', ()):
            key = (p['addon_id'], p.get('rel_path', ''))
            superseded.setdefault(key, set()).add(tid)
    if superseded:
        kept = []
        for p in selected:
            key = (p['addon_id'], p.get('rel_path', ''))
            losing = superseded.get(key)
            # Drop p only if it is the superseded party (its toggle is in the
            # set) AND it is not itself the superseding entry.
            if losing and not p.get('supersedes') and _toggle_of(p) in losing:
                continue
            kept.append(p)
        selected = kept
    return selected


def target_addon_ids(group=None):
    """Ordered, de-duplicated list of addon ids this patch group targets.

    Used by the auto-patch watchdog to know which addons to watch, so the
    watch list can never drift out of sync with PATCHES.
    """
    seen = []
    for patch in _all_patches():
        if patch.get('group') != group:
            continue
        for aid in (patch['addon_id'], patch.get('requires_addon')):
            if aid and aid not in seen:
                seen.append(aid)
    return seen


# ---------------------------------------------------------------------------
# TinyPPI Arabic language reconcile (tied to the 'tinyppi_arabic' toggle STATE)
# ---------------------------------------------------------------------------
# Unlike a normal PATCHES entry (which only ever ACTS when its toggle is ON and
# is silently skipped when OFF), the Arabic language folder must react to the
# toggle in BOTH directions: PPI Arabic ON keeps TinyPPI's Arabic UI; PPI Arabic
# OFF makes the overlay fall back to English. Kodi has no per-addon language
# override and the patcher has no delete op, so we neutralise the folder without
# removing it: when disabled we replace ar_sa/strings.po with a HEADER-ONLY .po
# (no msgctxt entries), so Kodi finds no Arabic translations and falls back to
# the English msgid for every string. The real Arabic file is kept alongside as
# strings.po.abk_arabic_bak and restored verbatim when PPI Arabic is switched
# back on. Both directions are content-compared, so a settled box rewrites
# nothing and the watchdog stays quiet.
_TINYPPI_ARABIC_PO_REL = os.path.join(
    'resources', 'language', 'resource.language.ar_sa', 'strings.po')

# Header-only ar_sa strings.po: valid PO metadata, ZERO translated entries.
_TINYPPI_ARABIC_PO_EMPTY = (
    'msgid ""\n'
    'msgstr ""\n'
    '"MIME-Version: 1.0\\n"\n'
    '"Content-Type: text/plain; charset=UTF-8\\n"\n'
    '"Content-Transfer-Encoding: 8bit\\n"\n'
    '"X-Generator: POEditor.com\\n"\n'
    '"Project-Id-Version: TinyPPI\\n"\n'
    '"Language: ar\\n"\n'
    '\n'
    '# -- TinyPPI Arabic disabled by ABUKARIM TOOLS (PPI Arabic toggle OFF) --\n'
    '# Original Arabic translation preserved as strings.po.abk_arabic_bak;\n'
    '# re-enable the PPI Arabic toggle and re-run Apply Patches to restore it.\n'
)


_PO_ENTRY_RE = re.compile(r'msgctxt "#(\d+)"\s*\nmsgid "((?:[^"\\]|\\.)*)"')


def _po_ids(text):
    """{string id: English msgid} for a TinyPPI strings.po."""
    try:
        return dict(_PO_ENTRY_RE.findall(text or ''))
    except Exception:
        return {}


def _tinyppi_po_is_stale(ar_text, en_text):
    """3.2.39: True when an Arabic strings.po belongs to ANOTHER TinyPPI version.

    Every translated entry carries the English msgid; in a matching file it is
    the same as en_gb's for that id. A 2.11-era file on 2.15.0 has different
    texts on the same ids (32218 'Video' became a settings help line), which is
    what scrambled the overlay labels. Compared on the shared ids; >10 %
    mismatching = stale. Unknown/unparseable -> not stale (never act blind).
    """
    ar, en = _po_ids(ar_text), _po_ids(en_text)
    shared = [k for k in ar if k in en]
    if len(shared) < 20:
        return False
    bad = sum(1 for k in shared if ar[k] != en[k])
    return bad * 10 > len(shared)


def _reconcile_tinyppi_arabic():
    """Enforce the ar_sa strings.po state that matches the tinyppi_arabic toggle.

    Returns (ok, msg) using the same shape as _apply_patch so apply_set can fold
    it into its counters. Never raises: a problem here must not abort the sweep.
    """
    addon_id = 'script.tinyppi'
    # Resolve TinyPPI's path the same way _apply_patch does (registry first).
    addon_path = (_resolve_addon_dir(addon_id)
                  or os.path.join(ADDONS_DIR, addon_id))
    if not os.path.isdir(addon_path):
        return True, '[%s] Addon not present – skipping (optional).' % addon_id

    po_path  = os.path.join(addon_path, _TINYPPI_ARABIC_PO_REL)
    bak_path = po_path + '.abk_arabic_bak'
    en_path  = os.path.join(addon_path, 'resources', 'language',
                            'resource.language.en_gb', 'strings.po')
    arabic_disabled = 'tinyppi_arabic' in _load_disabled()
    try:
        en_text = _read(en_path) if os.path.isfile(en_path) else ''
    except Exception:
        en_text = ''

    try:
        if arabic_disabled:
            # Back up the genuine Arabic file once (only if the current file is
            # NOT already our header-only stub), then write the stub.
            current = None
            if os.path.isfile(po_path):
                try:
                    current = _read(po_path)
                except Exception:
                    current = None
            if current == _TINYPPI_ARABIC_PO_EMPTY:
                return True, '[%s] Arabic already disabled – skipping.' % addon_id
            # 3.2.39: ALWAYS refresh the backup from a real (non-stub) file.
            # It used to be written only once, so a TinyPPI update made while
            # Arabic was OFF left the 2.11 backup in place; switching Arabic
            # back ON then restored that 2.11 file over 2.15.0 (labels shown
            # as random settings texts). A stale live file is not backed up.
            if current is not None and not _tinyppi_po_is_stale(current, en_text):
                _write(bak_path, current)
            os.makedirs(os.path.dirname(po_path), exist_ok=True)
            _write(po_path, _TINYPPI_ARABIC_PO_EMPTY)
            return True, ('[%s] Patched OK: TinyPPI Arabic disabled '
                          '(en fallback; original backed up).' % addon_id)
        else:
            # PPI Arabic ON: restore the real Arabic file from backup if we have
            # one and the live file is still our stub.
            current = _read(po_path) if os.path.isfile(po_path) else None
            # 3.2.39 self-heal: a live Arabic file from another TinyPPI version
            # (restored by <=3.2.38) scrambles every label. Neutralise it with
            # the stub so the overlay is clean English until TinyPPI is
            # reinstalled/updated and ships its own matching Arabic file.
            if (current is not None and current != _TINYPPI_ARABIC_PO_EMPTY
                    and _tinyppi_po_is_stale(current, en_text)):
                _write(po_path, _TINYPPI_ARABIC_PO_EMPTY)
                try:
                    if os.path.isfile(bak_path) and _tinyppi_po_is_stale(
                            _read(bak_path), en_text):
                        os.remove(bak_path)
                except OSError:
                    pass
                return True, ('[%s] Patched OK: stale Arabic strings.po (other '
                              'TinyPPI version) replaced by English fallback - '
                              'reinstall TinyPPI to get its Arabic back.' % addon_id)
            if not os.path.isfile(bak_path):
                return True, '[%s] Arabic active – nothing to restore.' % addon_id
            backup  = _read(bak_path)
            # 3.2.39: never restore a backup made for another TinyPPI version.
            if _tinyppi_po_is_stale(backup, en_text):
                try:
                    os.remove(bak_path)
                except OSError:
                    pass
                return True, ('[%s] Arabic backup is from another TinyPPI '
                              'version – dropped, not restored.' % addon_id)
            if current == backup:
                return True, '[%s] Arabic already restored – skipping.' % addon_id
            # 3.2.20: restore ONLY over our own empty stub (or a missing file).
            # A real Arabic file that differs is a newer TinyPPI translation -
            # the old backup must never replace it (log 2026-10-04 19:35: the
            # 2.11-era backup overwrote 2.15.0's strings). Drop the stale backup.
            if current is not None and current != _TINYPPI_ARABIC_PO_EMPTY:
                try:
                    os.remove(bak_path)
                except OSError:
                    pass
                return True, ('[%s] Arabic active (newer translation) – stale '
                              'backup dropped.' % addon_id)
            _write(po_path, backup)
            return True, ('[%s] Patched OK: TinyPPI Arabic restored '
                          'from backup.' % addon_id)
    except Exception as e:
        return False, '[%s] Arabic reconcile failed: %s' % (addon_id, e)


# ---------------------------------------------------------------------------
# TinyPPI: Arabic or English overlay (3.2.40)
# ---------------------------------------------------------------------------
# What the build wants from TinyPPI is exactly this, nothing more:
#   * PPI Arabic ON  -> Arabic strings, our Arabic font, labels without ':'
#   * PPI Arabic OFF -> TinyPPI's own English overlay, untouched
#   (+ the codec badge PNGs, ordinary PATCHES)
#
# The overlay XML has to change in BOTH directions, and a ':' that was removed
# cannot be put back by a regex (only 46 of 73 labels carry one), so every
# skin XML is derived from a pristine copy kept beside it:
#   <file>.abk_orig  - TinyPPI's own file, refreshed whenever the live file is
#                      not ours (fresh install / TinyPPI update)
#   live file        - Arabic ON : transform(orig) + marker comment
#                      Arabic OFF: orig, byte for byte
# Our files carry _PPI_AR_MARKER, so "not ours" is a plain substring test.
#
# The Arabic font is registered under OUR OWN names (abk_ppi_ar21/abk_ppi_ar32)
# in the active skin's Font.xml, so the skin's own font23_narrow/font32 are
# never touched; the overlay only switches to those names once they exist in
# every Font.xml of the active skin (otherwise it keeps TinyPPI's fonts).

_PPI_AR_MARKER = '<!-- ABUKARIM TOOLS: PPI Arabic -->'
_PPI_XML_DIR = os.path.join('resources', 'skins', 'Default', '1080i')
_PPI_XML_FILES = ('script-tinyppi-main.xml', 'script-tinyppi-dv-metadata.xml',
                  'script-tinyppi-dialog.xml', 'script-tinyppi-dialog-bar.xml',
                  'script-tinyppi-dialog-single.xml')
_PPI_AR_FONT_FILE = ('special://home/addons/plugin.program.abukarimtools/'
                     'resources/fonts/Noto-Regular.ttf')
_PPI_AR_FONTS = (('font23_narrow', 'abk_ppi_ar21', '21'),
                 ('font32',        'abk_ppi_ar32', '32'))
_PPI_COLON_RE = re.compile(
    r'(\$ADDON\[script\.tinyppi \d+\](?:\[/?[A-Z]+\])*):([ \t]*</label>)')


def _read_raw(path):
    """Text read that keeps the file's own line endings (no newline mapping)."""
    with open(path, 'r', encoding='utf-8', newline='') as f:
        return f.read()


def _write_raw(path, content):
    """Replace the file in one step (5.4.2): never leaves it empty or cut off,
    neither for a reader at that moment nor after a crash or power cut."""
    tmp = path + '.abk_tmp'
    try:
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _ppi_xml_ok(text):
    """True for a complete window file: a <window> root that is also closed.

    5.4.2: Kodi 23 CRASHES (CGUIWindow::LoadXML, null root element) on a window
    file that parses but has no root, e.g. only our marker comment."""
    body = re.sub(r'<!--.*?-->', '', text or '', flags=re.S)
    return bool(re.match(r'\ufeff?\s*(?:<\?xml[^>]*\?>)?\s*<window\b', body)
                and re.search(r'</window>\s*$', body))


def _ppi_shipped_xml(addon_path, name):
    """TinyPPI's own copy of one skin XML for the INSTALLED version: from the
    zip Kodi kept, else from the repositories. None when not available."""
    import io
    import zipfile
    try:
        head = _read_raw(os.path.join(addon_path, 'addon.xml'))
        ver = re.search(r'<addon\b[^>]*?\sversion="([^"]+)"', head, re.S).group(1)
    except Exception:
        return None
    zname = 'script.tinyppi-%s.zip' % ver
    member = '/'.join(('script.tinyppi',) + tuple(_PPI_XML_DIR.split(os.sep)) + (name,))

    def _from(src):
        with zipfile.ZipFile(src) as z:
            text = z.read(member).decode('utf-8')
        return text if _ppi_xml_ok(text) else None

    try:
        text = _from(os.path.join(ADDONS_DIR, 'packages', zname))
        if text:
            return text
    except Exception:
        pass
    try:
        from resources.lib import addon_portal
        bases = (addon_portal.TAISEER_ZIPS,
                 addon_portal.REPO_SOURCES['repository.jamal2362'])
    except Exception:
        return None
    for base in bases:
        try:
            text = _from(io.BytesIO(addon_portal._http_get(
                base + 'script.tinyppi/' + zname, timeout=10)))
            if text:
                return text
        except Exception:
            continue
    return None


def _ppi_arabic_xml(orig, use_font):
    """Arabic version of one TinyPPI skin XML (from TinyPPI's own text)."""
    text = _PPI_COLON_RE.sub(r'\1\2', orig)
    if use_font:
        for old, new, _size in _PPI_AR_FONTS:
            text = text.replace('<font>%s</font>' % old, '<font>%s</font>' % new)
    m = re.match(r'\s*<\?xml[^>]*\?>[ \t]*\r?\n?', text)
    cut = m.end() if m else 0
    return text[:cut] + _PPI_AR_MARKER + '\n' + text[cut:]


def _unclassic(text):
    """Undo the retired 'classic PPI' token swap (<=3.2.39) on an old live file.

    Safe on any version: TinyPPI's own main overlay uses neither token."""
    text = re.sub(r'TinyPPI\.Dialog(BackgroundColor|HeaderColor|HeaderIconColor|'
                  r'LineColor|GlobalBackgroundColor)\b', r'TinyPPI.\1', text)
    return re.sub(r'background/dialog-bg-(start|end)\.png',
                  r'background/overlay-bg-\1.png', text)


def _skin_font_xmls():
    """Every Font.xml of the active skin (one per <res> folder), or []."""
    try:
        skin = os.path.normpath(xbmcvfs.translatePath('special://skin/'))
    except Exception:
        return []
    if not os.path.isdir(skin):
        return []
    found = []
    try:
        with open(os.path.join(skin, 'addon.xml'), 'rb') as f:
            ax = re.sub(r'<!--.*?-->', '', f.read().decode('utf-8', 'replace'), flags=re.S)
        for tag in re.findall(r'<res\b[^>]*>', ax, re.I):
            m = re.search(r"""\bfolder\s*=\s*(["'])(.*?)\1""", tag)
            if not m or not m.group(2).strip():
                continue
            folder = os.path.normpath(os.path.join(skin, m.group(2).strip()))
            if os.path.commonpath((skin, folder)) != skin or not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder)):
                path = os.path.join(folder, name)
                if name.lower() == 'font.xml' and os.path.isfile(path) and path not in found:
                    found.append(path)
    except Exception:
        pass
    return found


def _font_block_re(name):
    return re.compile(r'<font>\s*<name>\s*%s\s*</name>' % re.escape(name))


def _ensure_ppi_fonts():
    """Register abk_ppi_ar21/32 in every fontset of the active skin.

    Returns (all_present, wrote). Text edit like TinyPPI's own (no XML
    rewrite); a skin that cannot be written simply keeps TinyPPI's fonts.
    """
    paths = _skin_font_xmls()
    if not paths:
        return False, False
    all_present, wrote = True, False
    for path in paths:
        try:
            with open(path, 'rb') as f:
                text = f.read().decode('utf-8')
        except Exception:
            all_present = False
            continue
        nl = '\r\n' if '\r\n' in text else '\n'
        changed = False

        def _fix(m):
            nonlocal changed
            open_tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
            add = ''
            for _old, name, size in _PPI_AR_FONTS:
                if not _font_block_re(name).search(inner):
                    add += ('%s        <font>%s            <name>%s</name>%s'
                            '            <filename>%s</filename>%s'
                            '            <size>%s</size>%s        </font>'
                            % (nl, nl, name, nl, _PPI_AR_FONT_FILE, nl, size, nl))
            if not add:
                return m.group(0)
            changed = True
            return open_tag + add + inner + close_tag

        new = re.sub(r'(<fontset\b[^>]*>)(.*?)(</fontset>)', _fix, text, flags=re.S)
        if not re.search(r'<fontset\b', text):
            all_present = False
            continue
        if changed:
            try:
                tmp = path + '.abk_tmp'
                with open(tmp, 'wb') as f:
                    f.write(new.encode('utf-8'))
                os.replace(tmp, path)
                wrote = True
                _log('PPI Arabic fonts registered in %s' % path)
            except Exception as e:
                _log('PPI Arabic fonts: cannot write %s: %s' % (path, e), xbmc.LOGWARNING)
                all_present = False
    return all_present, wrote

# ── AF3: Aeon MQ 9 statistics panel (5.2.75) ──
# The player process info of the skin Aeon MQ 9 Mod as a second choice for the
# players' Statistics button (Player page > Statistics Window; skin bool
# abk.stats.aeon, read live). The window and its pictures are our own files
# (tools/aeon_stats/build.py); resources/lib/aeon_stats.py fills it. The Glass
# Player goes through lucent_playerinfo.py, the Light Player through its
# StatsAction variable; here: AF3's own OSD button and Kodi's info action.
_AEON_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'aeon_stats')
_AEON_MEDIA = []
for _r, _d, _fs in os.walk(os.path.join(_AEON_DIR, 'media')):
    for _f in _fs:
        if _f.endswith(('.png', '.jpg')) and not _f.startswith('.'):
            _AEON_MEDIA.append(os.path.relpath(os.path.join(_r, _f), os.path.join(_AEON_DIR, 'media')).replace(os.sep, '/'))
_AEON_MEDIA.sort()
_AEON_RUN = 'RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/aeon_stats.py)'
_AEON_PPI = '<!-- ABK_AEON_PPI -->\n    <onload condition="Skin.HasSetting(abk.stats.aeon) + Player.HasVideo + [!Skin.HasSetting(abk.lucentplayer) | Pvr.IsPlayingTV]">RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/aeon_stats.py)</onload>\n    <onload condition="Skin.HasSetting(abk.stats.aeon) + Player.HasVideo + [!Skin.HasSetting(abk.lucentplayer) | Pvr.IsPlayingTV]">Dialog.Close(playerprocessinfo,true)</onload>'
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join(*_dst),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'aeon_stats', *_src),
        'description': 'AF3 Aeon MQ 9 statistics - %s' % _src[-1],
    } for _dst, _src in [(('1080i', 'ABK_AeonStats.xml'), ('ABK_AeonStats.xml',))]
    + [(('media', 'abk_aeon') + tuple(_m.split('/')), ('media',) + tuple(_m.split('/'))) for _m in _AEON_MEDIA]
]
PATCHES += [
    {
        # AF3's own OSD button. With the Glass Player on, this one stays
        # TinyPPI: the Glass Player has its own Statistics button beside it.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_u3k.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_AEON_STATS -->',
        'fallback_pattern': r'([ \t]*)<onclick>(RunScript\(script\.tinyppi[^<]*)</onclick>',
        'fallback_repl': (r'\1<!-- ABK_AEON_STATS -->\n'
                          r'\1<onclick condition="Skin.HasSetting(abk.stats.aeon) + !Skin.HasSetting(abk.lucentplayer)">'
                          + _AEON_RUN + r'</onclick>\n'
                          r'\1<onclick condition="!Skin.HasSetting(abk.stats.aeon) | Skin.HasSetting(abk.lucentplayer)">\2</onclick>'),
        'description': 'AF3 Aeon MQ 9 statistics - OSD button',
    },
    {
        # Kodi's "player process info" action. The same block is in
        # resources/ppi_af3/skin_legacy/DialogPlayerProcessInfo.xml.
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogPlayerProcessInfo.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_AEON_PPI -->',
        'fallback_pattern': r'(<window[^>]*>)',
        'fallback_repl': r'\1\n    ' + _AEON_PPI,
        'description': 'AF3 Aeon MQ 9 statistics - player process info',
    },
]


# ── AF3: Moonrise Player (4.12.136) ──
# jamal2362's Moonrise player (github.com/CE-Repo/skin.moonrise,
# GPL-2.0-or-later), ported to AF3: the Video OSD (title row, plot, pills,
# ratings, cast row, audio / subtitle lists, controls) and the seek bar /
# pause screen, plus Moonrise's "Sleep after this" (custom window 1187).
# Everything lives in our own files (Includes_ABK_MoonrisePlayer.xml,
# Custom_1187_ABK_MR_SleepAfter.xml, media/abk_mr/); the AF3 edits only add
# includes and wrap AF3's own OSD / seek bar controls in a group hidden while
# the skin bool abk.moonriseplayer is set. Live TV keeps AF3's player. Always-
# on install; af3_moonriseplayer_toggle flips the bool and reloads the skin.
# Regenerate the skin files with tools/moonrise_player/port.py.
_MR_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'moonrise_player')
_MR_MEDIA = []
for _r, _d, _fs in os.walk(os.path.join(_MR_DIR, 'media')):
    for _f in _fs:
        if _f.endswith('.png'):
            _MR_MEDIA.append(os.path.relpath(os.path.join(_r, _f), os.path.join(_MR_DIR, 'media')).replace(os.sep, '/'))
_MR_MEDIA.sort()
_MR_ON = 'Skin.HasSetting(abk.moonriseplayer)'
_MR_FONTS = '\n            <!-- ABK Moonrise Player fonts -->\n            <font><name>abk_mr_body_24</name><filename>$PARAM[font_regular]</filename><size>24</size><linespacing>1.25</linespacing></font>\n            <font><name>abk_mr_button_22</name><filename>$PARAM[font_bold]</filename><size>22</size></font>\n            <font><name>abk_mr_display_40</name><filename>$PARAM[font_bold]</filename><size>40</size><linespacing>1.0</linespacing></font>\n            <font><name>abk_mr_display_48</name><filename>$PARAM[font_bold]</filename><size>48</size><linespacing>0.98</linespacing></font>\n            <font><name>abk_mr_num_20</name><filename>$PARAM[font_regular]</filename><size>20</size></font>\n            <font><name>abk_mr_num_22</name><filename>$PARAM[font_bold]</filename><size>22</size></font>\n            <font><name>abk_mr_serif_28</name><filename>$PARAM[font_bold]</filename><size>28</size></font>\n            <font><name>abk_mr_small_20</name><filename>$PARAM[font_regular]</filename><size>20</size></font>\n            <font><name>abk_mr_small_20_bold</name><filename>$PARAM[font_bold]</filename><size>20</size></font>\n            <font><name>abk_mr_small_20_semibold</name><filename>$PARAM[font_bold]</filename><size>20</size></font>\n            <font><name>abk_mr_ui_22_semibold</name><filename>$PARAM[font_bold]</filename><size>22</size></font>\n            <font><name>abk_mr_ui_24</name><filename>$PARAM[font_regular]</filename><size>24</size></font>\n            <font><name>abk_mr_ui_24_semibold</name><filename>$PARAM[font_bold]</filename><size>24</size></font>\n            <font><name>abk_mr_ui_26_semibold</name><filename>$PARAM[font_bold]</filename><size>26</size></font>\n'
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', _f),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'moonrise_player', _f),
        'description': 'AF3 Moonrise Player - %s' % _f,
    } for _f in ('Includes_ABK_MoonrisePlayer.xml', 'Custom_1187_ABK_MR_SleepAfter.xml',
               'Custom_1188_ABK_MR_InfoBase.xml')
]
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('media', 'abk_mr', *_m.split('/')),
        'inject_file': True,
        'binary': True,
        'replace': True,
        'not_found_ok': True,
        'inject_source': os.path.join('resources', 'moonrise_player', 'media', *_m.split('/')),
        'description': 'AF3 Moonrise Player - texture %s' % _m,
    } for _m in _MR_MEDIA
]
PATCHES += [
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'Includes_ABK_MoonrisePlayer.xml',
        'fallback_pattern': r'(<include file="Includes_OSD.xml" ?/>)',
        'fallback_repl': r'\1\n    <include file="Includes_ABK_MoonrisePlayer.xml" />  <!-- ABUKARIM: Moonrise Player -->',
        'description': 'AF3 Moonrise Player - register Includes_ABK_MoonrisePlayer.xml',
    },
    {
        # Moonrise's sizes, the active fontset's own font files (Arabic-safe).
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Font.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'ABK Moonrise Player fonts',
        'fallback_pattern': r'(<include name="Font_Default">[\s\S]*?<definition>)',
        'fallback_repl': r'\1' + _MR_FONTS,
        'description': 'AF3 Moonrise Player - fonts (every fontset)',
    },
    {
        # window level: onload / onunload / focus of the Moonrise OSD
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'ABK_MR_VideoOSD_Window',
        'fallback_pattern': r'(<window\b[^>]*>)',
        'fallback_repl': r'\1\n    <include condition="' + _MR_ON + r'">ABK_MR_VideoOSD_Window</include>',
        'description': 'AF3 Moonrise Player - OSD window actions',
    },
    {
        # the Moonrise OSD, and AF3's own controls hidden while it is on
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoOSD.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_MR_WRAP -->',
        'fallback_pattern': r'(<controls>)([\s\S]*)(</controls>)',
        'fallback_repl': (r'\1\n        <!-- ABK_MR_WRAP -->\n'
                          r'        <include condition="' + _MR_ON + r'">ABK_MR_VideoOSD</include>\n'
                          r'        <control type="group">\n'
                          r'            <visible>!' + _MR_ON + r' | Pvr.IsPlayingTV</visible>\2'
                          r'        </control>\n    \3'),
        'description': 'AF3 Moonrise Player - OSD',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogSeekBar.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_MR_WRAP -->',
        'fallback_pattern': r'(<controls>)([\s\S]*)(</controls>)',
        'fallback_repl': (r'\1\n        <!-- ABK_MR_WRAP -->\n'
                          r'        <include condition="' + _MR_ON + r'">ABK_MR_SeekBar</include>\n'
                          r'        <control type="group">\n'
                          r'            <visible>!' + _MR_ON + r' | Pvr.IsPlayingTV</visible>\2'
                          r'        </control>\n    \3'),
        'description': 'AF3 Moonrise Player - seek bar / pause screen',
    },
    {
        # 4.12.138: the pause screen takes the film's colour too
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'DialogSeekBar.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'ABK_MR_SeekBar_Window',
        'fallback_pattern': r'(<window\b[^>]*>)',
        'fallback_repl': r'\1\n    <include condition="' + _MR_ON + r'">ABK_MR_SeekBar_Window</include>',
        'description': 'AF3 Moonrise Player - seek bar window actions',
    },
    # 5.0.8: Moonrise 01a2ccb - the OSD's cast and crew are fetched ahead in the
    # full screen video, 5 s after playback started (ABK_MR_FullScreen*)
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoFullScreen.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': 'ABK_MR_FullScreen_Window',
        'fallback_pattern': r'(<window\b[^>]*>)',
        'fallback_repl': r'\1\n    <include condition="' + _MR_ON + r'">ABK_MR_FullScreen_Window</include>',
        'description': 'AF3 Moonrise Player - full screen: cast / crew preload timer',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'VideoFullScreen.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_MR_PRELOAD -->',
        'fallback_pattern': r'(<controls>)',
        'fallback_repl': r'\1\n        <include condition="' + _MR_ON + r'">ABK_MR_FullScreen</include>  <!-- ABK_MR_PRELOAD -->',
        'description': 'AF3 Moonrise Player - full screen: cast / crew preload',
    },
    # 4.12.137: AF3's own info overlays (1152 quick info, 1153 expanded
    # info: logo, runtime, plot, ratings, ends at) drew over the Moonrise OSD
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1153_OSD_VideoInfoOverlayTop.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_MR_HIDE -->',
        'fallback_pattern': r'(<window\b[^>]*>)',
        'fallback_repl': r'\1\n    <visible>!' + _MR_ON + r' | Pvr.IsPlayingTV</visible>  <!-- ABK_MR_HIDE -->',
        'description': 'AF3 Moonrise Player - hide the AF3 expanded info',
    },
    {
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Custom_1152_OSD_VideoInfoOverlay.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'already_patched_check': '<!-- ABK_MR_HIDE -->',
        'fallback_pattern': r'(<window\b[^>]*>)',
        'fallback_repl': r'\1\n    <visible>!' + _MR_ON + r' | Pvr.IsPlayingTV</visible>  <!-- ABK_MR_HIDE -->',
        'description': 'AF3 Moonrise Player - hide the AF3 quick info',
    },
    {
        # 4.12.137: no AF3 codec-logo row (home widgets, info) with the
        # Moonrise Player on - with Lucent the Lucent pills stand there
        'addon_id': 'skin.arctic.fuse.3',
        'rel_path': os.path.join('1080i', 'Includes_Furniture.xml'),
        'not_found_ok': True,
        'old': '',
        'new': '',
        'count': 0,
        'already_patched_check': '!Skin.HasSetting(abk.moonriseplayer)',
        'fallback_pattern': r'(!Skin\.HasSetting\(Furniture\.DisableCodecLogos\) \+ !Skin\.HasSetting\(abk\.lucentplayer\))(</visible>)',
        'fallback_repl': r'\1 + !Skin.HasSetting(abk.moonriseplayer)\2',
        'description': 'AF3 Moonrise Player - hide the AF3 codec logos row',
    },
]


# ── Search All fonts (4.7.7) ──
# ab_search.xml is an add-on window, so it can only use fonts of the ACTIVE
# skin, and their sizes are the skin's: AF3's font10 is 21 px in the stock
# fontset but the Arabic fork sets its own, and on a 16:10 Mac screen the
# 1080i window is drawn ~16 % taller. The window got one size down in 4.7.6
# and was still large (screenshot 2026-11-02 21:06). Search All now uses its
# own names with fixed sizes, registered in every fontset of the active skin
# with THAT fontset's own regular font file (Inter in AF3, the Arabic font in
# an Arabic fontset), so the typeface does not change - only the size.
# A skin update wipes them; every patch sweep puts them back.
# 4.12.99: Search All a size smaller (16 / 20 / 24 / 30, were 18 / 22 / 26 / 32)
_SRCH_FONTS = (('abk_srch_xs', '16'),   # 4.12.98: card info line, tile names / notes
               ('abk_srch_s', '20'),    # cards, rows, chips, info lines
               ('abk_srch_m', '24'),    # headings, episode title, wait message
               ('abk_srch_l', '30'),    # show title without clearlogo
               # 4.8.23: settings window (abk_settings.xml)
               ('abk_set_s', '24'),     # values, description, version
               ('abk_set_m', '30'),     # rows, categories, category title
               ('abk_set_l', '36'),
               ('abk_set_xl', '46'))    # window title
_SRCH_FONT_MARK = '<!-- ABK Search All -->'


def _skin_regular_default(font_xml):
    """The regular font file a skin's fonts fall back to: the first literal
    <param name="font_regular"> in any include of its res folder (AF3:
    Font_Default -> Inter-Regular.ttf), else ''."""
    folder = os.path.dirname(font_xml)
    try:
        names = sorted(os.listdir(folder))
    except Exception:
        return ''
    for name in names:
        if not name.lower().endswith('.xml') or 'font' not in name.lower():
            continue
        try:
            with open(os.path.join(folder, name), 'rb') as f:
                text = f.read().decode('utf-8', 'replace')
        except Exception:
            continue
        # only include DEFINITIONS (<include name="...">), never a fontset's
        # own params - Font.xml's Unicode set passes resource://...Inter-Unicode
        for inc in re.findall(r'<include\s+name="[^"]*"\s*>([\s\S]*?)</include>', text):
            m = re.search(r'<param\s+name="font_regular"\s*>\s*([^<$\s][^<]*?)\s*</param>', inc)
            if m:
                return m.group(1)
    return ''


def _fontset_regular_file(inner, default):
    """Regular font file of one fontset: its own font_regular param (AF3's
    Unicode/Arabic sets pass one to the include), else a literal font13 /
    first literal regular <filename>, else the skin default."""
    m = re.search(r'<param\s+name="font_regular"\s*>\s*([^<$\s][^<]*?)\s*</param>', inner)
    if m:
        return m.group(1)
    m = re.search(r'<font>\s*<name>\s*font13\s*</name>\s*<filename>\s*([^<$\s][^<]*?)\s*</filename>', inner)
    if m:
        return m.group(1)
    if default:
        return default
    files = [f for f in re.findall(r'<filename>\s*([^<$\s][^<]*?)\s*</filename>', inner)]
    regular = [f for f in files if 'bold' not in f.lower()]
    return (regular or files or [''])[0]


def _ensure_search_fonts():
    """Register / update abk_srch_* in every fontset of the active skin.
    Returns (all_present, wrote). Never raises."""
    paths = _skin_font_xmls()
    if not paths:
        return False, False
    all_present, wrote = True, False
    for path in paths:
        try:
            with open(path, 'rb') as f:
                text = f.read().decode('utf-8')
        except Exception:
            all_present = False
            continue
        if not re.search(r'<fontset\b', text):
            all_present = False
            continue
        nl = '\r\n' if '\r\n' in text else '\n'
        default = _skin_regular_default(path)
        changed = [False]

        def _fix(m):
            open_tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
            fname = _fontset_regular_file(inner, default)
            if not fname:
                return m.group(0)
            new_inner = inner
            for name, size in _SRCH_FONTS:
                block = ('%s        <font>%s            <name>%s</name>%s'
                         '            <filename>%s</filename>%s'
                         '            <size>%s</size>%s        </font>'
                         % (nl, nl, name, nl, fname, nl, size, nl))
                cur = re.search(r'[ \t]*\r?\n?[ \t]*<font>\s*<name>\s*%s\s*</name>[\s\S]*?</font>'
                                % re.escape(name), new_inner)
                if cur:
                    have_file = re.search(r'<filename>\s*([^<]*?)\s*</filename>', cur.group(0))
                    # 4.12.99: its own size (before a Font Size scaling, kept in
                    # <!--abk-fs:N-->) must be ours too - sizes changed
                    have_size = re.search(r'<size>\s*(\d+)\s*</size>(?:<!--abk-fs:(\d+)-->)?', cur.group(0))
                    orig = (have_size.group(2) or have_size.group(1)) if have_size else ''
                    if have_file and have_file.group(1) == fname and orig == size:
                        continue        # keep it: Font Size may have scaled its <size>
                    new_inner = new_inner[:cur.start()] + new_inner[cur.end():]
                new_inner = block + new_inner
                changed[0] = True
            return open_tag + new_inner + close_tag

        new = re.sub(r'(<fontset\b[^>]*>)(.*?)(</fontset>)', _fix, text, flags=re.S)
        for name, _size in _SRCH_FONTS:
            if len(re.findall(r'<name>\s*%s\s*</name>' % name, new)) < \
                    len(re.findall(r'<fontset\b', new)):
                all_present = False
        if changed[0] and new != text:
            try:
                tmp = path + '.abk_tmp'
                with open(tmp, 'wb') as f:
                    f.write(new.encode('utf-8'))
                os.replace(tmp, path)
                wrote = True
                _log('Search All fonts registered in %s' % path)
            except Exception as e:
                _log('Search All fonts: cannot write %s: %s' % (path, e), xbmc.LOGWARNING)
                all_present = False
    return all_present, wrote


# ── YouTube TV window fonts (4.12.111) ──
# plugin.video.youtube 8's TV interface is an add-on window, so it draws with
# the active skin's fonts: it picked the closest AF3 fonts by size and weight,
# Inter had no Arabic, and every Arabic letter dropped to Kodi's global
# fallback (resources/fonts/Noto-*.ttf - Amazon Ember V2 *Bold* in both files),
# with Kodi's synthetic bold on top for the bold roles (screenshots 2026-12-01
# on the AM9: blobby headings, two Arabic faces in one screen). The window
# (8.0.0~beta8) now uses abk_yt_<role> when the skin defines all of them, so
# they are registered here in every fontset of the active skin with one family
# that has both scripts: IBM Plex Sans Arabic (SIL OFL), real weights.
# 4.12.147: the SKIN'S OWN typeface (was IBM Plex Sans Arabic from AB Tools).
# In each fontset every abk_yt_<role> takes that fontset's own files:
#   * AF3 (and skins built the same way): the font_regular / font_bold the
#     fontset passes to its font include (<include content="Font_Default">
#     <param name="font_bold">..), or the include's own defaults when it
#     passes none (AF3 "Inter" -> Font_Default's MOHAND files);
#   * any other skin: font13's file for regular roles, the skin's bold font
#     closest in size for bold roles (else font13's file, style bold).
# Sizes stay ours. Changing the skin's font (fontset) changes the window too.
_YT_FONTS = (  # (name, bold, size, linespacing) - sizes at 1080 lines
    ('abk_yt_hero_title',   True,  '44', '0.9'),
    ('abk_yt_hero_plot',    False, '25', '0.9'),
    ('abk_yt_screen_title', True,  '27', ''),
    ('abk_yt_row_title',    True,  '31', ''),
    ('abk_yt_tile_title',   False, '23', '0.9'),
    ('abk_yt_tile_meta',    False, '20', ''),
    ('abk_yt_rail',         False, '28', ''),
    ('abk_yt_badge',        True,  '19', ''),
    # 5.2.84: the custom layout's own (abk_tvtt.ROLES): a tile's name by tiles per row, its lines, the shelf's name,
    # the search box - TizenTube's sizes
    ('abk_yt_name',         True,  '34', '1.15'),
    ('abk_yt_name4',        True,  '26', '1.15'),
    ('abk_yt_name5',        True,  '23', '1.15'),
    ('abk_yt_line',         False, '24', ''),
    ('abk_yt_line5',        False, '19', ''),
    ('abk_yt_shelf',        True,  '27', ''),
    ('abk_yt_head',         True,  '31', ''),
)
_YT_UNSUITABLE = re.compile(r'mono|clock|weather|flag|italic|thin|light|symbol|icon', re.I)
_YT_PARAM_RE = re.compile(r'<param\s+name\s*=\s*"(font_regular|font_bold)"\s*>\s*([^<]*?)\s*</param>')


def _yt_include_defaults(folder, include_name, _cache={}):
    """{font_regular, font_bold} defaults of <include name="include_name">
    in the skin's xml folder (the params before its <definition>)."""
    key = (folder, include_name)
    if key in _cache:
        return _cache[key]
    found = {}
    try:
        for fn in sorted(os.listdir(folder)):
            if not fn.lower().endswith('.xml'):
                continue
            with open(os.path.join(folder, fn), 'rb') as f:
                text = f.read().decode('utf-8', 'replace')
            m = re.search(r'<include\s+name\s*=\s*"%s"\s*>([\s\S]*?)(?:<definition>|</include>)'
                          % re.escape(include_name), text)
            if m:
                found = dict(_YT_PARAM_RE.findall(m.group(1)))
                break
    except OSError:
        pass
    _cache[key] = found
    return found


def _yt_fontset_files(inner, folder):
    """(regular file, bold file, bold style) from a fontset's font include, or None."""
    params = {}
    for k, v in _YT_PARAM_RE.findall(inner):
        params.setdefault(k, v)
    if 'font_regular' not in params:
        names = re.findall(r'<include\s+content\s*=\s*"([^"]+)"', inner) + \
            re.findall(r'<include>\s*([^<\s]+)\s*</include>', inner)
        for n in names:
            d = _yt_include_defaults(folder, n)
            if d.get('font_regular'):
                for k, v in d.items():
                    params.setdefault(k, v)
                break
    reg = params.get('font_regular')
    if not reg:
        return None
    bold = params.get('font_bold')
    return reg, bold or reg, '' if bold else 'bold'


def _yt_skin_fonts(inner):
    """[(name, filename, size, style, bold)] of one fontset (ours left out)."""
    out = []
    for blk in re.findall(r'<font>([\s\S]*?)</font>', inner):
        name = re.search(r'<name>\s*([^<]*?)\s*</name>', blk)
        fn = re.search(r'<filename>\s*([^<]*?)\s*</filename>', blk)
        if not name or not fn or name.group(1).startswith('abk_'):
            continue
        sz = re.search(r'<size>\s*([0-9.]+)\s*</size>(?:<!--abk-fs:([0-9.]+)-->)?', blk)
        st = re.search(r'<style>\s*([^<]*?)\s*</style>', blk)
        style = (st.group(1) if st else '').lower()
        try:
            size = float((sz.group(2) or sz.group(1)) if sz else 0)
        except ValueError:
            size = 0
        fname = fn.group(1)
        bold = ('bold' in style or 'bold' in fname.lower() or 'semibold' in fname.lower()
                or name.group(1).lower().endswith('bold'))
        out.append((name.group(1), fname, size, style, bold))
    return out


def _yt_pick(fonts, bold, size):
    """(filename, style) from the skin's fonts for one role, or None."""
    base = next((f for f in fonts if f[0] == 'font13'), None)
    usable = [f for f in fonts if 'uppercase' not in f[3]
              and not _YT_UNSUITABLE.search(f[0]) and not _YT_UNSUITABLE.search(f[1])]
    if not bold:
        f = base or (min(usable, key=lambda f: abs(f[2] - float(size))) if usable else None)
        return (f[1], 'bold' if 'bold' in f[3] and not f[4] else '') if f else None
    bolds = [f for f in usable if f[4]]
    if bolds:
        f = min(bolds, key=lambda f: (abs(f[2] - float(size)), len(f[0])))
        style = 'bold' if 'bold' in f[3] else ''
        return f[1], style
    if base:
        return base[1], 'bold'
    return None


# 4.12.111: the YouTube TV window fix as a permanent patch - for every YouTube
# 8.x, whatever its version. Nothing inside YouTube's code is edited: one file
# is injected (resources/youtube_tv/abk_tvfix.py, applied at run time, every
# part optional) and a hook is appended to the end of tv/__init__.py; both come
# back after each YouTube update. A YouTube with the fixes built in (text.py,
# 8.0.0~beta8 from repository.taiseer) is skipped.
_YT_TVFIX_HOOK = (
    '\n\n# -- ABK TV fix (by ABUKARIM TOOLS) --\n'
    'try:\n'
    '    from . import abk_tvfix as _abk_tvfix\n'
    '    open_window = _abk_tvfix.wrap(open_window)\n'
    'except Exception as _abk_exc:  # never keep the window from opening\n'
    '    import xbmc as _abk_xbmc\n'
    "    _abk_xbmc.log('[plugin.video.youtube] ABK TV fix not loaded: %s' % _abk_exc, _abk_xbmc.LOGWARNING)\n")
PATCHES += [
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'tv', 'abk_tvfix.py'),
        'old': '', 'new': '',
        'inject_file': True,
        'inject_source': os.path.join('resources', 'youtube_tv', 'abk_tvfix.py'),
        'not_found_ok': True,
        'requires_addon': 'plugin.video.youtube',
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube TV - Arabic fonts / emoji / bidi / layout fix (abk_tvfix.py)',
    },
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'tv', '__init__.py'),
        'old': '', 'new': '',
        'already_patched_check': '# -- ABK TV fix (by ABUKARIM TOOLS) --',
        'fallback_pattern': r'\s*\Z',
        'fallback_repl': _YT_TVFIX_HOOK.replace('\\', '\\\\'),
        'not_found_ok': True,
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube TV - hook for abk_tvfix (end of tv/__init__.py)',
    },
]

# 5.2.67: YouTube refuses (HTTP 429) its machine-translated subtitles at times (kodi.log 2026-12-23: every
# Arabic translation refused), and its service then gives an empty track - CC showed nothing. Patched into
# YouTube's subtitle service (resources/lib/youtube/service.py, its own process): when a translated track is
# refused, the video's own track (the same address without tlang=) is given instead of nothing.
_YT_SUB_OLD = (
    "            time.sleep(1.5)\n"
    "        except (OSError, ValueError) as exc:\n"
    "            kodi.log('subtitle %s/%d: %s' % (video_id, index, exc))\n"
    "            break\n"
    "    return empty\n")
_YT_SUB_NEW = (
    "            time.sleep(1.5)\n"
    "        except (OSError, ValueError) as exc:\n"
    "            kodi.log('subtitle %s/%d: %s' % (video_id, index, exc))\n"
    "            break\n"
    "    # ABK subtitle fallback (by ABUKARIM TOOLS): a machine translation YouTube refuses - the video's own track\n"
    "    # (the same address without tlang=) instead of nothing\n"
    "    if '&tlang=' in urls[index]:\n"
    "        original = '&'.join(p for p in urls[index].split('&') if not p.startswith('tlang='))\n"
    "        try:\n"
    "            _, body = http.request(original, headers={'User-Agent': info.get('ua', '')}, timeout=15)\n"
    "            if body.lstrip().startswith(starts):\n"
    "                kodi.log('subtitle %s/%d: translation refused - the original track instead (AB Tools)'\n"
    "                         % (video_id, index))\n"
    "                return body\n"
    "        except (http.HTTPError, OSError, ValueError) as exc:\n"
    "            kodi.log('subtitle %s/%d: the original track too: %s' % (video_id, index,\n"
    "                                                                    getattr(exc, 'status', exc)))\n"
    "    return empty\n")
PATCHES += [
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'service.py'),
        'old': _YT_SUB_OLD,
        'new': _YT_SUB_NEW,
        'already_patched_check': '# ABK subtitle fallback (by ABUKARIM TOOLS)',
        'not_found_ok': True,
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube - subtitles: the original track when YouTube refuses a translation (service.py)',
    },
]

# 5.2.4: the YouTube TV look (TizenTube's colours, tile size and video previews),
# the abk_tvfix way: one injected file (resources/youtube_tv/abk_tvlook.py),
# loaded by abk_tvfix's hook and applied at run time, every part optional;
# settings in AB Tools (youtube_tv_look.py). Two small anchored patches make a
# preview quiet; when a YouTube version moves those lines they skip and the
# preview still plays (it then counts as a view / may show subtitles).
PATCHES += [
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'tv', 'abk_tvlook.py'),
        'old': '', 'new': '',
        'inject_file': True,
        'inject_source': os.path.join('resources', 'youtube_tv', 'abk_tvlook.py'),
        'not_found_ok': True,
        'requires_addon': 'plugin.video.youtube',
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube TV - look: colours, tiles, previews (abk_tvlook.py)',
    },
    # 5.2.45: TizenTube's layout, side menu, search keyboard, channel page and settings in the
    # window (abk_tvtt.py), loaded by abk_tvlook; its templates and icons are read from AB Tools'
    # own resources/youtube_tv at run time, so only this file goes into YouTube.
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'tv', 'abk_tvtt.py'),
        'old': '', 'new': '',
        'inject_file': True,
        'inject_source': os.path.join('resources', 'youtube_tv', 'abk_tvtt.py'),
        'not_found_ok': True,
        'requires_addon': 'plugin.video.youtube',
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube TV - TizenTube layout, menus, search, channel page (abk_tvtt.py)',
    },
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'router.py'),
        'old': '', 'new': '',
        'already_patched_check': '# -- ABK TV look preview (by ABUKARIM TOOLS) --',
        'fallback_pattern': (r"(\n([ \t]+)report = kodi\.setting_bool\('report_history'\)\n"
                             r"(?:\2[^\n]*\n){1,8}?\2xbmcplugin\.setResolvedUrl\(self\.handle, True, li\)\n)"),
        'fallback_repl': ("\n\\2if self.params.get('preview'):  # -- ABK TV look preview (by ABUKARIM TOOLS) --\n"
                          "\\2    xbmcplugin.setResolvedUrl(self.handle, True, li)  # tells YouTube nothing\n"
                          "\\2    return None\\1"),
        'not_found_ok': True,
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube TV - previews leave no watch history (router.py)',
    },
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'playback.py'),
        'old': '', 'new': '',
        'already_patched_check': '# -- ABK TV look preview subs (by ABUKARIM TOOLS) --',
        'fallback_pattern': r"(\n([ \t]+)if not kodi\.setting_bool\(SUBTITLES_SETTING\):\n\2    return\n)",
        'fallback_repl': ("\\1\\2if xbmcgui.Window(10000).getProperty('youtube.preview'):"
                          "  # -- ABK TV look preview subs (by ABUKARIM TOOLS) --\n"
                          "\\2    return  # a preview plays without subtitles\n"),
        'not_found_ok': True,
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube TV - previews without subtitles (playback.py)',
    },
]


# 5.2.22: YouTube's audio language - a video starts on its Arabic track when
# YouTube offers one, else on English, else on its original (YouTube's own
# "Audio track" setting is then followed). Switch: AB Tools > YouTube: TV look >
# Arabic audio (else English) - 'audio_ar' in youtube_tv_look.json, read at
# every playback, on by default; off = YouTube's own choice, as before. Nothing inside YouTube's code is
# edited: a hook appended to the end of mpd.py (DASH manifests, every player)
# and of sabr.py (the TV player over inputstream.sabr) wraps the functions
# that pick the starting track, at run time. The chosen track is also the one
# marked default and original, so Kodi's "Preferred audio language" set to
# "Original stream language" or "Media default" keeps it too. A YouTube
# version without these functions logs it and plays as before.
_YT_AUDIO_MARK = '# -- ABK audio language (by ABUKARIM TOOLS) -- v2'
# v2 (switch) replaces a first hook still at the end of the file (it had no switch)
_YT_AUDIO_TAIL = r'\s*(?:# -- ABK audio language \(by ABUKARIM TOOLS\) --[\s\S]*)?\Z'
_YT_AUDIO_MPD_HOOK = (
    '\n\n' + _YT_AUDIO_MARK + '\n'
    '# Arabic audio when the video has it, else English, else the original. Put back after every update.\n'
    "ABK_AUDIO_LANGS = ('ar', 'en')\n"
    "ABK_AUDIO_SWITCH = 'special://profile/addon_data/plugin.program.abukarimtools/youtube_tv_look.json'\n"
    "_abk_audio_state = {'on': True}\n"
    '\n'
    '\n'
    'def _abk_audio_on():\n'
    '    """AB Tools > YouTube: TV look > Arabic audio (else English); on when not set."""\n'
    '    try:\n'
    '        import json as _abk_json\n'
    '        import xbmcvfs as _abk_xbmcvfs\n'
    "        with open(_abk_xbmcvfs.translatePath(ABK_AUDIO_SWITCH), encoding='utf-8') as handle:\n"
    "            on = _abk_json.load(handle).get('audio_ar', True) is not False\n"
    '    except Exception:\n'
    '        on = True\n'
    "    _abk_audio_state['on'] = on\n"
    '    return on\n'
    '\n'
    '\n'
    'def _abk_audio_pick(keys):\n'
    '    """Of (language, name, original, ...) track keys, a test for the track to start on, or None (also when\n'
    '    the switch is off)."""\n'
    '    if not _abk_audio_on():\n'
    '        return None\n'
    '    keys = list(keys)\n'
    '    for want in ABK_AUDIO_LANGS:\n'
    "        found = [k for k in keys if str(k[0] or '').split('-')[0].lower() == want]\n"
    '        if found:\n'
    '            found.sort(key=lambda k: (not k[2], any(w in str(k[1]).lower() for w in (\'descri\', \'commentary\'))))\n'
    '            pick = tuple(found[0][:3])\n'
    '            return lambda key, pick=pick: tuple(key[:3]) == pick\n'
    '    return None\n'
    '\n'
    '\n'
    'try:\n'
    "    if '_abk_main_audio_test' in globals():  # hooked twice: keep the first one\n"
    "        raise NameError('already hooked')\n"
    '    _abk_main_audio_test = _main_audio_test\n'
    '    _abk_audio_set = _audio_set\n'
    '\n'
    '    def _main_audio_test(groups, audio_pref, ui_lang):\n'
    '        try:\n'
    '            test = _abk_audio_pick(groups)\n'
    '        except Exception:\n'
    '            test = None\n'
    '        return test or _abk_main_audio_test(groups, audio_pref, ui_lang)\n'
    '\n'
    '    def _audio_set(set_id, key, group, main):\n'
    '        # the track played is the one marked original too: Kodi\'s "Original stream language" follows it\n'
    "        if not _abk_audio_state['on']:\n"
    '            return _abk_audio_set(set_id, key, group, main)\n'
    '        return _abk_audio_set(set_id, tuple(key[:2]) + (bool(main),) + tuple(key[3:]), group, main)\n'
    'except NameError as _abk_exc:\n'
    '    import xbmc as _abk_xbmc\n'
    "    _abk_xbmc.log('[plugin.video.youtube] ABK audio language not loaded (mpd): %s' % _abk_exc,\n"
    '                  _abk_xbmc.LOGWARNING)\n')
_YT_AUDIO_SABR_HOOK = (
    '\n\n' + _YT_AUDIO_MARK + '\n'
    '# The TV player starts on the same track as mpd.py (Arabic, else English, else the original).\n'
    'try:\n'
    "    if '_abk_start_audio' in globals():  # hooked twice: keep the first one\n"
    "        raise NameError('already hooked')\n"
    '    _abk_start_audio = start_audio\n'
    '    _abk_audio_entry = audio_entry\n'
    '    _abk_list_item = list_item\n'
    "    _abk_chosen = {'track': None}\n"
    '\n'
    "    def start_audio(offered, audio_pref='original', ui_lang='en', audio_codec='any'):\n"
    "        pick = getattr(mpd, '_abk_audio_pick', None)\n"
    '        try:\n'
    '            test = pick([mpd._audio_language(f) for f in offered]) if pick and offered else None\n'
    '        except Exception:\n'
    '            test = None\n'
    '        track = [f for f in offered if test(mpd._audio_language(f))] if test else []\n'
    '        if not track:\n'
    '            return _abk_start_audio(offered, audio_pref, ui_lang, audio_codec)\n'
    "        family = getattr(mpd, '_audio_family', None)\n"
    '        preferred = [f for f in track if family and family(f) == audio_codec] or track\n'
    "        return max(preferred, key=lambda f: f.get('bitrate', 0))\n"
    '\n'
    '    def list_item(*args, **kwargs):\n'
    "        audio = args[5] if len(args) > 5 else kwargs.get('audio')\n"
    "        on = getattr(mpd, '_abk_audio_on', lambda: False)()\n"
    "        _abk_chosen['track'] = mpd._audio_language(audio) if audio and on else None\n"
    '        try:\n'
    '            return _abk_list_item(*args, **kwargs)\n'
    '        finally:\n'
    "            _abk_chosen['track'] = None\n"
    '\n'
    '    def audio_entry(fmt):\n'
    '        # the track played is marked default + original (d, o), so Kodi keeps it\n'
    '        text = _abk_audio_entry(fmt)\n'
    "        parts = text.split('|')\n"
    "        if _abk_chosen['track'] is None or len(parts) != 6:\n"
    '            return text\n'
    "        flags = parts[3].replace('d', '').replace('o', '')\n"
    "        parts[3] = ('do' + flags) if mpd._audio_language(fmt) == _abk_chosen['track'] else flags\n"
    "        return '|'.join(parts)\n"
    'except NameError as _abk_exc:\n'
    '    import xbmc as _abk_xbmc\n'
    "    _abk_xbmc.log('[plugin.video.youtube] ABK audio language not loaded (sabr): %s' % _abk_exc,\n"
    '                  _abk_xbmc.LOGWARNING)\n')
PATCHES += [
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'mpd.py'),
        'old': '', 'new': '',
        'already_patched_check': _YT_AUDIO_MARK,
        'fallback_pattern': _YT_AUDIO_TAIL,
        'fallback_repl': _YT_AUDIO_MPD_HOOK.replace('\\', '\\\\'),
        'not_found_ok': True,
        'description': 'YouTube - audio: Arabic, else English, else original (mpd.py)',
    },
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', 'sabr.py'),
        'old': '', 'new': '',
        'already_patched_check': _YT_AUDIO_MARK,
        'fallback_pattern': _YT_AUDIO_TAIL,
        'fallback_repl': _YT_AUDIO_SABR_HOOK.replace('\\', '\\\\'),
        'not_found_ok': True,
        'description': 'YouTube TV player - audio: Arabic, else English, else original (sabr.py)',
    },
]

# 5.2.91: YouTube's subtitles by the video's language - spoken in Arabic (or playing its Arabic audio track): no
# subtitles; any other language: Arabic ones, else English. Switch: 'subs_ar' in youtube_tv_look.json (AB Tools >
# YouTube: TV look, and the window's custom settings > Player), read at every playback, on by default; off =
# YouTube's own subtitle settings, as before. Hooks appended to the end of YouTube's files, as for the audio:
#   router.py    works out the language and puts the Arabic and English tracks first (kept in a Home property)
#   playback.py  turns the subtitles off, or on with that track, once as the video starts
#   service.py   an Arabic machine translation YouTube refuses (HTTP 429): the English track in its place
# v2 (5.2.92): Kodi 22 refuses a new callback on a class made from xbmc.Player, and v1's playback.py hook stopped
# YouTube's service and window at import. SubtitlesOn is now replaced by a class made from it, and a hook that fails
# in any way is logged and left out.
_YT_SUBS_MARK = '# -- ABK subtitle language (by ABUKARIM TOOLS) -- v2'
_YT_SUBS_TAIL = r'\s*(?:# -- ABK subtitle language \(by ABUKARIM TOOLS\) --[\s\S]*)?\Z'
_YT_SUBS_ROUTER_HOOK = '\n\n' + _YT_SUBS_MARK + """
# Arabic video: no subtitles. Any other: Arabic, else English. Put back after every update.
ABK_SUBS_SWITCH = 'special://profile/addon_data/plugin.program.abukarimtools/youtube_tv_look.json'
ABK_SUBS_PROPERTY = 'youtube.abk_subs'


def _abk_subs_on():
    try:
        import xbmcvfs
        with open(xbmcvfs.translatePath(ABK_SUBS_SWITCH), encoding='utf-8') as handle:
            return json.load(handle).get('subs_ar', True) is not False
    except Exception:
        return True


def _abk_is(code, language):
    return str(code or '').replace('_', '-').split('-')[0].lower() == language


def _abk_arabic_text(value):
    letters = [ch for ch in str(value or '') if ch.isalpha()]
    return sum('\\u0600' <= ch <= '\\u06ff' for ch in letters) * 2 > len(letters)


def _abk_spoken(resp, hl):
    \"\"\"The language heard: the audio track the video starts on, else the one YouTube transcribed. Without either,
    'ar' for an Arabic channel (or an Arabic title with Arabic subtitles), else ''.\"\"\"
    formats = resp.get('streamingData', {}).get('adaptiveFormats', [])
    keys = [mpd._audio_language(f) for f in formats if f.get('audioTrack')]
    if keys:
        test = mpd._main_audio_test(keys, kodi.setting('audio_track') or 'original', hl)
        heard = next((key[0] for key in keys if test(key)), '')
        if heard and heard != 'und':
            return heard
    tracks = resp.get('captions', {}).get('playerCaptionsTracklistRenderer', {}).get('captionTracks', [])
    heard = next((t.get('languageCode') for t in tracks if t.get('kind') == 'asr'), '')
    if heard:
        return heard
    details = resp.get('videoDetails', {})
    uploaded = any(_abk_is(t.get('languageCode'), 'ar') for t in tracks)
    if _abk_arabic_text(details.get('author')) or (uploaded and _abk_arabic_text(details.get('title'))):
        return 'ar'
    return ''


def _abk_order(subs, resp, fmt):
    \"\"\"The best Arabic track, the best English one, then the tracks offered anyway: (tracks, has Arabic, English's
    place or None). Best: uploaded, then auto-generated English / machine-translated.\"\"\"
    offered = mpd.subtitle_tracks(resp, True, ['ar', 'en'], mode='all', fmt=fmt)

    def best(language, kinds):
        found = [s for s in offered if _abk_is(s['lang'], language)]
        return min(found, key=lambda s: kinds.index(s['kind']) if s['kind'] in kinds else -1) if found else None

    arabic, english = best('ar', ('translated', 'asr')), best('en', ('asr', 'translated'))
    first = [s for s in (arabic, english) if s]
    rest = [s for s in subs if s['url'] not in [f['url'] for f in first]]
    return first + rest, arabic is not None, (first.index(english) if english else None)


try:
    if '_abk_subtitles' in globals():  # hooked twice: keep the first one
        raise NameError('already hooked')
    _abk_subtitles = _subtitles

    def _subtitles(resp, hl, fmt=None):
        subs = _abk_subtitles(resp, hl, fmt)
        window = xbmcgui.Window(10000)
        window.clearProperty(ABK_SUBS_PROPERTY)
        try:
            if not _abk_subs_on() or kodi.setting('subs_mode') == 'off':
                return subs
            spoken = _abk_spoken(resp, hl)
            plan = {'v': resp.get('videoDetails', {}).get('videoId', ''), 'at': time.time(), 'lang': '', 'en': None}
            if not _abk_is(spoken, 'ar'):
                subs, arabic, english = _abk_order(subs, resp, fmt or kodi.setting('subs_format') or 'vtt')
                plan.update(lang='ar' if arabic else 'en' if english is not None else '', en=english)
                if kodi.setting_bool(SINGLE_SUBTITLE):
                    subs, plan['en'] = subs[:1], None
            window.setProperty(ABK_SUBS_PROPERTY, json.dumps(plan))
            kodi.log('subtitles: the video is in "%s" - %s (AB Tools)' % (spoken or '?', plan['lang'] or 'off'))
        except Exception as exc:
            kodi.log('subtitles: AB Tools: %s' % exc)
        return subs
except Exception as _abk_exc:
    xbmc.log('[plugin.video.youtube] ABK subtitle language not loaded (router): %s' % _abk_exc, xbmc.LOGWARNING)
"""
_YT_SUBS_PLAYBACK_HOOK = '\n\n' + _YT_SUBS_MARK + """
# As the video starts: subtitles off for an Arabic one, else on in Arabic / English (chosen in router.py).
try:
    if '_abk_SubtitlesOn' in globals():  # hooked twice: keep the first one
        raise NameError('already hooked')
    _abk_SubtitlesOn = SubtitlesOn
    _abk_subs_done = {'at': None}

    def _abk_on_start(self):
        window = xbmcgui.Window(10000)
        try:
            plan = json.loads(window.getProperty('youtube.abk_subs') or '{}')
        except ValueError:
            plan = {}
        if not plan or window.getProperty('youtube.preview'):
            return _abk_SubtitlesOn.onAVStarted(self)
        try:
            if not self.isPlayingVideo() or not _own_video(self) or not _playing(self, plan['v']):
                return _abk_SubtitlesOn.onAVStarted(self)
            if _abk_subs_done['at'] == plan['at']:
                return None  # its streams started again: what the viewer chose since stays
            _abk_subs_done['at'] = plan['at']
            streams = self.getAvailableSubtitleStreams()
            codes = {'ar': ('ar', 'ara'), 'en': ('en', 'eng')}.get(plan['lang'], ())
            index = next((i for i, name in enumerate(streams)
                          if str(name).lower().replace('_', '-').split('-')[0] in codes), None)
            if index is None:
                self.showSubtitles(False)
            else:
                self.setSubtitleStream(index)
                self.showSubtitles(True)
            kodi.log('subtitles: %s (AB Tools)' % ('off' if index is None else '%s, track %d' % (plan['lang'], index)))
        except RuntimeError:  # playback already ended
            pass
        return None

    class SubtitlesOn(_abk_SubtitlesOn):
        def onAVStarted(self):  # noqa: N802 (Kodi API)
            return _abk_on_start(self)
except Exception as _abk_exc:
    xbmc.log('[plugin.video.youtube] ABK subtitle language not loaded (playback): %s' % _abk_exc, xbmc.LOGWARNING)
"""
_YT_SUBS_SERVICE_HOOK = '\n\n' + _YT_SUBS_MARK + """
# An Arabic machine translation YouTube refuses: the video's English subtitles in its place.
try:
    if '_abk_subtitle' in globals():  # hooked twice: keep the first one
        raise NameError('already hooked')
    _abk_subtitle = _subtitle

    def _abk_translation(video_id, index, fmt):
        \"\"\"(Arabic translation or None, English track's place); None when this track isn't that translation.\"\"\"
        plan = json.loads(xbmcgui.Window(10000).getProperty('youtube.abk_subs') or '{}')
        if index != 0 or plan.get('v') != video_id or plan.get('lang') != 'ar' or not plan.get('en'):
            return None
        with open(os.path.join(kodi.TEMP_DIR, '%s.subs.json' % video_id), encoding='utf-8') as handle:
            info = json.load(handle)
        if '&tlang=' not in info['urls'][0]:
            return None
        for attempt in range(2):
            try:
                _, body = http.request(info['urls'][0], headers={'User-Agent': info.get('ua', '')}, timeout=15)
                if body.lstrip().startswith(SUBTITLE_REPLIES[fmt][1]):
                    return body, plan['en']
                break
            except http.HTTPError as exc:
                if exc.status != 429 or attempt:
                    break
                time.sleep(1.5)
        return None, plan['en']

    def _subtitle(video_id, index, fmt='vtt'):
        try:
            found = _abk_translation(video_id, index, fmt)
        except Exception as exc:
            kodi.log('subtitles: AB Tools: %s' % exc)
            found = None
        if not found:
            return _abk_subtitle(video_id, index, fmt)
        body, english = found
        if body is not None:
            return body
        kodi.log('subtitle %s: Arabic translation refused - English instead (AB Tools)' % video_id)
        return _abk_subtitle(video_id, english, fmt)
except Exception as _abk_exc:
    xbmc.log('[plugin.video.youtube] ABK subtitle language not loaded (service): %s' % _abk_exc, xbmc.LOGWARNING)
"""
PATCHES += [
    {
        'addon_id': 'plugin.video.youtube',
        'rel_path': os.path.join('resources', 'lib', 'youtube', _yt_file),
        'old': '', 'new': '',
        'already_patched_check': _YT_SUBS_MARK,
        'fallback_pattern': _YT_SUBS_TAIL,
        'fallback_repl': _yt_hook.replace('\\', '\\\\'),
        'not_found_ok': True,
        'skip_if_present': (os.path.join('resources', 'lib', 'youtube', 'text.py'),),
        'description': 'YouTube - subtitles: off in Arabic videos, else Arabic / English (%s)' % _yt_file,
    }
    for _yt_file, _yt_hook in (('router.py', _YT_SUBS_ROUTER_HOOK), ('playback.py', _YT_SUBS_PLAYBACK_HOOK),
                               ('service.py', _YT_SUBS_SERVICE_HOOK))
]


def _ensure_youtube_fonts():
    """Register / update abk_yt_* in every fontset of the active skin.
    Returns (all_present, wrote). Never raises."""
    paths = _skin_font_xmls()
    if not paths:
        return False, False
    all_present, wrote = True, False
    for path in paths:
        try:
            with open(path, 'rb') as f:
                text = f.read().decode('utf-8')
        except Exception:
            all_present = False
            continue
        if not re.search(r'<fontset\b', text):
            all_present = False
            continue
        nl = '\r\n' if '\r\n' in text else '\n'

        def _fix(m):
            open_tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
            new_inner = inner
            skin_fonts = _yt_skin_fonts(inner)
            files = _yt_fontset_files(inner, os.path.dirname(path))
            for name, bold, size, spacing in _YT_FONTS:
                if files:
                    picked = (files[1], files[2]) if bold else (files[0], '')
                else:
                    picked = _yt_pick(skin_fonts, bold, size)
                if not picked:
                    # nothing to copy: drop an old entry (IBM Plex, <=4.12.146)
                    # and let YouTube pick the skin's closest fonts itself
                    new_inner = re.sub(r'[ \t]*\r?\n?[ \t]*<font>\s*<name>\s*%s\s*</name>[\s\S]*?</font>'
                                       r'(?:<!--abk-fs:[0-9.]+-->)?' % re.escape(name), '', new_inner)
                    continue
                fname, style = picked
                block = ('%s        <font>%s            <name>%s</name>%s'
                         '            <filename>%s</filename>%s'
                         '            <size>%s</size>%s'
                         % (nl, nl, name, nl, fname, nl, size, nl))
                if style:
                    block += '            <style>%s</style>%s' % (style, nl)
                if spacing:
                    block += '            <linespacing>%s</linespacing>%s' % (spacing, nl)
                block += '        </font>'
                cur = re.search(r'[ \t]*\r?\n?[ \t]*<font>\s*<name>\s*%s\s*</name>[\s\S]*?</font>'
                                r'(?:<!--abk-fs:[0-9.]+-->)?' % re.escape(name), new_inner)
                if cur:
                    have_file = re.search(r'<filename>\s*([^<]*?)\s*</filename>', cur.group(0))
                    have_size = re.search(r'<size>\s*([0-9.]+)\s*</size>(?:<!--abk-fs:([0-9.]+)-->)?',
                                          cur.group(0))
                    have_ls = re.search(r'<linespacing>\s*([^<]*?)\s*</linespacing>', cur.group(0))
                    orig = (have_size.group(2) or have_size.group(1)) if have_size else ''
                    have_st = re.search(r'<style>\s*([^<]*?)\s*</style>', cur.group(0))
                    if (have_file and have_file.group(1) == fname and orig == size
                            and (have_ls.group(1) if have_ls else '') == spacing
                            and (have_st.group(1) if have_st else '') == style):
                        continue        # keep it: Font Size may have scaled its <size>
                    new_inner = new_inner[:cur.start()] + new_inner[cur.end():]
                new_inner = block + new_inner
            return open_tag + new_inner + close_tag

        new = re.sub(r'(<fontset\b[^>]*>)(.*?)(</fontset>)', _fix, text, flags=re.S)
        for name, _f, _s, _l in _YT_FONTS:
            if len(re.findall(r'<name>\s*%s\s*</name>' % name, new)) < \
                    len(re.findall(r'<fontset\b', new)):
                all_present = False
        if new != text:
            try:
                tmp = path + '.abk_tmp'
                with open(tmp, 'wb') as f:
                    f.write(new.encode('utf-8'))
                os.replace(tmp, path)
                wrote = True
                _log('YouTube TV fonts registered in %s' % path)
            except Exception as e:
                _log('YouTube TV fonts: cannot write %s: %s' % (path, e), xbmc.LOGWARNING)
                all_present = False
    return all_present, wrote


def _cleanup_retired_tinyppi(addon_path):
    """Remove what retired TinyPPI patches left in the add-on: the PPI AF3 Home
    publisher (home_publish.py + its monitor.py hook, <=3.2.39).

    _ALLOW_NON_COREELEC is deliberately NOT touched: the TinyPPI build on the
    ABUKARIM repos (for non-CE22 boxes) ships with it set to True."""
    out = []
    hp = os.path.join(addon_path, 'resources', 'lib', 'info', 'home_publish.py')
    if os.path.isfile(hp):
        try:
            os.remove(hp)
            out.append((True, '[script.tinyppi] Patched OK: retired PPI AF3 '
                              'home_publish.py removed.'))
        except OSError as e:
            out.append((False, '[script.tinyppi] could not remove home_publish.py: %s' % e))
    mon = os.path.join(addon_path, 'resources', 'lib', 'service', 'monitor.py')
    if os.path.isfile(mon):
        try:
            text = _read(mon)
            new = re.sub(r'\n[ \t]*# -- PPI AF3 Home publisher \(by ABUKARIM TOOLS\) --\n'
                         r'[ \t]*try:\n[ \t]*from info import home_publish.*?\n'
                         r'[ \t]*_abk_home_publish\.start\(monitor\)\n'
                         r'[ \t]*except Exception as _abk_exc:\n[^\n]*\n?',
                         '\n', text, flags=re.S)
            if new != text:
                _write(mon, new)
                out.append((True, '[script.tinyppi] Patched OK: retired PPI AF3 '
                                  'hook removed from monitor.py (restart Kodi).'))
        except Exception as e:
            out.append((False, '[script.tinyppi] monitor.py cleanup failed: %s' % e))
    return out


def _reconcile_tinyppi_xml(addon_path, arabic):
    """Put every TinyPPI skin XML in the Arabic or English state."""
    out = []
    use_font = False
    if arabic:
        use_font, wrote = _ensure_ppi_fonts()
        if wrote:
            _mark_skin_reload()     # Font.xml is read at skin load
            out.append((True, '[script.tinyppi] Patched OK: PPI Arabic fonts '
                              'registered in the active skin.'))
        if not use_font:
            _log('PPI Arabic: Arabic font not registered in the active skin - '
                 'overlay keeps TinyPPI fonts for now.', xbmc.LOGWARNING)
    for name in _PPI_XML_FILES:
        live = os.path.join(addon_path, _PPI_XML_DIR, name)
        orig = live + '.abk_orig'
        if not os.path.isfile(live) and not os.path.isfile(orig):
            continue                    # this TinyPPI version has no such file
        try:
            cur = _read_raw(live) if os.path.isfile(live) else ''
            base = _read_raw(orig) if os.path.isfile(orig) else ''
            cur_ok, base_ok = _ppi_xml_ok(cur), _ppi_xml_ok(base)
            if cur_ok and _PPI_AR_MARKER not in cur:
                # TinyPPI's own file (fresh install/update) - or a main overlay
                # edited in place by <=3.2.39, whose classic swap we undo here
                # (main only: the VS10 dialog files use Dialog* tokens natively).
                clean = _unclassic(cur) if name == 'script-tinyppi-main.xml' else cur
                if base != clean:
                    _write_raw(orig, clean)
                base = clean
            elif not base_ok:
                # 5.4.2: the pristine copy is missing, empty or cut off.
                base = _ppi_shipped_xml(addon_path, name)
                if not base and cur_ok:
                    # Rebuild it from ours as well as we can (':' cannot come
                    # back - reinstall TinyPPI for those).
                    base = cur.replace(_PPI_AR_MARKER + '\n', '', 1)
                    for old, new, _size in _PPI_AR_FONTS:
                        base = base.replace('<font>%s</font>' % new, '<font>%s</font>' % old)
                    _log('PPI Arabic: %s pristine copy rebuilt from the live file '
                         '(reinstall TinyPPI to get its label colons back).' % name,
                         xbmc.LOGWARNING)
                if not base:
                    # Nothing to repair it with. Without the file TinyPPI only
                    # fails to open; with the damaged one Kodi itself crashes.
                    # The damaged pristine copy stays, so the next run retries.
                    if not os.path.isfile(orig):
                        _write_raw(orig, '')
                    if os.path.isfile(live):
                        os.remove(live)
                    out.append((False, '[script.tinyppi] %s is damaged and could not be '
                                       'restored - reinstall TinyPPI.' % name))
                    continue
                _write_raw(orig, base)
            want = _ppi_arabic_xml(base, use_font) if arabic else base
            if cur != want:
                _write_raw(live, want)
                out.append((True, '[script.tinyppi] Patched OK: %s%s -> %s.'
                                  % ('' if cur_ok else 'damaged file restored: ', name,
                                     'Arabic' if arabic else 'English')))
        except Exception as e:
            out.append((False, '[script.tinyppi] %s reconcile failed: %s' % (name, e)))
    return out


def _reconcile_tinyppi():
    """One pass that leaves TinyPPI exactly in the PPI Arabic / English state.
    Returns a list of (ok, msg). Never raises."""
    results = []
    try:
        results.append(_reconcile_tinyppi_arabic())
        addon_path = (_resolve_addon_dir('script.tinyppi')
                      or os.path.join(ADDONS_DIR, 'script.tinyppi'))
        if not os.path.isdir(addon_path):
            return results
        arabic = 'tinyppi_arabic' not in _load_disabled()
        results += _reconcile_tinyppi_xml(addon_path, arabic)
        results += _cleanup_retired_tinyppi(addon_path)
    except Exception as e:
        results.append((False, '[script.tinyppi] reconcile failed: %s' % e))
    return results


# ---------------------------------------------------------------------------
# Automatic ReloadSkin (3.1.0.28)
# ---------------------------------------------------------------------------
# Kodi reads a skin's XML once, when the skin loads, so a patch written into the
# ACTIVE skin does nothing on screen until the skin is reloaded. When a write
# lands in the active skin, apply_set() drops a marker file; the callers (the
# manual "Apply Patches" run after its results dialog, the watchdog sweeps and
# the menu sweep) then call reload_skin_if_pending(), which fires ReloadSkin()
# only when it is safe: no first-run in progress, nothing playing, no modal
# dialog up. Otherwise the marker stays and the watchdog retries on its next
# poll. A marker file (not a module flag) because the service and the plugin
# run in separate interpreters.
_SKIN_RELOAD_MARKER = os.path.join(
    ADDON_DATA, 'plugin.program.abukarimtools', 'skin_reload.pending')
_FIRST_RUN_LOCK_FILE = os.path.join(
    ADDON_DATA, 'plugin.program.abukarimtools', 'first_run.lock')
_SV_DEFER_PROP = 'abk.skin_reload.sv_wait_since'   # Home window: shared by service + plugin
_SV_MAX_DEFER  = 300                                # s: never wait longer than this


def first_run_lock_active(max_age=7200):
    """5.2.26: True only while a first-run of THIS Kodi session holds the lock
    (service.py writes 'pid:<kodi pid>'). A lock left by an earlier session -
    crash, power cut, a build that shipped one - never blocks anything."""
    try:
        if time.time() - os.path.getmtime(_FIRST_RUN_LOCK_FILE) >= max_age:
            return False
        with open(_FIRST_RUN_LOCK_FILE, 'r') as f:
            return f.read().strip() == 'pid:%d' % os.getpid()
    except Exception:
        return False


def _is_active_skin(addon_id):
    try:
        return addon_id == xbmc.getSkinDir()
    except Exception:
        return False


def _mark_skin_reload():
    try:
        os.makedirs(os.path.dirname(_SKIN_RELOAD_MARKER), exist_ok=True)
        with open(_SKIN_RELOAD_MARKER, 'w') as f:
            f.write(xbmc.getSkinDir())
    except Exception as e:
        _log('Could not mark skin reload: %s' % e, xbmc.LOGWARNING)


def reload_skin_if_pending():
    """Fire ReloadSkin() if a patch wrote into the active skin and it is safe
    to do so now. Returns True if a reload was issued. Never raises."""
    try:
        if not os.path.exists(_SKIN_RELOAD_MARKER):
            return False
        try:
            with open(_SKIN_RELOAD_MARKER, 'r') as f:
                skin = f.read().strip()
        except Exception:
            skin = ''
        if skin and skin != xbmc.getSkinDir():
            # The user switched skins since; the new skin loaded fresh files.
            os.remove(_SKIN_RELOAD_MARKER)
            return False
        if first_run_lock_active():
            return False                      # never under first-run dialogs
        # 4.12.56: during playback only while the plain video shows (no OSD,
        # seek bar or dialog). Before, the reload waited for playback to end,
        # and an OSD opened in between was built from the patched XML with
        # the skin's old includes - icons and AB Tools buttons missing,
        # language labels doubled (AF3 update + playback right after, Mac
        # 2026-11-28 11:46). Kodi keeps the video playing through ReloadSkin().
        if xbmc.getCondVisibility('Player.HasMedia'):
            if not xbmc.getCondVisibility(
                    'Window.IsActive(fullscreenvideo) + !Window.IsActive(videoosd) + '
                    '!Window.IsActive(seekbar) + !Player.Seeking + !Player.Caching + '
                    '!System.HasActiveModalDialog + !Window.IsActive(busydialog) + '
                    '!Window.IsActive(busydialognocancel)'):
                return False                  # OSD / menu up: retry later
        if xbmc.getCondVisibility('System.HasActiveModalDialog | '
                                  'Window.IsActive(busydialog) | '
                                  'Window.IsActive(busydialognocancel)'):
            return False
        # 5.2.29: never under an add-on's own window (Last Played, YouTube TV,
        # a source list): ReloadSkin there crashed Kodi (2026-12-17 10:45:49).
        try:
            from resources.lib import skin_rebuild as _sr
            if _sr.addon_window_open():
                return False
        except Exception:
            pass
        # 4.10.5: never under the open AB Tools page. A ReloadSkin() there
        # rebuilds the window while its script keeps the old controls: the
        # category list still moves (skin side) but the item list on the left
        # never changes again (Arctic Zephyr Rounded, boot sweep 2026-11-18).
        # The watchdog retries once the page is closed.
        try:
            from resources.lib import settings_engine
            if settings_engine._page_open():
                return False
        except Exception:
            pass
        # 3.2.47: never reload under a running script.skinvariables build -
        # its own ReloadSkin() comes at the end; ours would cut it short.
        from resources.lib import skin_rebuild
        home = xbmcgui.Window(10000)
        reason = skin_rebuild.busy()
        if reason:
            since = home.getProperty(_SV_DEFER_PROP)
            if not since:
                home.setProperty(_SV_DEFER_PROP, str(time.time()))
                _log('Skin reload waits for script.skinvariables (%s).' % reason)
                return False
            if time.time() - float(since) < _SV_MAX_DEFER:
                return False
            _log('script.skinvariables still busy after %ds (%s) - reloading anyway.'
                 % (_SV_MAX_DEFER, reason), xbmc.LOGWARNING)
        waited = home.getProperty(_SV_DEFER_PROP) and not reason
        home.clearProperty(_SV_DEFER_PROP)
        # skinvariables wrote its files AFTER our patch => it has just reloaded
        # the skin itself, patched files included. A second reload adds nothing.
        try:
            marked = os.path.getmtime(_SKIN_RELOAD_MARKER)
        except OSError:
            marked = 0
        if marked and skin_rebuild.last_generated_write() > marked:
            os.remove(_SKIN_RELOAD_MARKER)
            _log('script.skinvariables already reloaded the skin after the patch '
                 '- no extra reload.')
            return False
        os.remove(_SKIN_RELOAD_MARKER)
        if waited:
            _log('script.skinvariables finished - reloading skin now.')
        # 4.12.70: a Lucent colour theme to restore after an AF3 update -
        # setting it reloads the skin, so it replaces our ReloadSkin().
        try:
            from resources.lib import lucent_keep
            want = lucent_keep.take_pending_colors()
            if want and lucent_keep.apply_colors(want):
                _log('Patched files in the active skin changed - colour theme '
                     'restored (%s), Kodi reloads the skin.' % want)
                return True
        except Exception as e:
            _log('Lucent colour restore failed: %s' % e, xbmc.LOGWARNING)
        _log('Patched files in the active skin changed - reloading skin.')
        xbmc.executebuiltin('ReloadSkin()')
        return True
    except Exception as e:
        _log('Skin reload check failed: %s' % e, xbmc.LOGWARNING)
        return False


def _revert_search(wanted=None):
    from resources.lib import lucent_sources
    for profile in ('redlight_search', 'pov_search', 'betterpov_search', 'umbrella_search', 'dexhub_search'):
        aid = lucent_sources.SPECS[profile]['addon_id']
        if wanted is not None and aid not in wanted:
            continue
        addon_path = _resolve_addon_dir(aid)
        if addon_path:
            try:
                res = lucent_sources.revert(addon_path, profile)
            except Exception as e:
                res = (False, '[%s] Search All bridge revert failed: %s' % (aid, e))
            if res:
                yield res
    if wanted is None or 'plugin.video.themoviedb.helper' in wanted:
        player = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                              'plugin.video.themoviedb.helper', AB_SEARCH_PLAYER)
        if os.path.isfile(player):
            try:
                os.remove(player)
                yield True, '[plugin.video.themoviedb.helper] Patched OK (reverted, toggle off): AB Search All player removed'
            except Exception as e:
                yield False, '[plugin.video.themoviedb.helper] could not remove %s: %s' % (AB_SEARCH_PLAYER, e)


def _revert_disabled(addon_ids=None):
    """Undo entries that carry 'revert_when_off' = (patched, stock) when their
    toggle is DISABLED. Plain one-shot string swap; yields (ok, msg)."""
    wanted = set(addon_ids) if addon_ids else None
    # Lucent theme (Toggles menu, per add-on): put the stock windows back and
    # remove the hooks for every add-on whose switch is off.
    from resources.lib import lucent_sources
    for aid, profile in lucent_sources.PROFILE_OF.items():
        if wanted is not None and aid not in wanted:
            continue
        if _feature_on('lucent_' + profile):
            continue
        addon_path = _resolve_addon_dir(aid)
        if not addon_path:
            continue
        try:
            res = lucent_sources.revert(addon_path, profile)
        except Exception as e:
            res = (False, '[%s] Glass theme revert failed: %s' % (aid, e))
        if res:
            yield res
    # Search All off: Red Light bridge out, TMDbHelper player file removed
    if not _feature_on('ab_search'):
        for res in _revert_search(wanted):
            yield res
    disabled = _load_disabled()
    if not disabled:
        return
    for patch in _all_patches():
        pair = patch.get('revert_when_off')
        rx = patch.get('revert_regex')
        if not (pair or rx) or _toggle_of(patch) not in disabled:
            continue
        if wanted is not None and patch['addon_id'] not in wanted:
            continue
        addon_path = _resolve_addon_dir(patch['addon_id'])
        if patch.get('base') == 'addon_data':
            addon_path = os.path.join(ADDON_DATA, patch['addon_id'])
        if not addon_path:
            continue
        target = os.path.join(addon_path, patch['rel_path'])
        if not os.path.isfile(target):
            continue
        try:
            content = _read(target)
            if rx:
                # 4.6.30: revert_regex = [(pattern, repl), ...] - takes out
                # inserted lines whatever the line endings / prefix were
                new_content = content
                for _pat, _rep in rx:
                    new_content = re.sub(_pat, _rep, new_content)
                if new_content == content:
                    continue
                _write(target, new_content)
            else:
                if pair[0] not in content:
                    continue
                _write(target, content.replace(pair[0], pair[1], 1))
            if patch.get('rescan_addons'):
                _RESCAN_PENDING[0] = True
            yield True, '[%s] Patched OK (reverted, toggle off): %s' % (
                patch['addon_id'], patch['description'])
        except Exception as e:
            yield False, '[%s] Revert failed: %s' % (patch['addon_id'], e)


_RESCAN_PENDING = [False]


# 4.8.10: TMDbHelper playback settings forced by AB Tools (id -> value).
TMDBH_FORCED_SETTINGS = (
    ('only_resolve_strm', 'true'),   # Resolve library STRM only
    ('dummy_duration',    '0.1'),    # Dummy duration (s)
    ('dummy_delay',       '1.5'),    # Resolve delay (s)
)


# 4.12.128: BetterPOV must not take over Kodi's start. Its auto-start (on by
# default, and switched on once by its own migration) opened BetterPOV's Home
# over the skin at every boot, with a splash in front. migrated.autostart_on
# is set too, so that migration never switches it back on.
BETTERPOV_FORCED_SETTINGS = (
    ('auto_start_pov',        'false'),
    ('migrated.autostart_on', 'true'),
)


def _force_settings(aid, pairs):
    """Set (id, value) pairs through Kodi's own settings store.

    Yields (ok, msg, wrote). One xbmcaddon.Addon() call, made only when the
    add-on is installed in the standard addons/ folder (no registry lookup),
    and setSetting only for values that differ.
    """
    if not os.path.isdir(os.path.join(ADDONS_DIR, aid)):
        return
    try:
        import xbmcaddon
        ad = xbmcaddon.Addon(aid)
    except Exception as e:
        yield False, '[%s] forced settings: %s' % (aid, e), False
        return
    for sid, val in pairs:
        try:
            cur = (ad.getSetting(sid) or '').strip()
            if cur.lower() == val.lower():
                yield True, '[%s] Setting %s already %s – skipping.' % (aid, sid, val), False
                continue
            ad.setSetting(sid, val)
            yield True, '[%s] Setting forced: %s = %s (was %s)' % (aid, sid, val, cur or 'empty'), True
        except Exception as e:
            yield False, '[%s] Setting %s: %s' % (aid, sid, e), False


def _force_tmdbh_settings():
    return _force_settings('plugin.video.themoviedb.helper', TMDBH_FORCED_SETTINGS)


def force_betterpov_settings():
    return _force_settings('plugin.video.betterpov', BETTERPOV_FORCED_SETTINGS)


# 4.12.37: one patch run at a time across every AB Tools process. The boot
# sweep (service) and the menu self-heal (its own RunPlugin interpreter) ran
# side by side at boot - two 434-entry passes over the same files while Home
# was still loading its widgets (log 2026-11-24 07:28:42). Home-window
# properties are shared by all Python interpreters in this Kodi, so they serve
# as the lock; a holder older than _RUN_LOCK_STALE is a crashed run.
_RUN_LOCK_PROP  = 'abukarimtools.patch.running'
_RUN_LAST_PROP  = 'abukarimtools.patch.last'
_RUN_LOCK_STALE = 300
_RUN_LOCK_WAIT  = 180
_RUN_HELD       = [False]


def _run_lock_holder():
    try:
        raw = xbmcgui.Window(10000).getProperty(_RUN_LOCK_PROP)
        token, ts = raw.rsplit('@', 1)
        if time.time() - float(ts) < _RUN_LOCK_STALE:
            return token
    except Exception:
        pass
    return ''


def patch_run_active():
    """True while another process is in the middle of a patch run."""
    return bool(_run_lock_holder())


def last_run_age():
    """Seconds since the last patch run finished (any process), or None."""
    try:
        return time.time() - float(xbmcgui.Window(10000).getProperty(_RUN_LAST_PROP))
    except Exception:
        return None


def _acquire_run_lock():
    token = 'run-%d-%d' % (int(time.time() * 1000), id(object()))
    mon = xbmc.Monitor()
    waited = 0.0
    while waited < _RUN_LOCK_WAIT:
        if not _run_lock_holder():
            home = xbmcgui.Window(10000)
            home.setProperty(_RUN_LOCK_PROP, '%s@%f' % (token, time.time()))
            # get/set are not atomic across interpreters: re-read after a
            # moment and back off if another process wrote over us
            if mon.waitForAbort(0.05):
                return None
            if _run_lock_holder() == token:
                return token
        if waited == 0.0:
            _log('Another patch run is in progress - waiting for it.')
        if mon.waitForAbort(0.5):
            return None
        waited += 0.5
    _log('Patch run lock still held after %ds - running anyway.' % _RUN_LOCK_WAIT,
         xbmc.LOGWARNING)
    return token


def _release_run_lock(token):
    try:
        home = xbmcgui.Window(10000)
        if _run_lock_holder() in (token, ''):
            home.clearProperty(_RUN_LOCK_PROP)
        home.setProperty(_RUN_LAST_PROP, '%f' % time.time())
    except Exception:
        pass


def apply_set(group=None, addon_ids=None):
    """Serialised entry point for _apply_set (see _RUN_LOCK_PROP)."""
    if _RUN_HELD[0]:                        # re-entered from inside a run
        return _apply_set(group=group, addon_ids=addon_ids)
    token = _acquire_run_lock()
    if token is None:                       # Kodi is shutting down
        return 0, 0, 0, []
    _RUN_HELD[0] = True
    try:
        return _apply_set(group=group, addon_ids=addon_ids)
    finally:
        _RUN_HELD[0] = False
        _release_run_lock(token)


def _apply_set(group=None, addon_ids=None):
    """Silent patch core — no dialogs, safe to call from the service thread.

    Returns (succeeded, failed, changed, results) where `changed` counts only
    the entries that actually WROTE something this pass. Entries that were
    already patched are counted as succeeded but not as changed, so a caller
    can tell "nothing to do" from "an update wiped the patches and we just
    put them back".
    """
    _audit_sentinels()
    _log('Starting patch run … (group=%s, ids=%s)'
         % (group or 'default', ','.join(addon_ids) if addon_ids else 'all'))

    results   = []
    succeeded = 0
    failed    = 0
    changed   = 0

    # Reconcile the TinyPPI Arabic language folder to match the tinyppi_arabic
    # toggle STATE (handles both enable and disable; see _reconcile_tinyppi_arabic).
    # When TinyPPI is in scope, or the ACTIVE skin is (3.2.56): the PPI Arabic
    # fonts live in the active skin's Font.xml, which every skin update wipes.
    # A skin-only watchdog run used to leave them out, so the next full sweep
    # wrote them and reloaded the skin a second time.
    _scope = set(addon_ids or ())
    if (not addon_ids or 'script.tinyppi' in _scope
            or any(_is_active_skin(a) for a in _scope)):
        for ok, msg in _reconcile_tinyppi():
            _log(msg)
            results.append((ok, msg))
            if ok:
                succeeded += 1
                if ('Patched OK' in msg) or ('File injected OK' in msg):
                    changed += 1
            else:
                failed += 1

    # 4.12.151: Font & Size - the chosen font becomes the active skin's
    # Default fontset. EARLY, so the per-fontset font patches below (Search
    # All, YouTube TV, ...) read the new font_regular of Default in this pass.
    if not addon_ids or any(_is_active_skin(a) for a in _scope):
        try:
            from resources.lib import font_face
            ok, msg, wrote = font_face.reconcile()
        except Exception as e:
            ok, msg, wrote = False, '[font] %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
        else:
            failed += 1
        if wrote:
            changed += 1
            _mark_skin_reload()

    for ok, msg in _revert_disabled(addon_ids):
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            changed += 1
        else:
            failed += 1

    for _n, patch in enumerate(_select(group, addon_ids), 1):
        # Numbered trace (DEBUG since 3.1.0.15) so Kodi's duplicate-message filter
        # (which swallows identical consecutive lines like the three dexworld
        # "Already patched" results) can't hide where a sweep stops.
        _trace('#%02d BEGIN %s -> %s' % (_n, patch['addon_id'], patch.get('rel_path')))
        ok, msg = _apply_patch(patch)
        if ok and patch.get('once') and 'Applied once already' not in msg \
                and 'not present' not in msg and 'not applicable' not in msg:
            from resources.lib import remote_patches
            remote_patches.mark_once(patch)
        _trace('#%02d END   %s' % (_n, msg))
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            # Count ONLY genuine writes. Every real write message carries
            # 'Patched OK' or 'File injected OK'; every no-op/skip does not
            # ('Already patched', 'Already present', 'Native support present
            # … skipping', optional 'not present – skipping'). The old
            # "'Already' not in msg" test mis-counted those skip messages as
            # writes, so a settled box reported "3 written" every sweep and the
            # watchdog popped a false 're-applied' toast.
            if ('Patched OK' in msg) or ('File injected OK' in msg):
                changed += 1
                if patch.get('rescan_addons'):
                    _RESCAN_PENDING[0] = True
                # 4.8.23: 'no_skin_reload' - a file the skin engine does not
                # cache (a script window XML is read when the window opens)
                if _is_active_skin(patch['addon_id']) and not patch.get('no_skin_reload'):
                    _mark_skin_reload()
        else:
            failed += 1


    # 4.12.22: AF3 static widget targets in EVERY generated include file
    # (skin users, any GUI-window info) - see af3_static_targets.py.
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import af3_static_targets
            ok, msg, wrote = af3_static_targets.apply()
        except Exception as e:
            ok, msg, wrote = False, '[skin.arctic.fuse.3] static targets crashed: %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            if wrote:
                changed += 1
                if _is_active_skin('skin.arctic.fuse.3'):
                    _mark_skin_reload()
        else:
            failed += 1

    # 4.12.81: the add-on tab hubs (1975 YouTube / 1976 Dex Hub) back in AF3
    # after a skin update, like a patch - see addon_tabs.py.
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import addon_tabs
            ok, msg, wrote = addon_tabs.patcher_entry()
        except Exception as e:
            ok, msg, wrote = False, '[skin.arctic.fuse.3] add-on tabs crashed: %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            if wrote:
                changed += 1
                try:
                    from resources.lib import skin_rebuild
                    skin_rebuild.force('skin.arctic.fuse.3')
                except Exception:
                    pass
                if _is_active_skin('skin.arctic.fuse.3'):
                    _mark_skin_reload()
        else:
            failed += 1

    # 5.2.17: AF3 hub rows with a Stacked row under them - both rows rise
    # when the parent is focused, the parent hides when the stacked row is -
    # see af3_stack_rows.py. Generator files changed -> menus rebuilt.
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import af3_stack_rows
            ok, msg, wrote, regen = af3_stack_rows.apply()
        except Exception as e:
            ok, msg, wrote, regen = False, '[skin.arctic.fuse.3] stacked rows crashed: %s' % e, False, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            if wrote:
                changed += 1
                if regen:
                    try:
                        from resources.lib import skin_rebuild
                        skin_rebuild.force('skin.arctic.fuse.3')
                    except Exception:
                        pass
                if _is_active_skin('skin.arctic.fuse.3'):
                    _mark_skin_reload()
        else:
            failed += 1

    # 4.12.83: Dex Hub's DexWorld tab back in after a Dex Hub update, like a
    # patch, while its switch is on - see dexhub_dexworld_tab.py.
    if not addon_ids or 'plugin.video.dexhub' in _scope:
        try:
            from resources.lib import dexhub_dexworld_tab
            ok, msg, wrote = dexhub_dexworld_tab.patcher_entry()
        except Exception as e:
            ok, msg, wrote = False, '[plugin.video.dexhub] DexWorld tab crashed: %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            if wrote:
                changed += 1
        else:
            failed += 1

    # 4.12.70: Lucent interface state (bools, glass, colour theme) back after
    # an AF3 update, like a patch - see lucent_keep.py. After the AF3 entries
    # above, so the colour theme files are in the skin before it is restored.
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import lucent_keep
            ok, msg, wrote = lucent_keep.reconcile()
        except Exception as e:
            ok, msg, wrote = False, '[skin.arctic.fuse.3] Lucent keep crashed: %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
            if wrote:
                changed += 1
        else:
            failed += 1

    # 4.8.10: forced TMDbHelper playback settings - in Kodi's memory too.
    # The settings.xml entries above fix the files, but Kodi already holds
    # TMDbHelper's settings in memory (its service starts before the boot
    # sweep) and writes them back over the file on its next save.
    _forced = []
    if not addon_ids or 'plugin.video.themoviedb.helper' in _scope:
        _forced.append(_force_tmdbh_settings())
    if not addon_ids or 'plugin.video.betterpov' in _scope:
        _forced.append(force_betterpov_settings())
    for _gen in _forced:
        for ok, msg, wrote in _gen:
            _log(msg)
            results.append((ok, msg))
            if ok:
                succeeded += 1
                if wrote:
                    changed += 1
            else:
                failed += 1

    # 4.12.168: AF3 Hub Positions (Home screen > Hub Positions) - lists in
    # home_hubs.xml + the hub include sites of Includes_Home.xml
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import af3_hubside
            ok, msg, wrote = af3_hubside.reconcile(_resolve_addon_dir('skin.arctic.fuse.3'))
        except Exception as e:
            ok, msg, wrote = False, '[hub positions] %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
        else:
            failed += 1
        if wrote:
            changed += 1
            if _is_active_skin('skin.arctic.fuse.3'):
                _mark_skin_reload()

    # 4.7.41: AF3 plot text size (Toggles > AF3: Plot Text Size) on the
    # Vertical Plot call sites the loop above wrote (or a skin update reset)
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import af3_plotsize
            ok, msg, wrote, _sites = af3_plotsize.reconcile(_resolve_addon_dir('skin.arctic.fuse.3'))
        except Exception as e:
            ok, msg, wrote = False, '[plot size] %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
        else:
            failed += 1
        if wrote:
            changed += 1
            if _is_active_skin('skin.arctic.fuse.3'):
                _mark_skin_reload()

    # 4.8.68: AF3 OSD Flags Style (FR-Badges styles) on Flags_Badge_Directory
    if not addon_ids or 'skin.arctic.fuse.3' in _scope:
        try:
            from resources.lib import af3_flagstyle
            ok, msg, wrote = af3_flagstyle.reconcile(_resolve_addon_dir('skin.arctic.fuse.3'))
        except Exception as e:
            ok, msg, wrote = False, '[flag style] %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
        else:
            failed += 1
        if wrote:
            changed += 1
            if _is_active_skin('skin.arctic.fuse.3'):
                _mark_skin_reload()

    # 4.7.7: Search All's own fixed-size fonts in the active skin (before the
    # Font Size pass, so the chosen mode scales them like every other font).
    if not addon_ids or any(_is_active_skin(a) for a in _scope):
        try:
            present, wrote = _ensure_search_fonts()
            msg = ('[Search All fonts] registered in the active skin.' if wrote else
                   '[Search All fonts] present.' if present else
                   '[Search All fonts] not registered (skin fonts not writable) - skin sizes used.')
        except Exception as e:
            present, wrote, msg = False, False, '[Search All fonts] %s' % e
        _log(msg)
        if wrote:
            changed += 1
            _mark_skin_reload()

    # 4.12.111: the YouTube TV window's own fonts (4.12.147: the skin's typeface),
    # also before the Font Size pass.
    if (not addon_ids or any(_is_active_skin(a) for a in _scope)
            or 'plugin.video.youtube' in (addon_ids or ())) \
            and xbmc.getCondVisibility('System.HasAddon(plugin.video.youtube)'):
        try:
            present, wrote = _ensure_youtube_fonts()
            msg = ('[YouTube TV fonts] registered in the active skin.' if wrote else
                   '[YouTube TV fonts] present.' if present else
                   '[YouTube TV fonts] not registered (skin fonts not writable) - skin fonts used.')
        except Exception as e:
            present, wrote, msg = False, False, '[YouTube TV fonts] %s' % e
        _log(msg)
        if wrote:
            changed += 1
            _mark_skin_reload()

    # 3.4.6: Font Size mode (original / +5% / -5%) - LAST, so font blocks the
    # patches above just added to the skin get scaled in the same pass. A skin
    # update brings stock sizes back; this puts the chosen mode back on.
    if not addon_ids or any(_is_active_skin(a) for a in _scope):
        try:
            from resources.lib import font_scale
            ok, msg, wrote = font_scale.reconcile()
        except Exception as e:
            ok, msg, wrote = False, '[font size] %s' % e, False
        _log(msg)
        results.append((ok, msg))
        if ok:
            succeeded += 1
        else:
            failed += 1
        if wrote:
            changed += 1
            _mark_skin_reload()

    # 3.4.26: an addon.xml changed ('rescan_addons') - Kodi only reads
    # addon.xml when it scans, so ask for a rescan now instead of a restart.
    if _RESCAN_PENDING[0]:
        _RESCAN_PENDING[0] = False
        _log('addon.xml changed - UpdateLocalAddons.')
        xbmc.executebuiltin('UpdateLocalAddons')

    _log('Patch run complete: %d OK, %d failed, %d written.'
         % (succeeded, failed, changed))
    return succeeded, failed, changed, results


def _choose_toggles():
    """Show the toggle checklist and persist the choice.

    Returns True to proceed with patching, False if the user cancelled. Only
    toggles whose add-on is installed are shown, so the list never offers a
    group that can't do anything. The checklist is pre-ticked from the saved
    state (a toggle with no saved state defaults to ON).
    """
    disabled = _load_disabled()

    # Which add-ons are actually present, so we only show usable toggles.
    all_patches = _all_patches()
    present = set()
    for patch in all_patches:
        if _resolve_addon_dir(patch['addon_id']):
            present.add(patch['addon_id'])

    toggle_has_installed = set()
    for patch in all_patches:
        tid = _toggle_of(patch)
        if tid and patch['addon_id'] in present:
            toggle_has_installed.add(tid)

    shown = [(tid, label) for tid, label in _toggle_groups()
             if tid in toggle_has_installed]

    # No installed add-on maps to any toggle: nothing to choose, just proceed
    # (the always-on fixes and any present grouped patches still apply).
    if not shown:
        return True

    # 3.2.23: a list of on/off switches (toggle art) instead of checkboxes;
    # picking a row flips it, "Done - apply" runs the patches.
    from resources.lib import toggle_ui
    from resources.lib.i18n import T
    states = toggle_ui.switch_list(
        '%s – choose what to patch' % ADDON_NAME,
        [(tid, label, tid not in disabled) for tid, label in shown],
        confirm_back=(T(30750), T(30751), T(30752)))

    # Back (or "Discard") -> abort the whole run, leave saved toggles untouched.
    if states is None:
        _log('Toggle checklist closed without saving - nothing changed.')
        return None

    # Toggles not shown (add-on absent) keep their previous state so a temporary
    # uninstall doesn't silently flip them.
    new_disabled = set(disabled)
    for tid, on in states.items():
        if on:
            new_disabled.discard(tid)
        else:
            new_disabled.add(tid)
    flipped = new_disabled ^ disabled
    if _save_disabled(new_disabled):
        _log('Toggles saved: off=%s%s' % (
            ','.join(sorted(new_disabled)) or 'none',
            ' (changed: %s)' % ','.join(sorted(flipped)) if flipped else ''))
    return flipped


def run(group=None, addon_ids=None):
    """Entry point called from default.py router ("Apply Patches").

    The toggle checklist is a MANDATORY pre-step: it always runs first, and the
    user's choice decides which grouped patches get applied. Always-on stability
    fixes apply regardless. Cancelling the checklist aborts the run entirely.

    addon_ids=[...] still narrows to specific add-ons (used by callers that want
    a one-off re-apply); the toggle filter in _select() applies on top of it.
    """
    if _choose_toggles() is None:
        return  # user cancelled the checklist

    succeeded, failed, _changed, results = apply_set(group, addon_ids=addon_ids)

    # 4.12.84: the add-on's name stays on each line (it was cut, so the list
    # read "Already patched - skipping." over and over), plain marks the skin
    # fonts have (the check marks showed as NO GLYPH boxes)
    lines = []
    for ok, msg in results:
        icon = '[COLOR lime]OK[/COLOR]' if ok else '[COLOR red]X[/COLOR]'
        m = re.match(r'^\[(.*?)\]\s*(.*)$', msg, re.S)
        display = ('[B]%s[/B]  %s' % (m.group(1), m.group(2))) if m else msg
        lines.append('%s  %s' % (icon, display))

    disabled = _load_disabled()
    summary = '[B]Patch Results[/B][CR][CR]' + '[CR]'.join(lines)
    summary += '[CR][CR]%d succeeded,  %d failed.' % (succeeded, failed)
    if disabled:
        labels = dict(_toggle_groups())
        off = ', '.join(labels[t] for t in sorted(disabled) if t in labels)
        if off:
            summary += '[CR]Disabled: %s' % off

    # 4.12.84: a text viewer, so a long list scrolls (DIALOG.ok cut it off)
    DIALOG.textviewer(ADDON_NAME, summary)
    reload_skin_if_pending()

