#! /usr/bin/env python
# -*- Mode: Python -*-
# -*- coding: utf-8 -*-

'''

LightWave3D command to copy and paste selected mesh elements via external 
clipboard using Python script.

Copyright (C) 2025 Yoshiaki Tazaki All Rights Reserved

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
'''

__author__     = "Yoshiaki Tazaki"
__date__       = "December 19, 2025"
__copyright__  = "Copyright (C) 2025 Yoshiaki Tazaki"
__version__    = "1.0"
__maintainer__ = "Yoshiaki Tazaki"
__email__      = "tazee@mac.com"
__status__     = "Copy and Paste mesh elements via external clipboard"
__lwver__      = "2024"

try:
  import lwsdk
except ImportError:
    raise Exception("The LightWave Python module could not be loaded.")

import clipboard

class ClipboardCommand(lwsdk.ICommandSequence):

    def __init__(self, context):
        print("ClipboardCommand: initializing")
        super(ClipboardCommand, self).__init__()

    def type(self):
        type = self.c_type.get_int()
        if type == 1:
            return 'clipboard'
        else:
            return 'tempfile'
    
    def cut_button_callback(self, control, user_data):
        clipboard.ClipboardData().copy(external_clipboard=self.type(), mod_command=self.mod_command)
        print("Cut Button was clicked!")
        self.mod_command.evaluate(self.mod_command.data, "CUT")
    
    def copy_button_callback(self, control, user_data):
        clipboard.ClipboardData().copy(external_clipboard=self.type(), mod_command=self.mod_command)
        print("Copy Button was clicked!")
    
    def paste_button_callback(self, control, user_data):
        clipboard.ClipboardData().paste(external_clipboard=self.type(), mod_command=self.mod_command)
        print("Paste Button was clicked!")
    
    def new_layer_button_callback(self, control, user_data):
        clipboard.ClipboardData().paste(external_clipboard=self.type(), mod_command=self.mod_command, new_mesh=True)
        print("New Layer from Clipboard Button was clicked!")

    def process(self, mod_command):
        ui = lwsdk.LWPanels()
        panel = ui.create("Clipboard")

        self.mod_command = mod_command

        # --- Make Controls ---

        w = 70
        self.c_cut = panel.wbutton_ctl("Cut", w)
        self.c_copy = panel.wbutton_ctl("Copy", w)
        self.c_paste = panel.wbutton_ctl("Paste", w)
    
        x = self.c_cut.x()
        y = self.c_cut.y()
        self.c_copy.move(x + self.c_cut.w(), y)
        x = self.c_copy.x()
        self.c_paste.move(x + self.c_copy.w(), y)

        # Set button callbacks
        self.c_cut.set_event(self.cut_button_callback)
        self.c_copy.set_event(self.copy_button_callback)
        self.c_paste.set_event(self.paste_button_callback)

        # New Layer from Clipboard
        w = self.c_cut.w() + self.c_copy.w() + self.c_paste.w() - 3
        self.c_new_layer = panel.wbutton_ctl("New Layer from Clipboard", w)
        self.c_new_layer.set_event(self.new_layer_button_callback)

        # Choose Clipboard Type (Temporary File / OS Clipboard)
        type_labels = ["Temporary File", "OS Clipboard"]
        self.c_type = panel.popup_ctl("Type", type_labels)
        self.c_type.set_int(0)
        x = self.c_type.x() + w - self.c_type.w() + 3
        self.c_type.move(x, self.c_type.y())

        panel.open(lwsdk.PANF_BLOCKING)

        ui.destroy(panel)
        return lwsdk.AFUNC_OK


ServerTagInfo = [
    ("Clipboard", lwsdk.SRVTAG_USERNAME | lwsdk.LANGID_USENGLISH),
    ("Clipboard", lwsdk.SRVTAG_BUTTONNAME | lwsdk.LANGID_USENGLISH),
]

ServerRecord = {
    lwsdk.CommandSequenceFactory("Clipboard", ClipboardCommand) : ServerTagInfo
}
