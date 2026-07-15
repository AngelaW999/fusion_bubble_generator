import os
import traceback

import adsk.core

try:
    from ...features.fishing.zigzag_insert import ZigzagInsertBuilder, ZigzagInsertParameters, validate_zigzag_insert
except ImportError:
    from features.fishing.zigzag_insert import ZigzagInsertBuilder, ZigzagInsertParameters, validate_zigzag_insert


CMD_ID = 'BubbleBoxGeneratorZigzagInsertV1Command'
CMD_NAME = 'Generate Zigzag Insert'
CMD_DESCRIPTION = 'Create Fishing / Modular Lure System Zigzag Travel Insert V1'

WORKSPACE_ID = 'FusionSolidEnvironment'
PANEL_ID = 'BubbleBoxGeneratorFishingPanel'
PANEL_NAME = 'Fishing'

INPUT_CARRIER_COUNT = 'carrier_count'
INPUT_SPACING = 'spacing'
INPUT_MODULE_HEIGHT = 'module_height'
INPUT_MAGNET_COUNT = 'magnet_count'
INPUT_MAGNET_DIAMETER = 'magnet_diameter'
INPUT_MAGNET_DEPTH = 'magnet_depth'
INPUT_MODULE_LENGTH = 'module_length'
INPUT_MODULE_WIDTH = 'module_width'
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
            update_calculated_inputs(args.inputs)
        except:
            pass


class ValidateInputsHandler(adsk.core.ValidateInputsEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            errors = validate_zigzag_insert(parameters_from_inputs(args.inputs))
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
    command.setDialogInitialSize(430, 470)
    command.setDialogMinimumSize(360, 400)
    inputs = command.commandInputs

    length_units = app.activeProduct.unitsManager.defaultLengthUnits
    inputs.addIntegerSpinnerCommandInput(INPUT_CARRIER_COUNT, 'Carrier Count', 1, 50, 1, 8)
    add_value_input(inputs, INPUT_SPACING, 'Spacing', length_units, '45 mm')
    add_value_input(inputs, INPUT_MODULE_HEIGHT, 'Module Height', length_units, '10 mm')
    inputs.addIntegerSpinnerCommandInput(INPUT_MAGNET_COUNT, 'Magnet Count', 0, 4, 1, 4)
    add_value_input(inputs, INPUT_MAGNET_DIAMETER, 'Magnet Diameter', length_units, '6 mm')
    add_value_input(inputs, INPUT_MAGNET_DEPTH, 'Magnet Depth', length_units, '3 mm')
    inputs.addTextBoxCommandInput(INPUT_MODULE_LENGTH, 'Module Length', '', 1, True)
    inputs.addTextBoxCommandInput(INPUT_MODULE_WIDTH, 'Module Width', '', 1, True)
    inputs.addTextBoxCommandInput(INPUT_VALIDATION, 'Validation', '', 2, True)

    update_calculated_inputs(inputs)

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
    errors = validate_zigzag_insert(parameters)
    if errors:
        ui.messageBox('Zigzag Insert V1 Parameters\n\n' + '\n'.join(errors))
        return

    try:
        ZigzagInsertBuilder(app).create(parameters)
    except RuntimeError as exc:
        ui.messageBox(str(exc))
        return

    ui.messageBox(
        'Zigzag Insert V1 Parameters\n\n'
        f'Carrier Count: {parameters.carrier_count}\n'
        f'Spacing: {format_length(parameters.spacing)}\n'
        f'Module: {format_length(parameters.module_length)} x '
        f'{format_length(parameters.module_width)} x '
        f'{format_length(parameters.module_height)}\n'
        f'Magnets: {parameters.magnet_count} holes, '
        f'{format_length(parameters.magnet_diameter)} x {format_length(parameters.magnet_depth)}'
    )
    ui.messageBox('Zigzag Insert V1 created successfully')


def parameters_from_inputs(inputs: adsk.core.CommandInputs) -> ZigzagInsertParameters:
    return ZigzagInsertParameters(
        carrier_count=inputs.itemById(INPUT_CARRIER_COUNT).value,
        spacing=inputs.itemById(INPUT_SPACING).value,
        module_height=inputs.itemById(INPUT_MODULE_HEIGHT).value,
        magnet_count=inputs.itemById(INPUT_MAGNET_COUNT).value,
        magnet_diameter=inputs.itemById(INPUT_MAGNET_DIAMETER).value,
        magnet_depth=inputs.itemById(INPUT_MAGNET_DEPTH).value,
    )


def update_calculated_inputs(inputs: adsk.core.CommandInputs):
    try:
        parameters = parameters_from_inputs(inputs)
        inputs.itemById(INPUT_MODULE_LENGTH).text = format_length(parameters.module_length)
        inputs.itemById(INPUT_MODULE_WIDTH).text = format_length(parameters.module_width)
        set_validation_message(inputs, validate_zigzag_insert(parameters))
    except:
        inputs.itemById(INPUT_MODULE_LENGTH).text = ''
        inputs.itemById(INPUT_MODULE_WIDTH).text = ''
        set_validation_message(inputs, ['Enter valid parameter expressions.'])


def set_validation_message(inputs, errors: list[str]):
    validation_input = inputs.itemById(INPUT_VALIDATION)
    validation_input.text = '\n'.join(errors) if errors else ''


def format_length(value: float) -> str:
    return app.activeProduct.unitsManager.formatInternalValue(value, 'mm', True)
