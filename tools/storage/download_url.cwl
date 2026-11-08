#!/usr/bin/env cwltool

cwlVersion: v1.2
class: CommandLineTool
baseCommand: download_url.py
label: "Download a file from a URL"
doc: |
  Downloads a file from an http or https URL, and outputs it as a local file.

  A workflow can take a File input given by its URL directly, and some tools read such files
  without first copying them. Use this component instead when the provenance record should include
  the file's content: the downloaded file is recorded with its checksum and size, and the
  conversion to an EBRAINS provenance record gives the remote file (by its URL) the same checksum,
  since the download is a copy of it.

  The file is named after the last segment of the URL's path (e.g. "a%20b.swc" gives "a b.swc"),
  unless a file name is given.
requirements:
  NetworkAccess:
     networkAccess: true
hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/storage:latest

inputs:
  url:
    type: string
    label: "URL of the file to download (http or https)"
    inputBinding:
      position: 1
  file_name:
    type: string?
    label: "Name of the downloaded file (default: the last segment of the URL's path)"
    inputBinding:
      prefix: --file-name
      position: 2

outputs:
  downloaded_file:
    type: File
    outputBinding:
      # the tool writes only the downloaded file to its output directory
      glob: "*"


s:keywords: ["data transfer"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0002-4793-7541
    s:name: Andrew P. Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:programmingLanguage: Python


$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
