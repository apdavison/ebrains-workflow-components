# EBRAINS Workflow Library (EWL)

This repository contains a library of [CWL](https://www.commonwl.org) components
for use in building neuroscience data analysis workflows, together with example
workflows that combine them.

What makes them "EBRAINS" components?
- While some of the components can be used in any environment, others are closely tied to the [EBRAINS research infrastructure](https://www.ebrains.eu/), in particular to how data and metadata are stored, and/or require the user to have an EBRAINS account.
- The components run in computational environments built from the EBRAINS software distribution.
- The components are (will be soon!) available in the EBRAINS workflow execution environment.
- Development of this library is funded by the EU Horizon Europe EBRAINS-2.0 grant ([Grant agreement 101147319](https://cordis.europa.eu/project/id/101147319)).

## What's here

- **[`tools/`](tools/)**: the components. Each is a CWL wrapper around a tool, with the
  container image it runs in and a test. They cover downloading data from the EBRAINS
  Knowledge Graph or from a URL, uploading results to EBRAINS Bucket storage, signal
  processing with [Elephant](https://elephant.readthedocs.io), electrophysiological feature
  extraction with [BluePyEfe](https://github.com/BlueBrain/BluePyEfe), neuron morphology
  processing with [morph-tool](https://github.com/BlueBrain/morph-tool), network
  simulation with [NEST](https://www.nest-simulator.org), and the analysis of waves of
  cortical activity with [Cobrawap](https://cobrawap.readthedocs.io).
- **[`examples/`](examples/README.md)**: example workflows that chain the components
  together, each with an `inputs.yaml` you can edit and run.
- **[`components.yaml`](components.yaml)** and **[`release/`](release/)**: the release
  manifest and the code that produces releases.

## Releases

Each [release](https://gitlab.ebrains.eu/workflows/ewl/-/releases) publishes the components
and examples at permanent URLs in the EBRAINS Data Proxy, with their container images pinned
by digest, and registers each component and example version in the EBRAINS Knowledge Graph.
A released component can be used in your own workflow directly from its URL, without cloning
this repository: see the [users' guide](docs/users.md).

## Documentation

Full documentation lives in [`docs/`](docs/README.md):

- **[Users](docs/users.md)** — running the example workflows and building your own from the components.
- **[Developers](docs/developers.md)** — adding new components and example workflows.
- **[Maintainers](docs/maintainers.md)** — cutting releases (digest-pinning, Knowledge Graph registration, bundle publishing).

The example workflows have their own quickstart: [examples/README.md](examples/README.md).

## License

MIT: see [LICENSE.txt](LICENSE.txt).

## Authors

See [AUTHORS.md](AUTHORS.md).

## Acknowledgments

This project has received funding from the European Union’s Horizon Europe Programme under the Specific Grant Agreement No. 101147319 (EBRAINS 2.0 Project).
