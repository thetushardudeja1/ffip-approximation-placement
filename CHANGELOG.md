# Changes

## 25 December 2026, third update

- README and results page rewritten in much more detail. Project report added as PDF, single column with index.
- Explanation of the FFIP error corrected: the stored sum drifts by about 0.5 per column, and most of the error at `L = 2` comes from this drift, not from overflow. The measured values did not change. New script and data: `results/model/ffip_drift`.

## 25 December 2026, second update

- New pages: methods, RTL reference, all logged results as tables, questions and answers.
- A guide in each main folder.
- `docs/make_tables.py` writes the result tables from the logged files.
- Code comments shortened and corrected: old power values and working notes removed, and beta described as in the streaming arrays. No change to the logic of the designs or scripts.

## 25 December 2026

- Repository reorganized. RTL, Python models, ASIC scripts, logged results and documentation added.
- Power now comes from netlist simulation with delays. The saving of exact FIP is 29.6 %. The earlier value of 18.8 % came from RTL activity without delays.
- Networks evaluated on all 10,000 test images. The earlier version used 2000.
- Place-and-route results, a clock study, two more approximate adders and the re-seeding study added.

## 18 October 2026

- First public version with figures and a summary of the results.
