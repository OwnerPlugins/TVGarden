#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TV Garden Plugin - Update Manager
Centralized update functions using existing updater.py
"""
from time import time

from Screens.MessageBox import MessageBox

from .updater import PluginUpdater
from .config import get_config
from ..helpers import log
from .. import _, PLUGIN_VERSION


class UpdateManager:
    """Centralized update manager using existing PluginUpdater"""

    @staticmethod
    def check_for_updates(session, status_label=None):
        """Check for updates - unified function for both plugin and settings"""
        log.debug(
            "UpdateManager.check_for_updates called",
            module="UpdateManager")

        if status_label:
            status_label.setText(_("Checking for updates..."))

        try:
            updater = PluginUpdater()
            log.debug(
                "PluginUpdater created successfully",
                module="UpdateManager")

            def update_callback(result):
                log.debug(
                    "update_callback received result: %s" %
                    result, module="UpdateManager")

                if result is None:
                    if status_label:
                        status_label.setText(_("Update check failed"))
                    session.open(
                        MessageBox,
                        _("Could not check for updates. Check internet connection."),
                        MessageBox.TYPE_ERROR)

                elif result:
                    if status_label:
                        status_label.setText(_("Update available!"))
                    UpdateManager.ask_to_update(session, status_label, updater)

                else:
                    if status_label:
                        status_label.setText(_("Plugin is up to date"))
                    session.open(MessageBox,
                                 _("You have the latest version of TVGarden."),
                                 MessageBox.TYPE_INFO)

            log.debug("Calling updater.check_update()", module="UpdateManager")
            updater.check_update(update_callback)

        except Exception as e:
            log.debug(
                "Error in check_for_updates: %s" %
                str(e), module="UpdateManager")
            if status_label:
                status_label.setText(_("Update check error"))
            session.open(MessageBox,
                         _("Could not check for updates: %s") % str(e),
                         MessageBox.TYPE_ERROR)

    @staticmethod
    def auto_check(screen):
        """
        Silent check when the plugin opens, at most once a day.
        Nothing is shown without network or without a new version.
        """
        config = get_config()
        if not config.get("notify_on_update", True):
            return
        passed = int(time()) - int(config.get("last_update_check", 0) or 0)
        if 0 <= passed < 86400:
            return

        updater = PluginUpdater()

        def checked(result):
            if result is None:
                return      # no network: try again at the next opening
            if result:
                UpdateManager._ask_when_visible(screen, updater)
            else:
                config.set("last_update_check", int(time()))

        updater.check_update(checked)

    @staticmethod
    def _ask_when_visible(screen, updater, tries=0):
        """Ask only while the main menu is in front, never over the player"""
        if getattr(screen, "screen_closed", False):
            return
        if screen.session.current_dialog is screen and getattr(
                screen, "execing", False):
            get_config().set("last_update_check", int(time()))
            UpdateManager.ask_to_update(
                screen.session, screen["status"], updater, default=False)
            return
        if tries < 30:      # one minute, then at the next opening
            from twisted.internet import reactor
            reactor.callLater(
                2,
                UpdateManager._ask_when_visible,
                screen,
                updater,
                tries + 1)

    @staticmethod
    def ask_to_update(
            session,
            status_label=None,
            updater=None,
            default=True):
        """Ask user if they want to update"""
        if updater is None:
            updater = PluginUpdater()

        def update_confirmed(result):
            log.debug(
                "User update confirmation: %s" %
                result, module="UpdateManager")
            if result:
                UpdateManager.perform_update(session, status_label, updater)
            elif status_label:
                status_label.setText(_("Update cancelled"))

        if updater.latest_version:
            message = _("New version %s available (installed: %s).") % (
                updater.latest_version, PLUGIN_VERSION)
        else:
            message = _("Update available!")
        if updater.latest_changelog:
            message += "\n\n" + updater.latest_changelog[:400]
        message += "\n\n" + _("Update now?")
        session.openWithCallback(update_confirmed,
                                 MessageBox,
                                 message,
                                 MessageBox.TYPE_YESNO,
                                 default=default)

    @staticmethod
    def perform_update(session, status_label=None, updater=None):
        """Perform the update"""
        if updater is None:
            updater = PluginUpdater()

        def update_progress(success, message):
            log.debug("Update progress: success=%s, message=%s" %
                      (success, message), module="UpdateManager")
            if success:
                if status_label:
                    status_label.setText(_("Update successful!"))

                restart_msg = _(
                    "%s\n\nRestart Enigma2 now for changes to take effect.") % message
                session.openWithCallback(
                    lambda result: UpdateManager.restart_enigma2(session, result),
                    MessageBox,
                    restart_msg,
                    MessageBox.TYPE_YESNO
                )
            else:
                if status_label:
                    status_label.setText(_("Update failed"))
                session.open(MessageBox,
                             message,
                             MessageBox.TYPE_ERROR)

        if status_label:
            status_label.setText(_("Updating plugin... Please wait"))

        log.debug("Starting download_update()", module="UpdateManager")
        updater.download_update(update_progress)

    @staticmethod
    def restart_enigma2(session, result):
        """Restart Enigma2 if user confirms"""
        log.debug(
            "Restart Enigma2 confirmation: %s" %
            result, module="UpdateManager")
        if result:
            try:
                from enigma import quitMainloop
                quitMainloop(3)  # 3 = Restart Enigma2
                log.debug("Enigma2 restart initiated", module="UpdateManager")
            except Exception as e:
                log.error(
                    "Failed to restart Enigma2: %s" %
                    e, module="UpdateManager")
                session.open(MessageBox,
                             _("Please restart Enigma2 manually."),
                             MessageBox.TYPE_INFO)
