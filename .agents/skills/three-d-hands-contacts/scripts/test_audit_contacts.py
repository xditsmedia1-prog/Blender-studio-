"""Stdlib tests on synthetic tracks; not a Blender animation validation."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from audit_contacts import InputError, audit


def fixture():
    return {
        'schema_version': 1, 'units': 'm', 'fps': 24,
        'position_tolerance': 0.002, 'angle_tolerance_degrees': 10,
        'penetration_tolerance': 0.001, 'require_clearance': True,
        'samples': [
            {'frame': f, 'active': True, 'contact_id': 'neutral_contact',
             'point': [0, 0, 0], 'anchor': [0, 0, 0],
             'normal': [0, 0, -1], 'expected_normal': [0, 0, -1], 'min_clearance': 0}
            for f in (1, 2, 3)
        ],
    }


class ContactAuditTests(unittest.TestCase):
    def test_valid_contact(self):
        report = audit(fixture())
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['coverage']['samples_active'], 3)
        self.assertEqual(report['findings'], [])

    def test_drifting_point_is_reported(self):
        data = fixture()
        data['samples'][1]['point'][0] = 0.02
        report = audit(data)
        self.assertEqual(report['status'], 'REVISE')
        self.assertEqual(report['findings'][0]['kind'], 'anchor_distance')
        self.assertEqual(report['findings'][0]['frame'], 2)

    def test_reversed_palm_is_reported(self):
        data = fixture()
        data['samples'][0]['normal'] = [0, 0, 1]
        report = audit(data)
        self.assertEqual(report['findings'][0]['kind'], 'normal_angle')
        self.assertAlmostEqual(report['findings'][0]['measured'], 180)

    def test_penetration_is_reported(self):
        data = fixture()
        data['samples'][2]['min_clearance'] = -0.02
        report = audit(data)
        self.assertEqual(report['findings'][0]['kind'], 'penetration')

    def test_moving_target_anchor_does_not_false_positive(self):
        data = fixture()
        for i, row in enumerate(data['samples']):
            row['anchor'] = [i * 0.1, 0, 0]
            row['point'] = list(row['anchor'])
        self.assertEqual(audit(data)['status'], 'PASS')

    def test_rotating_expected_normal(self):
        data = fixture()
        for row, normal in zip(data['samples'], ([0, 0, -1], [1, 0, 0], [0, 0, 1])):
            row['normal'] = list(normal)
            row['expected_normal'] = list(normal)
        self.assertEqual(audit(data)['status'], 'PASS')

    def test_explicit_sliding_anchor_is_supported(self):
        data = fixture()
        for i, row in enumerate(data['samples']):
            row['anchor'] = [i * 0.005, 0, 0]
            row['point'] = [i * 0.005, 0, 0]
        self.assertEqual(audit(data)['status'], 'PASS')

    def test_unscaled_normals_are_normalized(self):
        data = fixture()
        data['samples'][1]['normal'] = [0, 0, -8]
        self.assertEqual(audit(data)['status'], 'PASS')

    def test_invalid_inputs(self):
        mutations = [
            lambda d: d.update(units='cm'),
            lambda d: d.update(fps=0),
            lambda d: d.update(fps=True),
            lambda d: d.update(samples=[]),
            lambda d: d.update(require_clearance='yes'),
            lambda d: d.update(angle_tolerance_degrees=181),
            lambda d: d['samples'][0].update(normal=[0, 0, 0]),
            lambda d: d['samples'][0].update(normal=[1, 2]),
            lambda d: d['samples'][0].update(point=[float('nan'), 0, 0]),
            lambda d: d['samples'][1].update(frame=1),
            lambda d: d['samples'][0].update(frame=4),
            lambda d: d['samples'][0].update(active=1),
            lambda d: d['samples'][0].update(contact_id=''),
            lambda d: d['samples'][0].pop('min_clearance'),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                data = fixture()
                mutate(data)
                with self.assertRaises(InputError):
                    audit(data)

    def test_optional_clearance_marks_coverage(self):
        data = fixture()
        data['require_clearance'] = False
        data['samples'][0].pop('min_clearance')
        report = audit(data)
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['coverage']['clearance_samples'], 2)
        self.assertTrue(report['limitations'])

    def test_inactive_samples_do_not_require_geometry(self):
        data = fixture()
        data['samples'][1] = {'frame': 2, 'active': False}
        report = audit(data)
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(len(report['coverage']['segments']), 2)

    def test_no_active_samples_is_not_observed(self):
        data = fixture()
        data['samples'] = [{'frame': 1, 'active': False}]
        self.assertEqual(audit(data)['status'], 'NOT_OBSERVED')

    def test_fractional_frames_are_supported(self):
        data = fixture()
        data['samples'][1]['frame'] = 1.5
        report = audit(data)
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['coverage']['largest_active_frame_step'], 1.5)

    def test_contact_switch_creates_a_new_segment(self):
        data = fixture()
        data['samples'][2]['contact_id'] = 'another_patch'
        self.assertEqual(len(audit(data)['coverage']['segments']), 2)

    def test_threshold_boundary(self):
        data = fixture()
        data['samples'][0]['point'][0] = data['position_tolerance']
        data['samples'][0]['min_clearance'] = -data['penetration_tolerance']
        self.assertEqual(audit(data)['status'], 'PASS')

    def test_input_is_not_mutated(self):
        data = fixture()
        before = copy.deepcopy(data)
        audit(data)
        self.assertEqual(data, before)

    def test_cli_and_safe_report_output(self):
        script = Path(__file__).with_name('audit_contacts.py')
        with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as tmp:
            folder = Path(tmp)
            source, report = folder / 'track.json', folder / 'report.json'
            source.write_text(json.dumps(fixture()), encoding='utf-8')
            cmd = [sys.executable, str(script), str(source), '--report', str(report)]
            completed = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(report.read_text(encoding='utf-8'))['status'], 'PASS')
            again = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(again.returncode, 2)
            data = fixture()
            data['samples'][0]['point'][0] = 1
            source.write_text(json.dumps(data), encoding='utf-8')
            bad = subprocess.run([sys.executable, str(script), str(source)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(bad.returncode, 1)
            self.assertEqual(json.loads(bad.stdout)['status'], 'REVISE')

    def test_cli_rejects_duplicate_json_keys(self):
        script = Path(__file__).with_name('audit_contacts.py')
        with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as tmp:
            source = Path(tmp) / 'duplicate.json'
            source.write_text('{"schema_version":1,"schema_version":1}', encoding='utf-8')
            result = subprocess.run([sys.executable, str(script), str(source)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('duplicate JSON key', result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
