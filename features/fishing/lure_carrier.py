from dataclasses import dataclass
import math

import adsk.core
import adsk.fusion

try:
    from ...core.box_geometry import resolve_target_component
except ImportError:
    from core.box_geometry import resolve_target_component


@dataclass(frozen=True)
class LureCarrierParameters:
    lure_length: float
    lure_width: float
    carrier_length_margin: float
    carrier_width: float
    carrier_height: float
    triangle_angle: float
    magnet_diameter: float
    magnet_depth: float

    @property
    def carrier_length(self) -> float:
        return self.lure_length + self.carrier_length_margin

    @property
    def slot_length(self) -> float:
        return self.lure_length + cm(5)

    @property
    def slot_width(self) -> float:
        return self.lure_width + cm(5)

    @property
    def slot_depth(self) -> float:
        return cm(2)


def cm(mm: float) -> float:
    return mm / 10


class LureCarrierBuilder:
    def __init__(self, app: adsk.core.Application | None = None):
        self.app = app or adsk.core.Application.get()

    def create(self, parameters: LureCarrierParameters) -> adsk.fusion.Component:
        try:
            design = adsk.fusion.Design.cast(self.app.activeProduct)
            if not design:
                raise RuntimeError('No active Fusion design found.')

            parent = resolve_target_component(design)
            occurrence = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            component = occurrence.component
            component.name = 'Lure Carrier V1'

            base_profile = self._create_triangle_profile(component, parameters)
            extrude = component.features.extrudeFeatures.addSimple(
                base_profile,
                adsk.core.ValueInput.createByReal(parameters.carrier_height),
                adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
            )
            body = extrude.bodies.item(0)
            body.name = 'Lure Carrier Body'

            top_face = find_planar_face(body, max_z=True)
            self._cut_top_slot(component, top_face, parameters)

            bottom_face = find_planar_face(body, max_z=False)
            self._cut_magnet_hole(component, bottom_face, parameters)

            return component
        except Exception as exc:
            raise RuntimeError(f'Failed to create Lure Carrier V1.\n\n{exc}') from exc

    def _create_triangle_profile(
        self,
        component: adsk.fusion.Component,
        parameters: LureCarrierParameters,
    ) -> adsk.fusion.Profile:
        sketch = component.sketches.add(component.xYConstructionPlane)
        sketch.name = 'Sketch Carrier Triangle'
        create_isosceles_triangle(sketch, parameters.carrier_length, parameters.carrier_width)
        return first_profile(sketch, 'Could not create carrier triangle profile.')

    def _cut_top_slot(
        self,
        component: adsk.fusion.Component,
        top_face: adsk.fusion.BRepFace,
        parameters: LureCarrierParameters,
    ):
        sketch = component.sketches.add(top_face)
        sketch.name = 'Sketch Lure Positioning Slot'
        create_centered_rectangle(sketch, parameters.slot_length, parameters.slot_width)
        profile = first_profile(sketch, 'Could not create lure slot profile.')
        component.features.extrudeFeatures.addSimple(
            profile,
            adsk.core.ValueInput.createByReal(-parameters.slot_depth),
            adsk.fusion.FeatureOperations.CutFeatureOperation,
        )

    def _cut_magnet_hole(
        self,
        component: adsk.fusion.Component,
        bottom_face: adsk.fusion.BRepFace,
        parameters: LureCarrierParameters,
    ):
        sketch = component.sketches.add(bottom_face)
        sketch.name = 'Sketch Bottom Magnet Hole'
        sketch.sketchCurves.sketchCircles.addByCenterRadius(
            adsk.core.Point3D.create(0, 0, 0),
            parameters.magnet_diameter / 2,
        )
        profile = first_profile(sketch, 'Could not create magnet hole profile.')
        component.features.extrudeFeatures.addSimple(
            profile,
            adsk.core.ValueInput.createByReal(parameters.magnet_depth),
            adsk.fusion.FeatureOperations.CutFeatureOperation,
        )


def create_isosceles_triangle(sketch: adsk.fusion.Sketch, length: float, width: float):
    lines = sketch.sketchCurves.sketchLines
    front = adsk.core.Point3D.create(length / 2, 0, 0)
    rear_left = adsk.core.Point3D.create(-length / 2, -width / 2, 0)
    rear_right = adsk.core.Point3D.create(-length / 2, width / 2, 0)
    lines.addByTwoPoints(front, rear_left)
    lines.addByTwoPoints(rear_left, rear_right)
    lines.addByTwoPoints(rear_right, front)


def create_centered_rectangle(sketch: adsk.fusion.Sketch, length: float, width: float):
    lines = sketch.sketchCurves.sketchLines
    left = -length / 2
    right = length / 2
    bottom = -width / 2
    top = width / 2
    points = [
        adsk.core.Point3D.create(left, bottom, 0),
        adsk.core.Point3D.create(right, bottom, 0),
        adsk.core.Point3D.create(right, top, 0),
        adsk.core.Point3D.create(left, top, 0),
    ]
    for index in range(len(points)):
        lines.addByTwoPoints(points[index], points[(index + 1) % len(points)])


def first_profile(sketch: adsk.fusion.Sketch, error_message: str) -> adsk.fusion.Profile:
    if sketch.profiles.count < 1:
        raise RuntimeError(error_message)
    return sketch.profiles.item(0)


def find_planar_face(body: adsk.fusion.BRepBody, max_z: bool) -> adsk.fusion.BRepFace:
    target_z = body.boundingBox.maxPoint.z if max_z else body.boundingBox.minPoint.z
    tolerance = 0.000001
    for face in body.faces:
        face_box = face.boundingBox
        if abs(face_box.minPoint.z - target_z) <= tolerance and abs(face_box.maxPoint.z - target_z) <= tolerance:
            if adsk.core.Plane.cast(face.geometry):
                return face
    raise RuntimeError('Could not find planar face.')


def validate_lure_carrier(parameters: LureCarrierParameters) -> list[str]:
    errors = []
    for name, value in (
        ('Lure length', parameters.lure_length),
        ('Lure width', parameters.lure_width),
        ('Carrier length margin', parameters.carrier_length_margin),
        ('Carrier width', parameters.carrier_width),
        ('Carrier height', parameters.carrier_height),
        ('Triangle angle', parameters.triangle_angle),
        ('Magnet diameter', parameters.magnet_diameter),
        ('Magnet depth', parameters.magnet_depth),
    ):
        if value <= 0 or math.isnan(value):
            errors.append(f'{name} must be greater than 0.')
    if parameters.slot_depth >= parameters.carrier_height:
        errors.append('Carrier height must be greater than 2 mm slot depth.')
    if parameters.magnet_depth >= parameters.carrier_height:
        errors.append('Carrier height must be greater than magnet depth.')
    if parameters.slot_width >= parameters.carrier_width:
        errors.append('Carrier width must be wider than lure width + 5 mm.')
    return errors
