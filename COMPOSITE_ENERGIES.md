# Separate energy and frequency files

1. Add the three geometry/frequency logs as molecules.
2. Assign Reactant, Product and TS roles.
3. Use each row's **Energy file (optional)** button to attach its matching
   single-point CCSD(T) log. The × button removes the attachment.
4. Generate or run Arkane. Pairings are saved on generation and restored when
   scanning the saved project. Original Gaussian logs remain unchanged.

| Role | Geometry/frequencies | Energy |
|---|---|---|
| Reactant | Reag.log | Reag CCSD(t).log |
| TS | TS.log | TS CCSD(t).log |
| Product | C2H5O2.log | C2H5O2 CCSD(t).log |

Do not add all six logs as six molecules. Assign C2H5O2 to Product manually.
Paired logs must match atoms in order, charge, spin and geometry (pair-distance
tolerance 0.001 Å). Use the same energy method and frequency method for all
included molecules. Frequency-free logs belong in the Energy file selector.

Arkane input uses energy//frequency model chemistry. For these files it is
ccsd(t)/6-31+g(d,p)//m062x/6-31+g(d,p). The frequency method determines scaling.
The correlated CCSD(T) electronic energy is used, not the reference SCF energy.
Do not add zero-point energy manually; Arkane obtains it from the frequencies.

This feature applies to Arkane; MESS conversion is unchanged. Atom/bond
correction settings are unchanged. Absolute formation thermochemistry still
requires suitable corrections. Matching geometry does not verify that a TS
connects the chosen wells; check the imaginary mode and, where needed, an IRC.
