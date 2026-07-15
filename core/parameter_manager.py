from dataclasses import dataclass

import adsk.core
import adsk.fusion

from .box_parameters import BoxParameters


@dataclass(frozen=True)
class BoxParameterNames:
    prefix: str
    inner_length: str
    inner_width: str
    inner_height: str
    wall: str
    bottom: str
    outer_radius: str
    outer_length: str
    outer_width: str
    outer_height: str
    inner_radius: str
    cut_depth: str


class FusionParameterManager:
    PARAMETER_SUFFIXES = (
        'inner_length',
        'inner_width',
        'inner_height',
        'wall',
        'bottom',
        'outer_radius',
        'outer_length',
        'outer_width',
        'outer_height',
        'inner_radius',
        'cut_depth',
    )

    def __init__(self, design: adsk.fusion.Design):
        self.design = design
        self.user_parameters = design.userParameters
        self.units = design.unitsManager.defaultLengthUnits

    def create_box_parameters(self, parameters: BoxParameters) -> BoxParameterNames:
        names = self._names_for_prefix(self._next_prefix())

        self._add_value(names.inner_length, parameters.internal_length, 'Internal length')
        self._add_value(names.inner_width, parameters.internal_width, 'Internal width')
        self._add_value(names.inner_height, parameters.internal_height, 'Internal height')
        self._add_value(names.wall, parameters.wall_thickness, 'Wall thickness')
        self._add_value(names.bottom, parameters.bottom_thickness, 'Bottom thickness')
        self._add_value(names.outer_radius, parameters.corner_radius, 'Outer corner radius')

        self._add_expression(
            names.outer_length,
            f'{names.inner_length} + 2 * {names.wall}',
            'Outer length',
        )
        self._add_expression(
            names.outer_width,
            f'{names.inner_width} + 2 * {names.wall}',
            'Outer width',
        )
        self._add_expression(
            names.outer_height,
            f'{names.inner_height} + {names.bottom}',
            'Outer height',
        )

        inner_radius_expression = '0 mm'
        if parameters.corner_radius > parameters.wall_thickness:
            inner_radius_expression = f'{names.outer_radius} - {names.wall}'

        self._add_expression(
            names.inner_radius,
            inner_radius_expression,
            'Inner corner radius',
        )
        self._add_expression(names.cut_depth, names.inner_height, 'Cavity cut depth')

        return names

    def _next_prefix(self) -> str:
        index = 1
        while True:
            prefix = f'box{index:03d}'
            if not self._prefix_exists(prefix):
                return prefix
            index += 1

    def _prefix_exists(self, prefix: str) -> bool:
        return any(
            self.user_parameters.itemByName(f'{prefix}_{suffix}') is not None
            for suffix in self.PARAMETER_SUFFIXES
        )

    def _names_for_prefix(self, prefix: str) -> BoxParameterNames:
        return BoxParameterNames(
            prefix=prefix,
            inner_length=f'{prefix}_inner_length',
            inner_width=f'{prefix}_inner_width',
            inner_height=f'{prefix}_inner_height',
            wall=f'{prefix}_wall',
            bottom=f'{prefix}_bottom',
            outer_radius=f'{prefix}_outer_radius',
            outer_length=f'{prefix}_outer_length',
            outer_width=f'{prefix}_outer_width',
            outer_height=f'{prefix}_outer_height',
            inner_radius=f'{prefix}_inner_radius',
            cut_depth=f'{prefix}_cut_depth',
        )

    def _add_value(self, name: str, value: float, comment: str):
        self._ensure_available(name)
        self.user_parameters.add(
            name,
            adsk.core.ValueInput.createByReal(value),
            self.units,
            comment,
        )

    def _add_expression(self, name: str, expression: str, comment: str):
        self._ensure_available(name)
        self.user_parameters.add(
            name,
            adsk.core.ValueInput.createByString(expression),
            self.units,
            comment,
        )

    def _ensure_available(self, name: str):
        if self.user_parameters.itemByName(name) is not None:
            raise RuntimeError(f'Fusion user parameter already exists: {name}')
