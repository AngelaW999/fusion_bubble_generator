from dataclasses import dataclass
import math

import adsk.core
import adsk.fusion

try:
    from ...core.box_geometry import resolve_target_component
    from .lure_carrier import cm, create_centered_rectangle, create_isosceles_triangle, find_planar_face, first_profile
except ImportError:
    from core.box_geometry import resolve_target_component
    from features.fishing.lure_carrier import cm, create_centered_rectangle, create_isosceles_triangle, find_planar_face, first_profile


@dataclass(frozen=True)
class ZigzagInsertParameters:
    carrier_count: int
    spacing: float
    module_height: float
    magnet_count: int
    magnet_diameter: float
    magnet_depth: float
    carrier_slot_length: float = cm(35)
    carrier_slot_width: float = cm(35)
    side_margin: float = cm(20)

    @property
    def module_length(self) -> float:
        if self.carrier_count <= 1:
            return self.carrier_slot_length + self.side_margin * 2
        return (self.carrier_count - 1) * self.spacing + self.carrier_slot_length + self.side_margin * 2

    @property
    def module_width(self) -> float:
        return self.carrier_slot_width + self.side_margin * 2

    @property
    def slot_depth(self) -> float:
        return cm(3)


class ZigzagInsertBuilder:
    def __init__(self, app: adsk.core.Application | None = None):
        self.app = app or adsk.core.Application.get()

    def create(self, parameters: ZigzagInsertParameters) -> adsk.fusion.Component:
        try:
            design = adsk.fusion.Design.cast(self.app.activeProduct)
            if not design:
                raise RuntimeError('No active Fusion design found.')

            parent = resolve_target_component(design)
            occurrence = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            component = occurrence.component
            component.name = 'Zigzag Travel Insert V1'

            body = self._create_base(component, parameters)
            top_face = find_planar_face(body, max_z=True)
            self._cut_zigzag_slots(component, top_face, parameters)
            bottom_face = find_planar_face(body, max_z=False)
            self._cut_bottom_magnets(component, bottom_face, parameters)

            return component
        except Exception as exc:
            raise RuntimeError(f'Failed to create Zigzag Travel Insert V1.\n\n{exc}') from exc

    def _create_base(
        self,
        component: adsk.fusion.Component,
        parameters: ZigzagInsertParameters,
    ) -> adsk.fusion.BRepBody:
        sketch = component.sketches.add(component.xYConstructionPlane)
        sketch.name = 'Sketch Zigzag Insert Base'
        create_centered_rectangle(sketch, parameters.module_length, parameters.module_width)
        feature = component.features.extrudeFeatures.addSimple(
            first_profile(sketch, 'Could not create zigzag insert base profile.'),
            adsk.core.ValueInput.createByReal(parameters.module_height),
            adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
        )
        body = feature.bodies.item(0)
        body.name = 'Zigzag Insert Body'
        return body

    def _cut_zigzag_slots(
        self,
        component: adsk.fusion.Component,
        top_face: adsk.fusion.BRepFace,
        parameters: ZigzagInsertParameters,
    ):
        start_x = -parameters.module_length / 2 + parameters.side_margin + parameters.carrier_slot_length / 2
        zigzag_offset = parameters.carrier_slot_width * 0.18
        for index in range(parameters.carrier_count):
            center_x = start_x + index * parameters.spacing
            center_y = zigzag_offset if index % 2 else -zigzag_offset
            sketch = component.sketches.add(top_face)
            sketch.name = f'Sketch Carrier Slot {index + 1}'
            create_translated_triangle(
                sketch,
                parameters.carrier_slot_length,
                parameters.carrier_slot_width,
                center_x,
                center_y,
            )
            component.features.extrudeFeatures.addSimple(
                first_profile(sketch, 'Could not create carrier slot profile.'),
                adsk.core.ValueInput.createByReal(-parameters.slot_depth),
                adsk.fusion.FeatureOperations.CutFeatureOperation,
            )

    def _cut_bottom_magnets(
        self,
        component: adsk.fusion.Component,
        bottom_face: adsk.fusion.BRepFace,
        parameters: ZigzagInsertParameters,
    ):
        positions = magnet_positions(parameters)
        for index, (x, y) in enumerate(positions[:parameters.magnet_count]):
            sketch = component.sketches.add(bottom_face)
            sketch.name = f'Sketch Insert Magnet Hole {index + 1}'
            sketch.sketchCurves.sketchCircles.addByCenterRadius(
                adsk.core.Point3D.create(x, y, 0),
                parameters.magnet_diameter / 2,
            )
            component.features.extrudeFeatures.addSimple(
                first_profile(sketch, 'Could not create insert magnet hole profile.'),
                adsk.core.ValueInput.createByReal(parameters.magnet_depth),
                adsk.fusion.FeatureOperations.CutFeatureOperation,
            )


def create_translated_triangle(
    sketch: adsk.fusion.Sketch,
    length: float,
    width: float,
    center_x: float,
    center_y: float,
):
    lines = sketch.sketchCurves.sketchLines
    points = [
        adsk.core.Point3D.create(center_x + length / 2, center_y, 0),
        adsk.core.Point3D.create(center_x - length / 2, center_y - width / 2, 0),
        adsk.core.Point3D.create(center_x - length / 2, center_y + width / 2, 0),
    ]
    lines.addByTwoPoints(points[0], points[1])
    lines.addByTwoPoints(points[1], points[2])
    lines.addByTwoPoints(points[2], points[0])


def magnet_positions(parameters: ZigzagInsertParameters) -> list[tuple[float, float]]:
    x = parameters.module_length / 2 - parameters.side_margin / 2
    y = parameters.module_width / 2 - parameters.side_margin / 2
    return [(-x, -y), (x, -y), (-x, y), (x, y)]


def validate_zigzag_insert(parameters: ZigzagInsertParameters) -> list[str]:
    errors = []
    if parameters.carrier_count < 1:
        errors.append('Carrier count must be at least 1.')
    if parameters.magnet_count < 0 or parameters.magnet_count > 4:
        errors.append('Magnet count must be between 0 and 4.')
    for name, value in (
        ('Spacing', parameters.spacing),
        ('Module height', parameters.module_height),
        ('Magnet diameter', parameters.magnet_diameter),
        ('Magnet depth', parameters.magnet_depth),
    ):
        if value <= 0 or math.isnan(value):
            errors.append(f'{name} must be greater than 0.')
    if parameters.spacing < parameters.carrier_slot_length:
        errors.append('Spacing should be at least 35 mm for V1 carrier slots.')
    if parameters.slot_depth >= parameters.module_height:
        errors.append('Module height must be greater than 3 mm slot depth.')
    if parameters.magnet_depth >= parameters.module_height:
        errors.append('Module height must be greater than magnet depth.')
    return errors
