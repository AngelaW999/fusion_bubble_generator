import os
import traceback

import adsk.core

try:
    from ...core.box_geometry import BoxGeometryBuilder
    from ...core.box_parameters import BoxParameters
    from ...core.box_validator import BoxValidator
except ImportError:
    from core.box_geometry import BoxGeometryBuilder
    from core.box_parameters import BoxParameters
    from core.box_validator import BoxValidator


CMD_ID = 'BubbleBoxGeneratorCommand'
CMD_NAME = 'Bubble Box'
CMD_DESCRIPTION = 'Create parametric box'

WORKSPACE_ID = 'FusionSolidEnvironment'
PANEL_ID = 'SolidCreatePanel'

INPUT_BOX_NAME = 'box_name'
INPUT_INTERNAL_LENGTH = 'internal_length'
INPUT_INTERNAL_WIDTH = 'internal_width'
INPUT_INTERNAL_HEIGHT = 'internal_height'
INPUT_WALL_THICKNESS = 'wall_thickness'
INPUT_BOTTOM_THICKNESS = 'bottom_thickness'
INPUT_CORNER_RADIUS = 'corner_radius'
INPUT_ENABLE_DIVIDERS = 'enable_dividers'
INPUT_OUTER_LENGTH = 'outer_length'
INPUT_OUTER_WIDTH = 'outer_width'
INPUT_OUTER_HEIGHT = 'outer_height'
INPUT_VALIDATION = 'validation_message'

DIMENSION_INPUT_IDS = [
    INPUT_INTERNAL_LENGTH,
    INPUT_INTERNAL_WIDTH,
    INPUT_INTERNAL_HEIGHT,
    INPUT_WALL_THICKNESS,
    INPUT_BOTTOM_THICKNESS,
    INPUT_CORNER_RADIUS,
]

CALCULATED_INPUT_IDS = [
    INPUT_OUTER_LENGTH,
    INPUT_OUTER_WIDTH,
    INPUT_OUTER_HEIGHT,
]

app = None
ui = None
handlers = []


def start():
    global app, ui

    app = adsk.core.Application.get()
    ui = app.userInterface

    cmd_defs = ui.commandDefinitions
    cmd_def = cmd_defs.itemById(CMD_ID)

    if not cmd_def:
        icon_folder = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        cmd_def = cmd_defs.addButtonDefinition(CMD_ID, CMD_NAME, CMD_DESCRIPTION, icon_folder)

    on_created = CommandCreatedHandler()
    cmd_def.commandCreated.add(on_created)
    handlers.append(on_created)

    workspace = ui.workspaces.itemById(WORKSPACE_ID)
    panel = workspace.toolbarPanels.itemById(PANEL_ID)
    control = panel.controls.itemById(CMD_ID)

    if not control:
        control = panel.controls.addCommand(cmd_def)
        control.isPromoted = True


def stop():
    global handlers

    try:
        workspace = ui.workspaces.itemById(WORKSPACE_ID)
        panel = workspace.toolbarPanels.itemById(PANEL_ID)
        control = panel.controls.itemById(CMD_ID)

        if control:
            control.deleteMe()

        cmd_def = ui.commandDefinitions.itemById(CMD_ID)
        if cmd_def:
            cmd_def.deleteMe()
    finally:
        handlers = []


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
            if args.input and args.input.id in DIMENSION_INPUT_IDS:
                update_calculated_inputs(args.inputs)
        except:
            ui.messageBox(traceback.format_exc())


class ValidateInputsHandler(adsk.core.ValidateInputsEventHandler):
    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            parameters = parameters_from_inputs(args.inputs)
            result = BoxValidator.validate(parameters)
            set_validation_message(args.inputs, result.errors)
            args.areInputsValid = result.is_valid
        except:
            args.areInputsValid = False
            set_validation_message(args.inputs, ['Enter valid length expressions.'])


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
    command.setDialogInitialSize(420, 520)
    command.setDialogMinimumSize(360, 420)

    inputs = command.commandInputs
    inputs.addStringValueInput(INPUT_BOX_NAME, 'Box Name', 'Bubble Box')

    length_units = app.activeProduct.unitsManager.defaultLengthUnits

    add_dimension_input(inputs, INPUT_INTERNAL_LENGTH, 'Internal Length', length_units, '100 mm')
    add_dimension_input(inputs, INPUT_INTERNAL_WIDTH, 'Internal Width', length_units, '70 mm')
    add_dimension_input(inputs, INPUT_INTERNAL_HEIGHT, 'Internal Height', length_units, '40 mm')
    add_dimension_input(inputs, INPUT_WALL_THICKNESS, 'Wall Thickness', length_units, '2 mm')
    add_dimension_input(inputs, INPUT_BOTTOM_THICKNESS, 'Bottom Thickness', length_units, '2.4 mm')
    add_dimension_input(inputs, INPUT_CORNER_RADIUS, 'Corner Radius', length_units, '5 mm')
    inputs.addBoolValueInput(INPUT_ENABLE_DIVIDERS, 'Enable Dividers', True, '', False)

    inputs.addTextBoxCommandInput('calculated_outer_size', 'Calculated Outer Size', '', 1, True)
    inputs.addTextBoxCommandInput(INPUT_OUTER_LENGTH, 'Outer Length', '', 1, True)
    inputs.addTextBoxCommandInput(INPUT_OUTER_WIDTH, 'Outer Width', '', 1, True)
    inputs.addTextBoxCommandInput(INPUT_OUTER_HEIGHT, 'Outer Height', '', 1, True)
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


def add_dimension_input(inputs, input_id, name, units, expression):
    value = adsk.core.ValueInput.createByString(expression)
    inputs.addValueInput(input_id, name, units, value)


def command_execute(args: adsk.core.CommandEventArgs):
    inputs = args.command.commandInputs
    parameters = parameters_from_inputs(inputs)
    result = BoxValidator.validate(parameters)

    if not result.is_valid:
        ui.messageBox('Bubble Box Parameters\n\n' + '\n'.join(result.errors))
        return

    try:
        BoxGeometryBuilder(app).create(parameters)
    except RuntimeError as exc:
        ui.messageBox(str(exc))
        return

    message = (
        'Bubble Box Parameters\n\n'
        f'Name:\n{parameters.name}\n\n'
        f'Internal:\n{format_length(parameters.internal_length)} x '
        f'{format_length(parameters.internal_width)} x '
        f'{format_length(parameters.internal_height)}\n\n'
        f'Wall:\n{format_length(parameters.wall_thickness)}\n\n'
        f'Bottom:\n{format_length(parameters.bottom_thickness)}\n\n'
        f'Corner Radius:\n{format_length(parameters.corner_radius)}\n\n'
        f'Outer:\n{format_length(parameters.outer_length)} x '
        f'{format_length(parameters.outer_width)} x '
        f'{format_length(parameters.outer_height)}\n\n'
        f'Inner Radius:\n{format_length(parameters.inner_radius)}'
    )
    ui.messageBox(message)
    ui.messageBox('Bubble Box created successfully')


def parameters_from_inputs(inputs: adsk.core.CommandInputs) -> BoxParameters:
    return BoxParameters(
        name=inputs.itemById(INPUT_BOX_NAME).value,
        internal_length=inputs.itemById(INPUT_INTERNAL_LENGTH).value,
        internal_width=inputs.itemById(INPUT_INTERNAL_WIDTH).value,
        internal_height=inputs.itemById(INPUT_INTERNAL_HEIGHT).value,
        wall_thickness=inputs.itemById(INPUT_WALL_THICKNESS).value,
        bottom_thickness=inputs.itemById(INPUT_BOTTOM_THICKNESS).value,
        corner_radius=inputs.itemById(INPUT_CORNER_RADIUS).value,
        enable_dividers=inputs.itemById(INPUT_ENABLE_DIVIDERS).value,
    )


def update_calculated_inputs(inputs: adsk.core.CommandInputs):
    try:
        parameters = parameters_from_inputs(inputs)
        inputs.itemById(INPUT_OUTER_LENGTH).text = format_length(parameters.outer_length)
        inputs.itemById(INPUT_OUTER_WIDTH).text = format_length(parameters.outer_width)
        inputs.itemById(INPUT_OUTER_HEIGHT).text = format_length(parameters.outer_height)
        set_validation_message(inputs, BoxValidator.validate(parameters).errors)
    except:
        for input_id in CALCULATED_INPUT_IDS:
            inputs.itemById(input_id).text = ''
        set_validation_message(inputs, ['Enter valid length expressions.'])


def set_validation_message(inputs: adsk.core.CommandInputs, errors: list[str]):
    validation_input = inputs.itemById(INPUT_VALIDATION)
    validation_input.text = '\n'.join(errors) if errors else ''


def format_length(internal_value: float) -> str:
    units_manager = app.activeProduct.unitsManager
    return units_manager.formatInternalValue(internal_value, 'mm', True)
