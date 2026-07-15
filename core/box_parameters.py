from dataclasses import dataclass


MM = 0.1


@dataclass(frozen=True)
class DividerSpecifications:
    divider_thickness: float = 1.2 * MM
    divider_side_clearance: float = 0.15 * MM
    divider_slot_clearance: float = 0.15 * MM
    guide_width: float = 1.0 * MM
    guide_projection: float = 2.0 * MM
    guide_fillet_radius: float = 0.4 * MM
    divider_top_clearance: float = 0.5 * MM

    @property
    def guide_gap(self) -> float:
        return self.divider_thickness + 2 * self.divider_slot_clearance

    @property
    def guide_set_width(self) -> float:
        return self.guide_width + self.guide_gap + self.guide_width


@dataclass(frozen=True)
class BoxParameters:
    name: str
    internal_length: float
    internal_width: float
    internal_height: float
    wall_thickness: float
    bottom_thickness: float
    corner_radius: float
    enable_dividers: bool = False

    @property
    def outer_length(self) -> float:
        return self.internal_length + 2 * self.wall_thickness

    @property
    def outer_width(self) -> float:
        return self.internal_width + 2 * self.wall_thickness

    @property
    def outer_height(self) -> float:
        return self.internal_height + self.bottom_thickness

    @property
    def inner_radius(self) -> float:
        return max(self.corner_radius - self.wall_thickness, 0)

    @property
    def divider_specs(self) -> DividerSpecifications:
        return DividerSpecifications()

    @property
    def divider_spacing(self) -> float:
        return 10 * MM

    @property
    def divider_count(self) -> int:
        return len(self.divider_centers_x)

    @property
    def divider_centers_x(self) -> list[float]:
        centers = []
        specs = self.divider_specs
        start_x = -self.internal_length / 2
        end_x = self.internal_length / 2
        index = 0
        tolerance = 0.000001

        while True:
            center_x = start_x + self.divider_spacing * (index + 1)
            final_guide_edge = center_x + specs.guide_gap / 2 + specs.guide_width
            if final_guide_edge > end_x + tolerance:
                return centers

            centers.append(center_x)
            index += 1

    @property
    def divider_length(self) -> float:
        return self.internal_width - 2 * self.divider_specs.divider_side_clearance

    @property
    def divider_height(self) -> float:
        return self.internal_height - self.divider_specs.divider_top_clearance
