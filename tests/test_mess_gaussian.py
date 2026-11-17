import tempfile
import unittest
from pathlib import Path
from arkane_runner.mess_gaussian import generate_mess, read_molecule

COLLISION=dict(gas_mass=28,gas_epsilon=100,gas_sigma=3.5,well_epsilon=200,well_sigma=4,factor=200,power=.85)
def fixture(energy, ts=False):
    return f''' #p b3lyp/6-31g(d) freq
 ----
 Charge = 0 Multiplicity = 1
 Standard orientation:
 ---------------------------------------------------------------------
 Center Atomic Atomic Coordinates
 Number Number Type X Y Z
 ---------------------------------------------------------------------
 1 8 0 0.000 0.000 0.000
 2 1 0 0.758 0.000 0.504
 3 1 0 -0.758 0.000 0.504
 ---------------------------------------------------------------------
 Frequencies -- {'-500' if ts else '1500'} 3500 3600
 Molecular mass: 18.01056 amu.
 Zero-point correction= 0.020 (Hartree/Particle)
 Sum of electronic and zero-point Energies= {energy}
 Normal termination of Gaussian 16
'''

class TestMessGaussian(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.paths=[Path(self.tmp.name)/f'{role}.log' for role in ('Reag','Prod','TS')]
        for i,p in enumerate(self.paths):p.write_text(fixture([-76,-76.003,-75.97][i],i==2))
    def generate(self):return generate_mess(self.paths,[1,1,1],COLLISION,[300,400,500],[.1,1,10])
    def test_generation(self):
        text=self.generate()
        self.assertIn('Barrier TS_AB A B',text);self.assertIn('Frequencies[1/cm] 2',text)
        self.assertIn('ZeroEnergy[kcal/mol] 18.825284220',text)
        self.assertNotIn('-500',text);self.assertNotIn('Tunneling',text)
    def test_linked_optimization(self):
        self.paths[0].write_text('Optimization\nNormal termination of Gaussian 16\n'+fixture(-76))
        self.assertEqual(read_molecule(self.paths[0]).energy,-76)
    def test_bad_role(self):
        self.paths[0].write_text(fixture(-76,True))
        with self.assertRaisesRegex(ValueError,'imaginary'):self.generate()
    def test_negative_barrier(self):
        self.paths[2].write_text(fixture(-77,True))
        with self.assertRaisesRegex(ValueError,'above both'):self.generate()
    def test_missing_energy(self):
        self.paths[0].write_text(fixture(-76).replace('Sum of electronic and zero-point Energies','missing'))
        with self.assertRaisesRegex(ValueError,'missing'):self.generate()
    def test_duplicate_file(self):
        self.paths[1]=self.paths[0]
        with self.assertRaisesRegex(ValueError,'different logs'):self.generate()
    def test_multiple_frequency_blocks(self):
        self.paths[0].write_text(fixture(-76).replace(' Molecular mass:', ' Frequencies -- 100 200 300\n Molecular mass:'))
        with self.assertRaisesRegex(ValueError,'frequencies'):self.generate()
    def test_nonfinite_collision(self):
        with self.assertRaises(ValueError):generate_mess(self.paths,[1,1,1],dict(COLLISION,factor=float('nan')),[300],[1])

if __name__=='__main__':unittest.main()
