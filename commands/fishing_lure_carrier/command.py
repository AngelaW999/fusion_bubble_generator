import os
import traceback

import adsk.core

try:
    from ...features.fishing.lure_carrier import LureCarrierBuilder, LureCarrierParameters, validate_lure_carrier
except ImportError:
    from features.fishing.lure_carrier import LureCarrierBuilder, LureCarrierParameters, validate_lure_carrier


CMD_ID = 'BubbleBoxGeneratorLureCarrierV1Command'
CMD_NAME = 'Generate Lure Carrier'
CMD_DESCRIPTION = 'Create Fishing / Modular Lure System Lure Carrier V1'

WORKSPACE_ID = 'FusionSolidEnvironment'
PANEL_ID = 'BubbleBoxGeneratorFishingPanel'
PANEL_NAME = 'Fishing'

INPUT_LURE_LENGTH = 'lure_length'
INPUT_LURE_WIDTH = 'lure_width'
INPUT_CARRIER_LENGTH_MARGIN = 'carrier_length_margin'
INPUT_CARRIER_WIDTH = 'carrier_width'
INPUT_CARRIER_HEIGHT = 'carrier_height'
INPUT_TRIANGLE_ANGLE = 'triangle_angle'
INPUT_MAGNET_DIAMETER = 'magnet_diameter'
INPUT_MAGNET_DEPTH = 'magnet_depth'
INPUT_VALIDATION = 'validation_message'

app = None
ui = None
handlers = []


def start():
    global app, ui
    app = adsk.core.Application.get()
    ui = app.userInterface

    cmd_def = ui.commandDefinitions.itemById(CMD_ID)
    if not cmd_def:
        icon_folder = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        cmd_def = ui.commandDefinitions.addButtonDefinition(CMD_ID, CMD_NAME, CMD_DESCRIPTION, icon_folder)

    on_created = CommandCreatedHandler()
    cmd_def.commandCreated.add(on_created)
    handlers.append(on_created)

    panel = get_or_create_panel()
    control = panel.controls.itemById(CMD_ID)
    if not control:
        control = panel.controls.addCommand(cmd_def)
        control.isPromoted = True


def stop():
    global handlers
    try:
        panel = get_or_create_panel()
        control = panel.controls.itemById(CMD_ID)
        if control:
            control.deleteMe()
        cmd_def = ui.commandDefinitions.itemById(CMD_ID)
        if cmd_def:
            cmd_def.deleteMe()
    finally:
        handlers = []


def get_or_create_panel():
    workspace = ui.workspaces.itemById(WORKSPACE_ID)
    panel = workspace.toolbarPanels.itemById(PANEL_ID)
    if not panel:
        panel = workspace.toolbarPanels.add(PANEL_ID, PANEL_NAME, 'SolidCreatePanel', False)
    return panel


class CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            command_created(args)
        except:
            ui.messageBox(traceback.format_exc())


class InputChangedHandler(adsk.core.InputChangedEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            set_validation(args.inputs)
        except:
            pass


class ValidateInputsHandler(adsk.core.ValidateInputsEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            errors = validate_lure_carrier(parameters_from_inputs(args.inputs))
            set_validation_message(args.inputs, errors)
            args.areInputsValid = len(errors) == 0
        except:
            args.areInputsValid = False
            set_validation_message(args.inputs, ['Enter valid parameter expressions.'])


class ExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            command_execute(args)
        except:
            ui.messageBox(traceback.format_exc())


def command_created(args: adsk.core.CommandCreatedEventArgs):
    command = args.command
    command.setDialogInitialSize(430, 500)
    command.setDialogMinimumSize(360, 420)
    inputs = command.commandInputs

    length_units = app.activeProduct.unitsManager.defaultLengthUnits
    add_value_input(inputs, INPUT_LURE_LENGTH, 'Lure Length', length_units, '120 mm')
    add_value_input(inputs, INPUT_LURE_WIDTH, 'Lure Width', length_units, '20 mm')
    add_value_input(inputs, INPUT_CARRIER_LENGTH_MARGIN, 'Carrier Length Margin', length_units, '10 mm')
    add_value_input(inputs, INPUT_CARRIER_WIDTH, 'Carrier Width', length_units, '35 mm')
    add_value_input(inputs, INPUT_CARRIER_HEIGHT, 'Carrier Height', length_units, '8 mm')
    add_value_input(inputs, INPUT_TRIANGLE_ANGLE, 'Triangle Angle', 'deg', '60 deg')
    add_value_input(inputs, INPUT_MAGNET_DIAMETER, 'Magnet Diameter', length_units, '6 mm')
    add_value_input(inputs, INPUT_MAGNET_DEPTH, 'Magnet Depth', length_units, '3 mm')
    inputs.addTextBoxCommandInput(INPUT_VALIDATION, 'Validation', '', 2, True)

    set_validation(inputs)

    on_input_changed = InputChangedHandler()
    command.inputChanged.add(on_input_changed)
    handlers.append(on_input_changed)

    on_validate = ValidateInputsHandler()
    command.validateInputs.add(on_validate)
    handlers.append(on_validate)

    on_execute = ExecuteHandler()
    command.execute.add(on_execute)
    handlers.append(on_execute)


def add_value_input(inputs, input_id, name, units, expression):
    inputs.addValueInput(input_id, name, units, adsk.core.ValueInput.createByString(expression))


def command_execute(args: adsk.core.CommandEventArgs):
    inputs = args.command.commandInputs
    parameters = parameters_from_inputs(inputs)
    errors = validate_lure_carrier(parameters)
    if errors:
        ui.messageBox('Lure Carrier V1 Parameters\n\n' + '\n'.join(errors))
        return

    try:
        LureCarrierBuilder(app).create(parameters)
    except RuntimeError as exc:
        ui.messageBox(str(exc))
        return

    ui.messageBox(
        'Lure Carrier V1 Parameters\n\n'
        f'Lure Length: {format_length(parameters.lure_length)}\n'
        f'Lure Width: {format_length(parameters.lure_width)}\n'
        f'Carrier Length: {format_length(parameters.carrier_length)}\n'
        f'Carrier Width: {format_length(parameters.carrier_width)}\n'
        f'Carrier Height: {format_length(parameters.carrier_height)}\n'
        f'Triangle Angle: {format_angle(parameters.triangle_angle)}\n'
        f'Magnet: {format_length(parameters.magnet_diameter)} x {format_length(parameters.magnet_depth)}'
    )
    ui.messageBox('Lure Carrier V1 created successfully')


def parameters_from_inputs(inputs: adsk.core.CommandInputs) -> LureCarrierParameters:
    return LureCarrierParameters(
        lure_length=inputs.itemById(INPUT_LURE_LENGTH).value,
        lure_width=inputs.itemById(INPUT_LURE_WIDTH).value,
        carrier_length_margin=inputs.itemById(INPUT_CARRIER_LENGTH_MARGIN).value,
        carrier_width=inputs.itemById(INPUT_CARRIER_WIDTH).value,
        carrier_height=inputs.itemById(INPUT_CARRIER_HEIGHT).value,
        triangle_angle=inputs.itemById(INPUT_TRIANGLE_ANGLE).value,
        magnet_diameter=inputs.itemById(INPUT_MAGNET_DIAMETER).value,
        magnet_depth=inputs.itemById(INPUT_MAGNET_DEPTH).value,
    )


def set_validation(inputs):
    try:
        set_validation_message(inputs, validate_lure_carrier(parameters_from_inputs(inputs)))
    except:
        set_validation_message(inputs, ['Enter valid parameter expressions.'])


def set_validation_message(inputs, errors: list[str]):
    validation_input = inputs.itemById(INPUT_VALIDATION)
    validation_input.text = '\n'.join(errors) if errors else ''


def format_length(value: float) -> str:
    return app.activeProduct.unitsManager.formatInternalValue(value, 'mm', True)


def format_angle(value: float) -> str:
    return app.activeProduct.unitsManager.formatInternalValue(value, 'deg', True)
