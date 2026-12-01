"""Exercise successful deployment and automatic rollback without touching real Docker/DB."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('deploy', Path(__file__).parents[1] / 'deploy-was.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DeploymentTest(unittest.TestCase):
    def scenario(self, fail_candidate=False, fail_rollback=False):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        env = root / 'runtime.env'; env.write_text('NOT_A_REAL_SECRET=test\n')
        compose = root / 'compose.yml'; compose.write_text('services: {}\n')
        state = root / 'state'; state.mkdir()
        active = state / 'active-compose.yml'; active.write_text('old compose\n')
        release = state / 'release.json'; release.write_text('{"image":"old-release"}\n')
        attempts = []

        def fake_run(*args, **kwargs):
            if 'up' in args:
                image = kwargs['env']['CHS_IMAGE']
                attempts.append(image)
                if (image == 'new-image' and fail_candidate) or (image == 'sha256:old-image' and fail_rollback):
                    raise subprocess.CalledProcessError(1, args)
            if 'ps' in args: output = 'container-id\n'
            elif 'inspect' in args and '{{.Image}}' in args: output = 'sha256:old-image\n'
            else: output = ''
            return subprocess.CompletedProcess(args, 0, stdout=output)

        with patch.object(module, 'run', side_effect=fake_run):
            if fail_candidate:
                with self.assertRaises(subprocess.CalledProcessError):
                    module.deploy('new-image', env, state, compose)
                self.assertEqual(json.loads(release.read_text()), {'image':'old-release'})
                self.assertEqual(active.read_text(), 'old compose\n')
                self.assertEqual(attempts, ['new-image', 'sha256:old-image'])
            else:
                module.deploy('new-image', env, state, compose)
                self.assertEqual(json.loads(release.read_text())['image'], 'new-image')
                self.assertEqual(json.loads(release.read_text())['previous']['image'], 'sha256:old-image')
                self.assertEqual(attempts, ['new-image'])

    def test_success_tracks_immutable_previous_image(self):
        self.scenario()

    def test_failed_candidate_restores_old_was_and_keeps_state(self):
        self.scenario(fail_candidate=True)

    def test_failed_rollback_still_fails_pipeline(self):
        self.scenario(fail_candidate=True, fail_rollback=True)


if __name__ == '__main__':
    unittest.main()
