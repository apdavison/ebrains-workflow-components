#!/usr/bin/env cwltool
# Stands in for tools/storage/download_url.cwl: a string input url and a File output downloaded_file
cwlVersion: v1.2
class: CommandLineTool
label: "Download a file (fixture)"
baseCommand: [curl, --silent, --show-error, --fail, --location, --remote-name]
requirements:
  NetworkAccess:
    networkAccess: true
hints:
  DockerRequirement:
    dockerPull: example.org/fixtures/curl:1.0
inputs:
  url:
    type: string
    inputBinding:
      position: 1
outputs:
  downloaded_file:
    type: File
    outputBinding:
      glob: "*"
s:keywords: ["data transfer"]
$namespaces:
  s: https://schema.org/
