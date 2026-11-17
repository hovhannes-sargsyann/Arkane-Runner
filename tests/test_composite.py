import ast
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

from arkane_runner.gaussian import parse_gaussian
from arkane_runner.project import Entry, Settings, energy_pair_errors, generate_project, validate
from test_core import FIXTURE


class CompositeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.entries = []
        for name, role in [('Reag','Reactant'), ('Prod','Product'), ('TS','TS')]:
            freq = self.root / (name + '.log')
            freq.write_text(FIXTURE if role == 'TS' else FIXTURE.replace('-123.40', '123.40'))
            energy = self.root / (name + " CCSD(t).log")
            energy.write_text(FIXTURE.replace('ub3lyp', 'uccsd(t)').replace(' Frequencies --  -123.40  45.60  78.90', '') + '\n SCF Done: E(UHF) = -39.0 A.U.\n CCSD(T)= -0.405D+02\n')
            self.entries.append(Entry(parse_gaussian(freq), role, name, energy_data=parse_gaussian(energy)))

    def tearDown(self):
        self.temp.cleanup()

    def test_ccsd_not_reference_energy(self):
        self.assertEqual(self.entries[0].energy_data.electronic_energy, -40.5)
        self.assertEqual(self.entries[0].energy_data.frequencies, [])

    def test_generation(self):
        self.assertEqual(validate(self.entries, Settings()), [])
        path = generate_project(self.root / 'output', self.entries, Settings())
        self.assertIn('ccsd(t)/6-31g(d)//b3lyp/6-31g(d)', path.read_text())
        species = (path.parent / 'species/TS.py').read_text()
        self.assertIn("energy = Log('../gaussian/TS CCSD(t).log')", species)
        self.assertIn("frequencies = Log('../gaussian/TS.log')", species)
        ast.parse(species)
        ast.parse(path.read_text())
        self.assertTrue((path.parent / 'gaussian/TS CCSD(t).log').exists())

    def test_reject_partial_pairing(self):
        self.entries[1].energy_data = None
        self.assertTrue(any('same energy method' in x for x in validate(self.entries, Settings())))

    def test_reject_mismatch(self):
        data, energy = self.entries[0].data, self.entries[0].energy_data
        self.assertTrue(energy_pair_errors(data, replace(energy, charge=0)))
        atoms = [replace(a) for a in energy.atoms]
        atoms[1].x += 0.1
        self.assertTrue(energy_pair_errors(data, replace(energy, atoms=atoms)))
        self.assertTrue(energy_pair_errors(data, replace(energy, electronic_energy=None)))

    def test_missing_ccsd_not_scf_fallback(self):
        p = self.entries[0].energy_data.path
        p.write_text(p.read_text().replace(' CCSD(T)= -0.405D+02', ''))
        self.assertIsNone(parse_gaussian(p).electronic_energy)

    def test_duplicate_names_rejected(self):
        other = self.root / 'other'
        other.mkdir()
        p = other / self.entries[0].energy_data.path.name
        p.write_text(self.entries[1].energy_data.path.read_text())
        self.entries[1].energy_data = parse_gaussian(p)
        with self.assertRaisesRegex(ValueError, 'share the filename'):
            generate_project(self.root / 'output', self.entries, Settings())


if __name__ == '__main__':
    unittest.main()
