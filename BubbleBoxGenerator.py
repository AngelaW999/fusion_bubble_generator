import traceback

import adsk.core

try:
    from .commands.create_box import command as create_box_command
    from .commands.fishing_lure_carrier import command as lure_carrier_command
    from .commands.fishing_zigzag_insert import command as zigzag_insert_command
except ImportError:
    from commands.create_box import command as create_box_command
    from commands.fishing_lure_carrier import command as lure_carrier_command
    from commands.fishing_zigzag_insert import command as zigzag_insert_command


app = None
ui = None


def run(context):
    global app, ui

    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        create_box_command.start()
        lure_carrier_command.start()
        zigzag_insert_command.start()
    except:
        if ui:
            ui.messageBox(traceback.format_exc())


def stop(context):
    try:
        zigzag_insert_command.stop()
        lure_carrier_command.stop()
        create_box_command.stop()
    except:
        pass
