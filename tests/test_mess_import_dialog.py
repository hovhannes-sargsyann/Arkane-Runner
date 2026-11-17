import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from PySide6.QtWidgets import QApplication
from arkane_runner.mess_import_dialog import MessImportDialog
import test_mess_gaussian as fixtures

class TestImportDialog(unittest.TestCase):
    def setUp(self):
        fixtures.TestMessGaussian.setUp(self)
        self.paths=[p.resolve() for p in self.paths]

    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def dialog(self):
        d=MessImportDialog(None,[300,400,500],[.1,1,10])
        self.addCleanup(d.close)
        d.add_paths(reversed(self.paths))
        return d

    def test_roles_and_duplicates(self):
        d=self.dialog();d.add_paths(self.paths)
        paths,symmetry=d.selected_inputs()
        self.assertEqual(paths,self.paths);self.assertEqual(symmetry,[1,1,1]);self.assertEqual(d.table.rowCount(),3)

    def test_use_cell(self):
        d=self.dialog();d.toggle_use(0,0)
        with self.assertRaisesRegex(ValueError,'exactly one'):d.selected_inputs()
        d.toggle_use(0,0);self.assertEqual(d.selected_inputs()[0],self.paths)

    def test_remove_keeps_source(self):
        d=self.dialog();d.table.selectRow(0);d.remove_selected()
        self.assertEqual(d.table.rowCount(),2);self.assertTrue(self.paths[2].exists())

    def test_generate_unique_outputs(self):
        d=self.dialog();d.save();first=d.output_path
        self.assertTrue(first.is_file());self.assertEqual(first.parent.parent,self.paths[0].parent)
        d.save();self.assertNotEqual(first,d.output_path);self.assertTrue(first.is_file())

if __name__=='__main__':unittest.main()
