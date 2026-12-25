# toolchanger_keep_error.py
#
# Keeps klipper-toolchanger(-easy) in its 'error' state when a G-code command
# error is raised, so a failed tool pickup during a print ends in a PAUSE
# instead of a CANCEL.
#
# Why: when VERIFY_TOOL_DETECTED fails, the toolchanger sets status='error',
# runs error_gcode (which PAUSEs), then raises to abort the pickup.
# select_tool() is written to swallow that error *if status is still 'error'*.
# But Klipper fires the "gcode:command_error" event the moment the error is
# raised, and the toolchanger's own handler resets status to 'uninitialized'.
# By the time select_tool() checks, the status is no longer 'error', so it
# re-raises. The error leaves the T<n> line of the print file, and
# [virtual_sdcard] on_error_gcode (CANCEL_PRINT) cancels the print.
#
# This module wraps that handler: while the toolchanger is in 'error' (a
# failure its error_gcode already handled), the reset is skipped. Every other
# command error behaves exactly as before. Recovery is unchanged: RESUME /
# TC_RECOVER / INITIALIZE_TOOLCHANGER re-initialize from 'error'.
#
# Install:
#   1. Copy to ~/printer_data/config/extras/toolchanger_keep_error.py (or
#      anywhere you keep your own files), then symlink it into Klipper:
#        ln -sf ~/printer_data/config/extras/toolchanger_keep_error.py \
#               ~/klipper/klippy/extras/toolchanger_keep_error.py
#   2. Add to printer.cfg (anywhere after the toolchanger include):
#        [toolchanger_keep_error]
#   3. FIRMWARE_RESTART. The log shows
#        "toolchanger_keep_error: guarding toolchanger command_error handler"

import logging

EVENT = 'gcode:command_error'


class ToolchangerKeepError:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.printer.register_event_handler('klippy:connect',
                                            self._handle_connect)

    def _handle_connect(self):
        tc = self.printer.lookup_object('toolchanger', None)
        if tc is None or not hasattr(tc, '_handle_command_error'):
            logging.warning("toolchanger_keep_error: no toolchanger "
                            "command_error handler found - doing nothing")
            return
        handlers = self.printer.event_handlers.get(EVENT, [])
        orig = tc._handle_command_error

        def guarded(*args):
            if getattr(tc, 'status', None) == 'error':
                # error_gcode already handled it (e.g. paused the print);
                # keep 'error' so select_tool() can finish without re-raising
                return
            return orig(*args)

        replaced = 0
        for i, cb in enumerate(handlers):
            if cb == orig:
                handlers[i] = guarded
                replaced += 1
        if replaced:
            logging.info("toolchanger_keep_error: guarding toolchanger "
                         "command_error handler")
        else:
            logging.warning("toolchanger_keep_error: toolchanger handler not "
                            "registered for %s - doing nothing", EVENT)


def load_config(config):
    return ToolchangerKeepError(config)
