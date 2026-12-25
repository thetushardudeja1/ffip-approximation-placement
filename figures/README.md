# Figures

| Figure | File | Shows |
|---|---|---|
| 1 | `architecture/fig01a`, `fig01b`, `fig01c` | Classical, FIP and FFIP data paths |
| 2 | `architecture/fig02_tpe_analysis` | Where an error enters and how it reaches the output |
| 3 | `architecture/fig03_processing_elements` | The three processing elements |
| 4 | `architecture/fig04_streaming_array` | Streaming array with shared alpha and beta |
| 5 | `results/fig05_error_model` | Predicted and measured error |
| 6 | `results/fig06_rtl_error` | Error in the RTL, and re-seeding |
| 7 | `results/fig07_network_accuracy` | Accuracy of both networks |
| 8 | `results/fig08_site_D_in_networks` | Re-seeding and single layers at site D |
| 9 | `results/fig09_area_power` | Area, power, clock and array size |
| 10 | `results/fig10_power_vs_accuracy` | Power against accuracy loss |

Each figure is a vector PDF and a PNG. `python figures/plot_results.py` draws Figs. 5 to 10 again. `data/` has the data of Fig. 5(a), (b) and (d); all other data is in `results/`.

Explanations are in [docs/RESULTS.md](../docs/RESULTS.md).
