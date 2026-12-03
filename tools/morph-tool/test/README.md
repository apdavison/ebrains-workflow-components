The workflow **test.cwl** tests the morph-tool components, except convert-folder, with 2 different files
- **2013_03_06_cell08_876_H41_05_Cell2.ASC** ([DOI](https://doi.org/10.25493/HW89-4SD))
- **2013_03_06_cell11_1125_H41_06.ASC** ([DOI](https://doi.org/10.25493/D9AF-Z08))

Run it as CI does:

```
cwltool test.cwl inputs.yaml
```

The diff is run twice, comparing the first morphology with itself and with the second one, and the
test fails unless the first comparison reports the morphologies identical and the second reports a
difference (the `identical` output of diff.cwl).

The other steps use the first morphology. The second can't be simplified to SWC as it is: it has a
section with a single child, which SWC can't represent, so it would need sanitizing first.
