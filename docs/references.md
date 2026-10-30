# References

Source keys used in docstrings (*References* section), model cards and tests
(ROADMAP 4.2). Equations are cited with the key and their original number, e.g.
`JKSM6 M200.4`.

Every entry starts as **pendiente de verificación** (pending verification): it was transcribed from
ROADMAP section 11 or from a model card and must be checked against the original publication (authors, year,
title, volume, pages) when the first model card that cites it is written. Mark an entry as
verified by replacing the status with `verificada YYYY-MM-DD` and adding the pages or DOI.

## Literature (F1 / F2)

| Key | Reference | Status |
|---|---|---|
| `AUSTIN1984` | Austin, L.G., Klimpel, R.R., Luckie, P.T. (1984). *Process Engineering of Size Reduction: Ball Milling*. SME. | pendiente de verificación |
| `GAUDIN1926` | Gaudin, A.M. (1926). An investigation of crushing phenomena. *Transactions AIME* 73, 253–316. Cited by `core.psd.gaudin_schuhmann`. | pendiente de verificación |
| `GUTIERREZ1986` | Gutiérrez, L., Sepúlveda, J.E. (1986). *Dimensionamiento y optimización de plantas concentradoras mediante técnicas de modelación matemática*. CIMM, Santiago (special publication). Source of the CIMM hydrocyclone correlations implemented by Moly-Cop `CycloSim_Single` (as the workbook states); cited only to explain that difference; not read. | pendiente de verificación |
| `HERBST1980` | Herbst, J.A., Fuerstenau, D.W. (1980). Scale-up procedure for continuous grinding mill design using population balance models. *Int. J. Miner. Process.* 7. | pendiente de verificación |
| `HOGG1972` | Hogg, R., Fuerstenau, D.W. (1972). Power relationships for tumbling mills. *Trans. SME-AIME* 252. | pendiente de verificación |
| `KING2001` | King, R.P. (2001). *Modeling and Simulation of Mineral Processing Systems*, 1st ed. Butterworth-Heinemann, Oxford. ISBN 0-7506-4884-8. Cited in H2: section 4.5, Eqs 4.149–4.160 (pp. 119–120, classification functions and sharpness index), Illustrative Example 4.5 (pp. 120–121, density correction and bypass), section 4.5.7, Eqs 4.161–4.169 (pp. 121–123, Plitt hydrocyclone model). Printed page = PDF page − 11 in the local copy. | verificada 2026-10-30 (pages checked against a copy of the book; printed page numbers) |
| `KING2012` | King, R.P. (2012). *Modeling and Simulation of Mineral Processing Systems*, 2nd ed. SME. Not cited by any H1 model (listed in ROADMAP section 11 for H3b). | pendiente de verificación |
| `LEROUX2013` | Le Roux, J.D., Craig, I.K., Hulbert, D.G., Hinde, A.L. (2013). Analysis and validation of a run-of-mine ore grinding mill circuit model for process control. *Minerals Engineering* 43–44. | pendiente de verificación |
| `FLINTOFF1987` | Flintoff, B.C., Plitt, L.R., Turak, A.A. (1987). Cyclone modelling: a review of present technology. *CIM Bulletin* 80 (905), 39–50. Cited through NAPIER1996 and WILLS2016 for the modified Plitt model; not read. | pendiente de verificación |
| `NAG1978` | Nageswararao, K. (1978). *Further developments in the modelling and scale-up of industrial hydrocyclones*. PhD thesis, University of Queensland. | pendiente de verificación |
| `NAPIER1996` | Napier-Munn, T.J., Morrell, S., Morrison, R.D., Kojovic, T. (1996). *Mineral Comminution Circuits: Their Operation and Optimisation*. JKMRC Monograph Series in Mining and Mineral Processing 2. Julius Kruttschnitt Mineral Research Centre, University of Queensland, Brisbane. Cited in H1: Table 4.1 (p. 62, F80 and P80 of a Bond test), Table 5.5 (p. 126, % solids of balanced cyclone streams), chapter 12: Eqs 12.1–12.11 (pp. 276–284, efficiency curves, Kelsall correction, Reid/Plitt and Whiten functions), Eq. 12.35 (p. 314, density correction of d50c), Eqs 12.36–12.39 (p. 315, Plitt model), p. 319 (diameter range of the empirical cyclone models); Appendix 3: Table A3.1 (p. 378, Tyler equivalents), Eqs A3.3–A3.6 (p. 385, Gaudin-Schuhmann and Rosin-Rammler) and Table A3.2 (pp. 384–386, fitted RR and GGS parameters). | verificada 2026-10-27 (pages checked against a copy of the book; printed page numbers) |
| `NAPIER2014` | Napier-Munn, T.J. (2014). *Statistical Methods for Mineral Engineers: How to Design Experiments and Analyse Data*. JKMRC Monograph Series in Mining and Mineral Processing 5. Julius Kruttschnitt Mineral Research Centre, University of Queensland, Brisbane. ISBN 978-0-9803622-4-4. Cited in H1: Example 3.9 (pp. 96–97, % solids from a Marcy-scale pulp density) and section 13.5 (pp. 553–559, P80 and P50 from fitted Rosin-Rammler parameters). Cited in H2: Examples 6.9–6.10 (pp. 272–275, Whiten curve with bypass fitted to cyclone data, standard errors) and 6.14 (pp. 285–286, Reid-Plitt curve, linearised and non-linear fits). | verificada 2026-10-28 (pages checked against a copy of the book; printed page numbers) |
| `NIST811` | Thompson, A., Taylor, B.N. (2008). *Guide for the Use of the International System of Units (SI)*. NIST Special Publication 811, appendix B.8 (factors for units listed alphabetically). Cited by `metalurgia.conversions`; used in `tests/test_conversions.py` (reference layer). | verificada 2026-10-27 (edición web del NIST, apéndice B.8: inch, foot, psi, bar, gallon (U.S.), ton short, horsepower) |
| `PLITT1976` | Plitt, L.R. (1976). A mathematical model of the hydrocyclone classifier. *CIM Bulletin* 69. | pendiente de verificación |
| `ROSIN1933` | Rosin, P., Rammler, E. (1933). The laws governing the fineness of powdered coal. *Journal of the Institute of Fuel* 7, 29–36. Cited by `core.psd.rosin_rammler`. | pendiente de verificación |
| `SALAZAR2009` | Salazar, J.L., Magne, L., Acuña, G., Concha, F. (2009). Dynamic modelling and simulation of semi-autogenous mills. *Minerals Engineering* 22. | pendiente de verificación |
| `SCHUHMANN1940` | Schuhmann, R. (1940). Principles of comminution, I: size distribution and surface calculations. *AIME Technical Publication* 1189. Cited by `core.psd.gaudin_schuhmann`. | pendiente de verificación |
| `VALERY1995` | Valery, W., Morrell, S. (1995). The development of a dynamic model for autogenous and semi-autogenous grinding. *Minerals Engineering* 8. | pendiente de verificación |
| `WHITEN1972` | Whiten, W.J. (1972). The simulation of crushing plants with models developed using multiple spline regression. *J. S. Afr. Inst. Min. Metall.* 72. | pendiente de verificación |
| `WILLS2006` | Wills, B.A., Napier-Munn, T.J. (2006). *Wills' Mineral Processing Technology: An Introduction to the Practical Aspects of Ore Treatment and Mineral Recovery*, 7th ed. Butterworth-Heinemann (Elsevier). ISBN 0-7506-4450-8. Cited in H2: chapter 9, Eq. 9.15 and Table 9.1 (pp. 215–216, partition curve from the products of a cyclone), Eq. 9.17 (p. 216, Plitt cut size). Cited in H1: chapter 3, Eqs 3.6–3.11 and Examples 3.1–3.4 and 3.7–3.9 (pp. 52–54, 68–69: pulp relations and dilution ratios); chapter 4, Table 4.3 (p. 94, sieve test); chapter 9, text examples on pp. 215 and 218 (pulp properties of cyclone streams). | verificada 2026-10-27 (pages checked against a copy of the book; printed page numbers) |
| `WILLS2016` | Wills, B.A., Finch, J.A. (2016). *Wills' Mineral Processing Technology: An Introduction to the Practical Aspects of Ore Treatment and Mineral Recovery*, 8th ed. Butterworth-Heinemann (Elsevier). ISBN 978-0-08-097053-0. Cited in H1: Examples 3.4–3.7 (p. 61; the 7th-edition Examples 3.1–3.4), 3.17 and 3.18 (p. 86), Table 4.3 (p. 95), Example 8.1 (p. 182), Example 9.4 (p. 216), Table 11.1 (pp. 254–255), Table 11.5 (p. 262) and Example 12.2 (p. 324). Cited in H2: Eq. 9.18a (p. 205, Plitt partition curve), Example 9.2 (pp. 206–207, actual and corrected partition), Eq. 9.22 (p. 211, Plitt cut size, printed with exp(0.06 Cv) where NAPIER1996 and WILLS2006 have 0.063), Eq. 11.9 (p. 263, partition with two short-circuit fractions). Two printings differ in Example 3.5: one corrects stream 2 to 2.95 t/h (total 5.68 t/h), the other keeps the 7th-edition 1.82 t/h (4.55 t/h). Also cited for the definition of the Tyler series (ch. 4) in `core.size_series`, a page not yet checked. | verificada 2026-10-28 (pages checked against a copy of the book; printed page numbers) |

## Reference software (F3, numerical oracles only)

Never a source of equations (ROADMAP P7, 4.2). Listed so that oracle cases and "differences
from reference software" sections can cite them by key.

| Key | Software | Status |
|---|---|---|
| `JKSM6` | JKSimMet 6.2 and its help manual (*JKSimMet V6 Help*), JKTech. Cited in H2 for the efficiency curve of models 200/201 (M200.11–M200.13) and the simple efficiency curves of models 210/211 (equations numbered in the manual; no manual text is reproduced). The manual counts as F2. | pendiente de verificación |
| `MC3` | Moly-Cop Tools, version 3.0 (Excel workbooks). H1 oracle cases from `Utilities/`: Std Sieve Series, Mixer, Flow Splitter, Diluter, Slurries, Size Distribution, Size Distribution_Fit, Size Distribution GGS-RR, Conv. Factors (`docs/dev/oraculos.md`). H2: `Hydrocyclones/CycloSim_Single.xlsx`. | pendiente de verificación |
| `MODSIM3` | ModSim 3.6 (student edition); documentation = `KING2012`. | pendiente de verificación |
