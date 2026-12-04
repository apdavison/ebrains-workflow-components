#!/usr/bin/env cwltool

cwlVersion: v1.2
class: CommandLineTool
baseCommand: bucket_check_access.py
label: "Check write access to an EBRAINS Collaboratory Bucket"
doc: |
  Checks that an EBRAINS token gives write access to a bucket, by asking the EBRAINS Data Proxy for
  an upload URL, without uploading anything. Run it as a workflow's first step, and feed its
  `checked_bucket_id` output to the step that uploads the results, so that a wrong bucket or missing access
  fails the workflow at its start rather than after its processing steps.
requirements:
  NetworkAccess:
     networkAccess: true
  # the token goes to the tool in a file, not on the command line, where `ps` and logs would show it
  InitialWorkDirRequirement:
    listing:
      - entryname: ebrains_token
        entry: $(inputs.token)
hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/storage:latest
  # keeps the token out of cwltool's logs; other runners ignore this hint
  cwltool:Secrets:
    secrets: [token]
arguments: [--token-file, ebrains_token]

inputs:
  bucket_id:
    type: string
    inputBinding:
      position: 1
  target_folder:
    type: string
    inputBinding:
      position: 2
  token:
    type: string

outputs:
  checked_bucket_id:
    type: string
    label: "The bucket checked, to pass on to the upload step"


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
