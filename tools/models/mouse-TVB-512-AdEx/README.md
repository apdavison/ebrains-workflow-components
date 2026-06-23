# mouse-TVB-512-AdEx

A CWL simulation component for the **mouse TVB-AdEx model**: a 512-region mouse
cortical network of Adaptive Exponential (AdEx) mean-field nodes,
coupled through a mouse connectome, simulated with
[The Virtual Brain](https://www.thevirtualbrain.org/).

## What it does

`simulate.cwl` runs a single simulation and writes a standardised **Neo/NIX** file.
The spike-frequency adaptation parameter `b_e` is provided as an input.
The output files is structured as follows:

- one `Segment`, named after the condition (e.g. `b_e=60`);
- one `AnalogSignal` per exported model variable — `firing_rate_exc`/`inh`
  (Hz) and `adaptation_exc`/`inh` (nA) — with channels = brain regions;
- the full TVB `parameter.json` kept in the Block annotations for provenance.

To run a parameter sweep, run the component under a workflow-level
`scatter` over `b_e` values, then gather the per-condition files with the
`neo/merge_blocks` component into a single multi-segment file before plotting.

## Scientific background

Varying `b_e` moves the network between dynamical regimes: low adaptation gives
asynchronous-irregular (wake-like) activity; high adaptation (e.g. 60 pA) gives
slow-wave Up/Down oscillations (sleep-like). See Goldman et al. 2022
(*Front. Comput. Neurosci.* 16:1058957) and Goldman, Sacha, Kusch & Destexhe
2023 (bioRxiv 2023.08.03.551869).

## Provenance

The model/connectivity code in `image/` (`Zerlaut.py`,
`nuu_tools_simulation.py`, `nuu_parameter_Mouse_512.py`,
`Connectivity_nuria_v1.h5`) originates from the Human Brain Project SGA3 "Showcase 3"
mouse TVB-AdEx model of Lionel Kusch & Núria Tort-Colet.

Notes:
- The first-order Zerlaut model (`Zerlaut_matteo`, which depends on the
  `tvb_model_reference` package) is not bundled here; only the default
  second-order model (`matteo=False`) is supported.
- The spontaneous-activity protocol (stimulus off) and the mouse connectome are
  fixed in the image; only experiment-level parameters are exposed as inputs.
