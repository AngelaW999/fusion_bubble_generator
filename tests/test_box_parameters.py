import os
import sys
import unittest

ADDIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDIN_ROOT)

from core.box_parameters import BoxParameters
from core.box_validator import BoxValidator


class BoxParametersTest(unittest.TestCase):
    def test_calculates_outer_size_and_validates_default_case(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=100,
            internal_width=70,
            internal_height=40,
            wall_thickness=2,
            bottom_thickness=2.4,
            corner_radius=5,
        )

        self.assertEqual(parameters.outer_length, 104)
        self.assertEqual(parameters.outer_width, 74)
        self.assertEqual(parameters.outer_height, 42.4)
        self.assertEqual(parameters.inner_radius, 3)
        self.assertTrue(BoxValidator.validate(parameters).is_valid)

    def test_rejects_wall_thickness_too_large_for_width(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=100,
            internal_width=10,
            internal_height=40,
            wall_thickness=6,
            bottom_thickness=2.4,
            corner_radius=5,
        )

        result = BoxValidator.validate(parameters)

        self.assertFalse(result.is_valid)
        self.assertIn('Wall thickness is too large for internal width', result.errors)

    def test_radius_zero_keeps_rectangular_geometry_values(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=100,
            internal_width=70,
            internal_height=40,
            wall_thickness=2,
            bottom_thickness=2.4,
            corner_radius=0,
        )

        self.assertEqual(parameters.outer_length, 104)
        self.assertEqual(parameters.outer_width, 74)
        self.assertEqual(parameters.outer_height, 42.4)
        self.assertEqual(parameters.inner_radius, 0)
        self.assertTrue(BoxValidator.validate(parameters).is_valid)

    def test_inner_radius_is_zero_when_corner_radius_is_smaller_than_wall(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=100,
            internal_width=70,
            internal_height=40,
            wall_thickness=2,
            bottom_thickness=2.4,
            corner_radius=1,
        )

        self.assertEqual(parameters.inner_radius, 0)
        self.assertTrue(BoxValidator.validate(parameters).is_valid)

    def test_rejects_corner_radius_at_or_above_half_of_smallest_outer_side(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=100,
            internal_width=70,
            internal_height=40,
            wall_thickness=2,
            bottom_thickness=2.4,
            corner_radius=100,
        )

        result = BoxValidator.validate(parameters)

        self.assertFalse(result.is_valid)
        self.assertIn('Corner radius exceeds allowed value', result.errors)

    def test_rejects_corner_radius_equal_to_half_of_smallest_outer_side(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=100,
            internal_width=70,
            internal_height=40,
            wall_thickness=2,
            bottom_thickness=2.4,
            corner_radius=37,
        )

        result = BoxValidator.validate(parameters)

        self.assertFalse(result.is_valid)
        self.assertIn('Corner radius exceeds allowed value', result.errors)

    def test_divider_layout_is_automatic_with_fixed_spacing(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=10,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
            enable_dividers=True,
        )

        self.assertTrue(parameters.enable_dividers)
        self.assertEqual(parameters.divider_spacing, 1)
        self.assertEqual(parameters.divider_count, 9)
        self.assertEqual(parameters.divider_centers_x, [-4, -3, -2, -1, 0, 1, 2, 3, 4])
        self.assertTrue(BoxValidator.validate(parameters).is_valid)

    def test_dividers_default_to_disabled(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=10,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
        )

        self.assertFalse(parameters.enable_dividers)

    def test_calculates_divider_dimensions_and_positions(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=10,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
            enable_dividers=True,
        )

        specs = parameters.divider_specs

        self.assertAlmostEqual(specs.guide_gap, 0.15)
        self.assertAlmostEqual(specs.guide_set_width, 0.35)
        self.assertAlmostEqual(parameters.divider_length, 6.97)
        self.assertAlmostEqual(parameters.divider_height, 3.95)
        self.assertTrue(BoxValidator.validate(parameters).is_valid)

    def test_auto_divider_count_for_eighty_mm_internal_length(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=8,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
            enable_dividers=True,
        )

        self.assertEqual(parameters.divider_count, 7)
        self.assertEqual(parameters.divider_centers_x, [-3, -2, -1, 0, 1, 2, 3])

    def test_auto_divider_count_for_fifty_five_mm_internal_length(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=5.5,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
            enable_dividers=True,
        )

        self.assertEqual(parameters.divider_count, 5)
        self.assertEqual(parameters.divider_centers_x, [-1.75, -0.75, 0.25, 1.25, 2.25])

    def test_rejects_enabled_dividers_when_no_guide_position_fits(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=1,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
            enable_dividers=True,
        )

        result = BoxValidator.validate(parameters)

        self.assertEqual(parameters.divider_count, 0)
        self.assertFalse(result.is_valid)
        self.assertIn('Internal length is too small for a divider guide position.', result.errors)

    def test_allows_no_guide_positions_when_dividers_are_disabled(self):
        parameters = BoxParameters(
            name='Bubble Box',
            internal_length=1,
            internal_width=7,
            internal_height=4,
            wall_thickness=0.2,
            bottom_thickness=0.24,
            corner_radius=0.5,
            enable_dividers=False,
        )

        self.assertEqual(parameters.divider_count, 0)
        self.assertTrue(BoxValidator.validate(parameters).is_valid)


if __name__ == '__main__':
    unittest.main()
