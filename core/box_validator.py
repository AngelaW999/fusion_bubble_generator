from dataclasses import dataclass

from .box_parameters import BoxParameters


@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    errors: list[str]


class BoxValidator:
    @staticmethod
    def validate(parameters: BoxParameters) -> ValidationResult:
        errors = []

        if parameters.internal_length <= 0:
            errors.append('Internal length must be greater than zero')

        if parameters.internal_width <= 0:
            errors.append('Internal width must be greater than zero')

        if parameters.internal_height <= 0:
            errors.append('Internal height must be greater than zero')

        if parameters.wall_thickness <= 0:
            errors.append('Wall thickness must be greater than zero')

        if parameters.bottom_thickness <= 0:
            errors.append('Bottom thickness must be greater than zero')

        if parameters.corner_radius < 0:
            errors.append('Corner radius must be zero or greater')

        if parameters.internal_length <= parameters.wall_thickness * 2:
            errors.append('Wall thickness is too large for internal length')

        if parameters.internal_width <= parameters.wall_thickness * 2:
            errors.append('Wall thickness is too large for internal width')

        max_corner_radius = min(parameters.outer_length, parameters.outer_width) / 2
        if parameters.corner_radius >= max_corner_radius:
            errors.append('Corner radius exceeds allowed value')

        if parameters.divider_height <= 0:
            errors.append('Divider height must be greater than zero')

        if parameters.divider_length <= 0:
            errors.append('Divider length must be greater than zero')

        if parameters.enable_dividers and parameters.divider_count < 1:
            errors.append('Internal length is too small for a divider guide position.')

        return ValidationResult(is_valid=len(errors) == 0, errors=errors)


def validate_box_parameters(parameters: BoxParameters) -> list[str]:
    return BoxValidator.validate(parameters).errors
