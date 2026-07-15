import adsk.core
import adsk.fusion
import math

from .box_parameters import BoxParameters
from .box_validator import BoxValidator
from .parameter_manager import FusionParameterManager


def create_rounded_rectangle(
    sketch: adsk.fusion.Sketch,
    length: float,
    width: float,
    radius: float,
):
    lines = sketch.sketchCurves.sketchLines

    left = -length / 2
    right = length / 2
    bottom = -width / 2
    top = width / 2

    if radius <= 0:
        bottom_left = adsk.core.Point3D.create(left, bottom, 0)
        bottom_right = adsk.core.Point3D.create(right, bottom, 0)
        top_right = adsk.core.Point3D.create(right, top, 0)
        top_left = adsk.core.Point3D.create(left, top, 0)

        lines.addByTwoPoints(bottom_left, bottom_right)
        lines.addByTwoPoints(bottom_right, top_right)
        lines.addByTwoPoints(top_right, top_left)
        lines.addByTwoPoints(top_left, bottom_left)
        return

    arcs = sketch.sketchCurves.sketchArcs
    sweep = math.pi / 2

    bottom_left_line = adsk.core.Point3D.create(left + radius, bottom, 0)
    bottom_right_line = adsk.core.Point3D.create(right - radius, bottom, 0)
    right_bottom_line = adsk.core.Point3D.create(right, bottom + radius, 0)
    right_top_line = adsk.core.Point3D.create(right, top - radius, 0)
    top_right_line = adsk.core.Point3D.create(right - radius, top, 0)
    top_left_line = adsk.core.Point3D.create(left + radius, top, 0)
    left_top_line = adsk.core.Point3D.create(left, top - radius, 0)
    left_bottom_line = adsk.core.Point3D.create(left, bottom + radius, 0)

    bottom_line = lines.addByTwoPoints(bottom_left_line, bottom_right_line)
    bottom_right_arc = arcs.addByCenterStartSweep(
        adsk.core.Point3D.create(right - radius, bottom + radius, 0),
        bottom_right_line,
        sweep,
    )
    right_line = lines.addByTwoPoints(right_bottom_line, right_top_line)
    top_right_arc = arcs.addByCenterStartSweep(
        adsk.core.Point3D.create(right - radius, top - radius, 0),
        right_top_line,
        sweep,
    )
    top_line = lines.addByTwoPoints(top_right_line, top_left_line)
    top_left_arc = arcs.addByCenterStartSweep(
        adsk.core.Point3D.create(left + radius, top - radius, 0),
        top_left_line,
        sweep,
    )
    left_line = lines.addByTwoPoints(left_top_line, left_bottom_line)
    bottom_left_arc = arcs.addByCenterStartSweep(
        adsk.core.Point3D.create(left + radius, bottom + radius, 0),
        left_bottom_line,
        sweep,
    )

    constraints = sketch.geometricConstraints
    for arc, first_line, second_line in (
        (bottom_right_arc, bottom_line, right_line),
        (top_right_arc, right_line, top_line),
        (top_left_arc, top_line, left_line),
        (bottom_left_arc, left_line, bottom_line),
    ):
        constraints.addTangent(arc, first_line)
        constraints.addTangent(arc, second_line)


class BoxGeometryBuilder:
    def __init__(self, app: adsk.core.Application | None = None):
        self.app = app or adsk.core.Application.get()

    def create(self, parameters: BoxParameters) -> adsk.fusion.Component:
        try:
            design = adsk.fusion.Design.cast(self.app.activeProduct)
            if not design:
                raise RuntimeError('No active Fusion design found.')

            validation = BoxValidator.validate(parameters)
            if not validation.is_valid:
                raise RuntimeError('\n'.join(validation.errors))

            component = resolve_target_component(design)
            if not component:
                raise RuntimeError('Could not resolve an editable target component.')

            parameter_names = FusionParameterManager(design).create_box_parameters(parameters)

            outer_profile = self._create_centered_rounded_rectangle_profile(
                component,
                component.xYConstructionPlane,
                parameters.outer_length,
                parameters.outer_width,
                parameters.corner_radius,
                'Sketch Outer Rounded Rectangle',
            )

            extrudes = component.features.extrudeFeatures
            outer_body_feature = extrudes.addSimple(
                outer_profile,
                adsk.core.ValueInput.createByString(parameter_names.outer_height),
                adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
            )

            outer_body = outer_body_feature.bodies.item(0)
            outer_body.name = 'Box Body'
            top_face = self._find_top_planar_face(outer_body)

            inner_profile = self._create_centered_rounded_rectangle_profile(
                component,
                top_face,
                parameters.internal_length,
                parameters.internal_width,
                parameters.inner_radius,
                'Sketch Inner Rounded Rectangle',
                use_smallest_profile=True,
            )

            extrudes.addSimple(
                inner_profile,
                adsk.core.ValueInput.createByString(f'-{parameter_names.cut_depth}'),
                adsk.fusion.FeatureOperations.CutFeatureOperation,
            )

            if parameters.enable_dividers:
                DividerGeometryBuilder(component, outer_body).create(parameters)

            return component
        except Exception as exc:
            raise RuntimeError(f'Failed to create Bubble Box geometry.\n\n{exc}') from exc

    def _create_centered_rounded_rectangle_profile(
        self,
        component: adsk.fusion.Component,
        plane_or_face,
        length: float,
        width: float,
        radius: float,
        sketch_name: str,
        use_smallest_profile: bool = False,
    ) -> adsk.fusion.Profile:
        sketch = component.sketches.add(plane_or_face)
        sketch.name = sketch_name
        create_rounded_rectangle(sketch, length, width, radius)

        if sketch.profiles.count < 1:
            raise RuntimeError('Could not create rounded rectangle profile.')

        if use_smallest_profile:
            return self._smallest_profile(sketch)

        return sketch.profiles.item(0)

    def _smallest_profile(self, sketch: adsk.fusion.Sketch) -> adsk.fusion.Profile:
        selected_profile = sketch.profiles.item(0)
        selected_area = self._profile_bounding_area(selected_profile)

        for index in range(1, sketch.profiles.count):
            profile = sketch.profiles.item(index)
            area = self._profile_bounding_area(profile)
            if area < selected_area:
                selected_profile = profile
                selected_area = area

        return selected_profile

    def _profile_bounding_area(self, profile: adsk.fusion.Profile) -> float:
        bounding_box = profile.boundingBox
        return (
            (bounding_box.maxPoint.x - bounding_box.minPoint.x)
            * (bounding_box.maxPoint.y - bounding_box.minPoint.y)
        )

    def _find_top_planar_face(self, body: adsk.fusion.BRepBody) -> adsk.fusion.BRepFace:
        max_z = body.boundingBox.maxPoint.z
        tolerance = 0.000001

        for face in body.faces:
            face_box = face.boundingBox
            if abs(face_box.minPoint.z - max_z) <= tolerance and abs(face_box.maxPoint.z - max_z) <= tolerance:
                if adsk.core.Plane.cast(face.geometry):
                    return face

        raise RuntimeError('Could not find top face for cavity sketch.')


def resolve_target_component(design: adsk.fusion.Design) -> adsk.fusion.Component:
    active_component = getattr(design, 'activeComponent', None)
    if active_component and active_component.isValid:
        return active_component

    root_component = design.rootComponent
    if root_component and root_component.isValid:
        return root_component

    raise RuntimeError('No active or root Fusion component found.')


class DividerGeometryBuilder:
    def __init__(self, box_component: adsk.fusion.Component, box_body: adsk.fusion.BRepBody):
        self.box_component = box_component
        self.box_body = box_body

    def create(self, parameters: BoxParameters):
        divider_centers = parameters.divider_centers_x
        for center_x in divider_centers:
            rail_centers = self._rail_centers(parameters, center_x)
            for rail_center_x in rail_centers:
                self._create_side_rail(parameters, rail_center_x, negative_y=True)
                self._create_side_rail(parameters, rail_center_x, negative_y=False)

        self._create_divider(parameters, divider_centers[0])

    def _rail_centers(self, parameters: BoxParameters, divider_center_x: float) -> tuple[float, float]:
        specs = parameters.divider_specs
        offset = specs.guide_gap / 2 + specs.guide_width / 2
        return divider_center_x - offset, divider_center_x + offset

    def _create_side_rail(self, parameters: BoxParameters, center_x: float, negative_y: bool):
        specs = parameters.divider_specs
        wall_overlap = 0.001
        if negative_y:
            y_min = -parameters.internal_width / 2 - wall_overlap
            y_max = -parameters.internal_width / 2 + specs.guide_projection
        else:
            y_max = parameters.internal_width / 2 + wall_overlap
            y_min = parameters.internal_width / 2 - specs.guide_projection

        profile = self._create_xy_rectangle_profile(
            self.box_component,
            center_x - specs.guide_width / 2,
            center_x + specs.guide_width / 2,
            y_min,
            y_max,
            parameters.bottom_thickness,
            'Sketch Divider Side Rail',
        )
        feature = self._extrude_profile(
            self.box_component,
            profile,
            parameters.divider_height,
            adsk.fusion.FeatureOperations.JoinFeatureOperation,
            'Divider Guide Side Rail',
        )

    def _create_divider(self, parameters: BoxParameters, center_x: float):
        specs = parameters.divider_specs
        profile = self._create_xy_rectangle_profile(
            self.box_component,
            center_x - specs.divider_thickness / 2,
            center_x + specs.divider_thickness / 2,
            -parameters.divider_length / 2,
            parameters.divider_length / 2,
            parameters.bottom_thickness,
            'Sketch Divider',
        )
        feature = self._extrude_profile(
            self.box_component,
            profile,
            parameters.divider_height,
            adsk.fusion.FeatureOperations.NewBodyFeatureOperation,
            'Divider',
        )
        body = feature.bodies.item(0)
        body.name = 'Divider'
        self._try_fillet_bottom_edges(
            self.box_component,
            body,
            specs.guide_fillet_radius,
            parameters.bottom_thickness,
        )

    def _create_xy_rectangle_profile(
        self,
        component: adsk.fusion.Component,
        x_min: float,
        x_max: float,
        y_min: float,
        y_max: float,
        z_offset: float,
        sketch_name: str,
    ) -> adsk.fusion.Profile:
        plane = self._offset_xy_plane(component, z_offset)
        sketch = component.sketches.add(plane)
        sketch.name = sketch_name
        lines = sketch.sketchCurves.sketchLines
        bottom_left = adsk.core.Point3D.create(x_min, y_min, 0)
        bottom_right = adsk.core.Point3D.create(x_max, y_min, 0)
        top_right = adsk.core.Point3D.create(x_max, y_max, 0)
        top_left = adsk.core.Point3D.create(x_min, y_max, 0)
        lines.addByTwoPoints(bottom_left, bottom_right)
        lines.addByTwoPoints(bottom_right, top_right)
        lines.addByTwoPoints(top_right, top_left)
        lines.addByTwoPoints(top_left, bottom_left)

        if sketch.profiles.count < 1:
            raise RuntimeError('Could not create divider rectangle profile.')
        return sketch.profiles.item(0)

    def _offset_xy_plane(self, component: adsk.fusion.Component, z_offset: float):
        planes = component.constructionPlanes
        plane_input = planes.createInput()
        plane_input.setByOffset(
            component.xYConstructionPlane,
            adsk.core.ValueInput.createByReal(z_offset),
        )
        return planes.add(plane_input)

    def _extrude_profile(
        self,
        component: adsk.fusion.Component,
        profile: adsk.fusion.Profile,
        distance: float,
        operation: adsk.fusion.FeatureOperations,
        name: str,
    ) -> adsk.fusion.ExtrudeFeature:
        feature = component.features.extrudeFeatures.addSimple(
            profile,
            adsk.core.ValueInput.createByReal(distance),
            operation,
        )
        feature.name = name
        return feature

    def _try_fillet_bottom_edges(
        self,
        component: adsk.fusion.Component,
        body: adsk.fusion.BRepBody,
        radius: float,
        bottom_z: float,
    ):
        if radius <= 0 or body.edges.count < 1:
            return

        edges = adsk.core.ObjectCollection.create()
        tolerance = 0.000001
        for edge in body.edges:
            edge_box = edge.boundingBox
            if (
                abs(edge_box.minPoint.z - bottom_z) <= tolerance
                and abs(edge_box.maxPoint.z - bottom_z) <= tolerance
            ):
                edges.add(edge)

        if edges.count < 1:
            return

        try:
            fillets = component.features.filletFeatures
            fillet_input = fillets.createInput()
            fillet_input.addConstantRadiusEdgeSet(
                edges,
                adsk.core.ValueInput.createByReal(radius),
                True,
            )
            fillets.add(fillet_input)
        except:
            return
