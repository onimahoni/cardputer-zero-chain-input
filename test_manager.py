import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from app import manage
import chain_input


class ManagerTests(unittest.TestCase):
    def test_scan_restarts_existing_service_after_uart_timeout(self):
        serial = '/dev/null'
        with patch.object(manage, 'systemctl') as systemctl, patch.object(manage, 'Chain') as chain:
            systemctl.return_value.returncode = 0
            chain.return_value.devices.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                manage.scan({'port': serial})
            self.assertEqual([call.args for call in systemctl.call_args_list],
                             [('is-active',), ('stop',), ('start',)])
            chain.return_value.close.assert_called_once()

    def test_apply_saves_roles_and_restores_config_after_failed_install(self):
        layout = [(1, 3), (2, 3), (3, 4)]
        before = {'invert_y': True, 'enter_id': 1, 'esc_id': 2}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'chain-input.json'
            path.write_text(json.dumps(before))
            with patch.object(manage, 'CONFIG', path), patch.object(manage, 'scan', return_value=layout), \
                    patch.object(manage, 'validate_keyboard_keys') as validate:
                with patch.object(manage.subprocess, 'run', side_effect=[
                    subprocess.CompletedProcess([], 0),
                    subprocess.CompletedProcess([], 1, stderr='failed'),
                ]):
                    with self.assertRaisesRegex(RuntimeError, 'failed'):
                        manage.apply(2, 30, 1, 57, before.copy())
                    self.assertEqual(json.loads(path.read_text()), before)
                with patch.object(manage.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)):
                    manage.apply(2, 30, 1, 57, before.copy())
                    saved = json.loads(path.read_text())
                    self.assertEqual(saved['buttons'], [{'id': 2, 'key': 30}, {'id': 1, 'key': 57}])
                    self.assertEqual(validate.call_args.args[1], [30, 57])
                    self.assertTrue(saved['invert_y'])

    def test_grove_uses_kernel_brightness_range(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mode = root / 'mode'
            power = root / 'brightness'
            mode.write_text('1\n')
            power.write_text('0\n')
            (root / 'max_brightness').write_text('1\n')
            with patch.object(chain_input, 'GROVE_MODE', mode), patch.object(chain_input, 'GROVE_POWER', power):
                chain_input.enable_grove()
            self.assertEqual(mode.read_text(), '0\n')
            self.assertEqual(power.read_text(), '1\n')


if __name__ == '__main__':
    unittest.main()
