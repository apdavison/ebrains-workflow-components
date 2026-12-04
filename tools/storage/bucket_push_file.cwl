#!/usr/bin/env cwltool

cwlVersion: v1.2
class: CommandLineTool
baseCommand: bucket_push_file.py
label: "Push files to an EBRAINS Collaboratory Bucket"
doc: |
  Uploads one or more files to a folder in an EBRAINS Collaboratory Bucket, through the EBRAINS
  Data Proxy. It needs an EBRAINS token with write access to the bucket. For each uploaded file it
  outputs its location (URL) and checksum.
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
  files:
    type:
        type: array
        items: File
    inputBinding:
      position: 4

outputs:
  remote_files:
    type:
      type: array
      items:
        type: record
        fields:
          location: string
          basename: string?
          checksum: string?
          size: long?
          format: string?


s:keywords: ["data transfer"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0002-8306-0759
    s:name: Arnau Manasanch
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/714f39b8-9fd0-46cd-be4f-9112c87cfe3f
    s:name: Eleni Mathioulaki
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
