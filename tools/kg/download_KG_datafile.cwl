cwlVersion: v1.0
class: CommandLineTool
baseCommand: download_KG_datafile.py
label: "Downloads a single file from a dataset identified by an EBRAINS KnowledgeGraph UUID."
doc: |
  Downloads one file from a dataset version in the EBRAINS Knowledge Graph, given the dataset
  version's UUID and the file's path within the dataset. It needs an EBRAINS token that gives
  access to the dataset; downloading means accepting the EBRAINS terms of use. It also outputs
  the file's ID in the Knowledge Graph, which provenance records can use to reference it.
hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/kg:latest
  # keeps the token out of cwltool's logs; other runners ignore this hint
  cwltool:Secrets:
    secrets: [token]
requirements:
  InlineJavascriptRequirement: {}
  # the token goes to the tool in a file, not on the command line, where `ps` and logs would show it
  InitialWorkDirRequirement:
    listing:
      - entryname: ebrains_token
        entry: $(inputs.token)
arguments: [--token-file, ebrains_token]
inputs:
  token:
    type: string
  dataset_version_uuid:
    type: string
    inputBinding:
      position: 3
  datafile_path:
    type: string
    inputBinding:
      position: 4
outputs:
  downloaded_data:
    type: File
    outputBinding:
      glob: $('downloads/' + inputs.datafile_path)
  downloaded_data_file_id:
    type: string
    label: "The ID of the downloaded file in the KG"
    outputBinding:
      glob: datafile_id.txt
      loadContents: true
      outputEval: $(self[0].contents.trim())


s:keywords: ["data transfer"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0002-4793-7541
    s:name: Andrew P. Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/
 cwltool: http://commonwl.org/cwltool#

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
