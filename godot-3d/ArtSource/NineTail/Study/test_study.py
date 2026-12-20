"""Corrupt in-memory copies to ensure failure cases are detected."""
import unittest
from build import Glb, SOURCE, TARGET
from verify import verify


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = Glb(SOURCE)

    def setUp(self):
        self.after = Glb(TARGET)
        self.idle = next(a for a in self.after.doc['animations'] if a['name']=='Idle')

    def test_readback(self):
        self.assertEqual(verify(self.before, self.after)['idleSeconds'], 3.2)

    def test_missing_field_track(self):
        self.idle['channels'].pop()
        with self.assertRaises(AssertionError):
            verify(self.before, self.after)

    def test_loop_residue(self):
        self.after.array(self.idle['samplers'][-1]['output'])[-1,0] = .5
        with self.assertRaises(AssertionError):
            verify(self.before, self.after)

    def test_missing_iris_movement(self):
        eye = self.after.part(self.after.doc['meshes'][0], 'violet_iris')
        self.after.array(eye['targets'][0]['POSITION'])[:] = 0
        with self.assertRaises(AssertionError):
            verify(self.before, self.after)

    def test_old_weights_changed(self):
        self.after.attr(self.after.doc['meshes'][0]['primitives'][0], 'WEIGHTS_0')[0,0] += .1
        with self.assertRaises(AssertionError):
            verify(self.before, self.after)


if __name__ == '__main__':
    unittest.main()
