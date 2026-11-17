# Gaussian to MESS

In the MESS tab set temperature and pressure, then click **Choose files…**.
Select Gaussian logs together to open the conversion window with those files already loaded.
Alternatively, select one prepared `.inp`/`.mess` file to use it directly.
In the conversion window, **Add .log files…** or drag-and-drop can add more logs.
Reag*/Reactant*, Prod*/Product*, and TS*/Transition* filenames assign roles automatically.
Correct roles in the table as needed. Click a Use cell to include/exclude a file; Remove selected
only removes it from the list, never from disk. Select one reactant, product and TS, then click
**Run MESS with selected logs**. The app creates `.inp` automatically in a new `mess-run-*`
folder beside the reactant log, preserving earlier inputs and outputs.
Collision fields are prefilled with editable default estimates; no confirmation checkbox is required.
Review symmetry factors, TS connectivity and collision assumptions before research use.
The existing MESS runner starts automatically. Its Console, Rate graph and Excel export
show the results when Docker and the MESS image are available. Source logs are unchanged.
If Docker is unavailable, the generated input stays selected so you can click Run MESS later.

## Supported model

This first converter supports one same-formula, same-charge, same-spin isomerization
A ⇌ B with exactly one TS. Use prepared input for multiple wells, bimolecular channels,
spin changes, isotopically substituted systems, or advanced rotor models.

It reads the final normally terminated Gaussian frequency job (including opt+freq linked
jobs), final geometry, molecular mass, frequencies, multiplicity and the Gaussian
`Sum of electronic and zero-point Energies`. Energies are referenced to A and converted
from hartree to kcal/mol. The imaginary TS mode is excluded from the vibrational list.
Wells must have zero imaginary modes, TS exactly one, and the expected number of modes
must be present. The ZPE-corrected barrier must be above both wells.

Model assumptions: unscaled frequencies and Gaussian ZPE, rigid rotors and harmonic
oscillators, no tunneling or hindered rotors, one ground electronic level with spin
degeneracy. These choices are stated in the generated file. Separate single-point energies
are not imported. Numerical convergence of the energy grid requires checking for research use.

Collision numbers initially shown are default estimates, not calculated or validated data.
They can be left unchanged for exploratory runs. The gas mass corresponds to nitrogen,
but the collision parameters are not a validated nitrogen-specific parameter set.
Defaults: gas mass 28.0134 amu, gas epsilon 100 cm^-1 and sigma 3.5 angstrom,
well epsilon 200 cm^-1 and sigma 4 angstrom, energy-transfer factor 200 cm^-1
at 300 K and exponent 0.85. Generated input records these assumptions and values.
Supply justified Lennard-Jones epsilon (cm^-1), sigma (angstrom), gas mass (amu), and
exponential-down factor (cm^-1 at 300 K) and exponent. The two wells share these parameters.
The rotational symmetry factor defaults to 1 and must be reviewed, not assumed correct.

Reference: https://tcg.cse.anl.gov/papr/codes/mess/messmanual_3_23_16.pdf

Tests: `.venv/bin/python -m unittest discover -s tests -p 'test_mess*.py' -v`
