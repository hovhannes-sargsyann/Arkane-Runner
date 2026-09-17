from pathlib import Path

from arkane_runner.gaussian import detect_role, infer_bonds, Atom, parse_gaussian
from arkane_runner.project import Entry, Settings, docker_command, generate_project, validate
from arkane_runner.rate_plot import parse_rate_table
from arkane_runner.excel_export import export_rate_workbook
from zipfile import ZipFile


FIXTURE = """ #p ub3lyp/6-31g(d) opt freq
 Charge = -1 Multiplicity = 2
 Standard orientation:
 ---------------------------------------------------------------------
 Center     Atomic      Atomic             Coordinates (Angstroms)
 Number     Number       Type             X           Y           Z
 ---------------------------------------------------------------------
 1 6 0 0.000000 0.000000 0.000000
 2 1 0 1.080000 0.000000 0.000000
 ---------------------------------------------------------------------
 Frequencies --  -123.40  45.60  78.90
 Normal termination of Gaussian 16
"""


def test_parse_and_detect(tmp_path: Path):
    path = tmp_path / "TS_demo.LOG"; path.write_text(FIXTURE)
    data = parse_gaussian(path)
    assert (data.charge, data.multiplicity) == (-1, 2)
    assert len(data.atoms) == 2 and data.frequencies[0] == -123.4
    assert data.model_chemistry.lower() == "b3lyp/6-31g(d)"
    assert data.bonds == {"1-2": 1} and detect_role(path) == "TS"


def test_conservative_valence():
    atoms = [Atom("H", 0, 0, 0), Atom("H", .7, 0, 0), Atom("H", -.7, 0, 0)]
    assert len(infer_bonds(atoms)) == 1


def test_validation_and_docker(tmp_path: Path):
    paths = []
    for name in ("Reag_a.log", "Prod_b.log", "TS_c.log"):
        p = tmp_path / name; p.write_text(FIXTURE); paths.append(p)
    entries = [Entry(parse_gaussian(p), detect_role(p), p.stem) for p in paths]
    assert validate(entries, Settings()) == []
    program, args = docker_command(tmp_path, Settings(force_amd64=True))
    assert program == "docker" and args[2:4] == ["--platform", "linux/amd64"]
    assert args[-5:] == ["--entrypoint", "/usr/bin/bash", "reactionmechanismgenerator/rmg:4.0.0", "-lc", "conda run -n rmg_env python /rmg/RMG-Py/Arkane.py input.py"]


def test_generated_arkane_4_input_places_tunneling_on_reaction(tmp_path: Path):
    entries = []
    for name in ("Reag_a.log", "Prod_b.log", "TS_c.log"):
        path = tmp_path / name
        path.write_text(FIXTURE)
        entries.append(Entry(parse_gaussian(path), detect_role(path), path.stem))
    text = generate_project(tmp_path, entries, Settings(tunneling="Eckart")).read_text()
    reaction_block, kinetics_block = text.split("kinetics(")
    assert "modelChemistry = 'b3lyp/6-31g(d)'" in text
    assert "thermo('Reag_a', 'NASA')" in text
    assert "thermo('Prod_b', 'NASA')" in text
    assert "statmech('TS_c')" in text
    assert "tunneling='Eckart'" in reaction_block
    assert "tunneling=" not in kinetics_block


def test_parse_forward_rate_table(tmp_path: Path):
    output = tmp_path / "output.py"
    output.write_text("""# Temp. k (TST) Tunneling k (TST+T) Units
# ===== === === ===
# 300 K 1.00e+02 1.5 1.50e+02 s^-1
# 500 K 2.00e+03 1.2 2.40e+03 s^-1
# ===== === === ===
# 300 K 9.0e+09 8.0e+09 7.0e+09 s^-1
""")
    points = parse_rate_table(output)
    assert [point.temperature for point in points] == [300, 500]
    assert points[0].corrected == 150


def test_excel_export_contains_data_and_chart(tmp_path: Path):
    output = tmp_path / "output.py"
    output.write_text("""# Temp. k (TST) Tunneling k (TST+T) Units
# ===== === === ===
# 300 K 1.00e+02 1.5 1.50e+02 s^-1
# 500 K 2.00e+03 1.2 2.40e+03 s^-1
# ===== === === ===
""")
    workbook = export_rate_workbook(output, tmp_path / "rates.xlsx")
    with ZipFile(workbook) as archive:
        assert "xl/charts/chart1.xml" in archive.namelist()
        sheet = archive.read("xl/worksheets/sheet1.xml").decode()
        chart = archive.read("xl/charts/chart1.xml").decode()
    assert "Temperature (K)" in sheet and "150" in sheet
    assert "Forward rate constants" in chart and "$D$6:$D$7" in chart
