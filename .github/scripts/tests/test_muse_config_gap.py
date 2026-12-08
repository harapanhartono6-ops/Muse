"""Keep absent, disabled and changed Kconfig evidence distinct."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    'muse_config_gap', Path(__file__).resolve().parents[1] / 'muse-config-gap.py')
gap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gap)


class ConfigGapTests(unittest.TestCase):
    def parse(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'kernel.config'
            path.write_text(text)
            return gap.read_config(path)

    def test_disabled_does_not_mean_absent(self):
        original = self.parse('CONFIG_REMOVED=y\nCONFIG_DEPENDENT=y\nCONFIG_OLD=n\n')
        resolved = self.parse('# CONFIG_DEPENDENT is not set\nCONFIG_NEW=m\n')
        result = gap.compare(original, resolved)
        self.assertEqual(result['missing_settings'], {'CONFIG_REMOVED': 'y'})
        self.assertEqual(result['changed_settings'], {
            'CONFIG_DEPENDENT': {'original': 'y', 'target': 'n'}})

    def test_quoted_values_are_preserved(self):
        result = self.parse('CONFIG_CMDLINE="a=b # CONFIG_TEST=y"\nCONFIG_HEX=0xF\n')
        self.assertEqual(result['CONFIG_CMDLINE'], '"a=b # CONFIG_TEST=y"')
        self.assertEqual(result['CONFIG_HEX'], '0xF')

    def test_rejects_duplicate_even_when_disabled(self):
        with self.assertRaisesRegex(ValueError, 'duplicate symbol CONFIG_A'):
            self.parse('CONFIG_A=y\n# CONFIG_A is not set\n')

    def test_rejects_missing_config_instead_of_reporting_zero_gaps(self):
        with self.assertRaisesRegex(ValueError, 'no Kconfig settings'):
            self.parse('# Not a kernel configuration\n')


if __name__ == '__main__':
    unittest.main()
