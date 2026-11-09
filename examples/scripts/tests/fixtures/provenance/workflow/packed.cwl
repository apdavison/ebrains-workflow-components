{
    "$graph": [
        {
            "class": "CommandLineTool",
            "label": "Concatenate files (fixture)",
            "baseCommand": [
                "sh",
                "-c",
                "shift; cat \"$@\"",
                "concat"
            ],
            "hints": [
                {
                    "dockerPull": "example.org/fixtures/coreutils:1.0",
                    "class": "DockerRequirement"
                }
            ],
            "stdout": "combined.txt",
            "inputs": [
                {
                    "type": {
                        "type": "array",
                        "items": "File"
                    },
                    "inputBinding": {
                        "position": 2
                    },
                    "id": "#concat.cwl/files"
                },
                {
                    "type": "string",
                    "inputBinding": {
                        "position": 1
                    },
                    "id": "#concat.cwl/token"
                }
            ],
            "id": "#concat.cwl",
            "https://schema.org/keywords": [
                "neuron morphology"
            ],
            "outputs": [
                {
                    "type": "File",
                    "id": "#concat.cwl/combined",
                    "outputBinding": {
                        "glob": "combined.txt"
                    }
                }
            ]
        },
        {
            "class": "CommandLineTool",
            "label": "Count lines (fixture)",
            "baseCommand": [
                "wc",
                "-l"
            ],
            "requirements": [
                {
                    "class": "InlineJavascriptRequirement"
                }
            ],
            "hints": [
                {
                    "dockerPull": "example.org/fixtures/coreutils:1.0",
                    "class": "DockerRequirement"
                }
            ],
            "stdout": "$(inputs.input_file.nameroot)-count.txt",
            "inputs": [
                {
                    "type": "File",
                    "inputBinding": {
                        "position": 1
                    },
                    "id": "#count.cwl/input_file"
                }
            ],
            "outputs": [
                {
                    "type": "File",
                    "id": "#count.cwl/count",
                    "outputBinding": {
                        "glob": "$(inputs.input_file.nameroot)-count.txt"
                    }
                },
                {
                    "type": {
                        "type": "record",
                        "fields": [
                            {
                                "type": "string",
                                "outputBinding": {
                                    "outputEval": "$(inputs.input_file.basename)"
                                },
                                "name": "#count.cwl/summary/name"
                            },
                            {
                                "type": [
                                    "null",
                                    "string"
                                ],
                                "outputBinding": {
                                    "outputEval": "$(null)"
                                },
                                "name": "#count.cwl/summary/note"
                            }
                        ]
                    },
                    "id": "#count.cwl/summary"
                }
            ],
            "id": "#count.cwl",
            "https://schema.org/keywords": [
                "data analysis"
            ]
        },
        {
            "class": "CommandLineTool",
            "label": "Download a file (fixture)",
            "baseCommand": [
                "curl",
                "--silent",
                "--show-error",
                "--fail",
                "--location",
                "--remote-name"
            ],
            "requirements": [
                {
                    "networkAccess": true,
                    "class": "NetworkAccess"
                }
            ],
            "hints": [
                {
                    "dockerPull": "example.org/fixtures/curl:1.0",
                    "class": "DockerRequirement"
                }
            ],
            "inputs": [
                {
                    "type": "string",
                    "inputBinding": {
                        "position": 1
                    },
                    "id": "#download.cwl/url"
                }
            ],
            "outputs": [
                {
                    "type": "File",
                    "outputBinding": {
                        "glob": "*"
                    },
                    "id": "#download.cwl/downloaded_file"
                }
            ],
            "id": "#download.cwl",
            "https://schema.org/keywords": [
                "data transfer"
            ]
        },
        {
            "class": "Workflow",
            "label": "Converter test fixture",
            "requirements": [
                {
                    "class": "InlineJavascriptRequirement"
                },
                {
                    "class": "MultipleInputFeatureRequirement"
                }
            ],
            "inputs": [
                {
                    "type": "string",
                    "id": "#main/file_url"
                },
                {
                    "type": "File",
                    "id": "#main/remote_file"
                },
                {
                    "type": "string",
                    "id": "#main/token"
                }
            ],
            "outputs": [
                {
                    "type": "File",
                    "outputSource": "#main/concat/combined",
                    "id": "#main/combined"
                },
                {
                    "type": "File",
                    "outputSource": "#main/list/listing",
                    "id": "#main/listing"
                },
                {
                    "type": "File",
                    "outputSource": "#main/describe/note",
                    "id": "#main/note"
                }
            ],
            "steps": [
                {
                    "run": "#concat.cwl",
                    "in": [
                        {
                            "source": [
                                "#main/count_remote/count",
                                "#main/count_download/count",
                                "#main/describe/note"
                            ],
                            "linkMerge": "merge_flattened",
                            "id": "#main/concat/files"
                        },
                        {
                            "source": "#main/token",
                            "id": "#main/concat/token"
                        }
                    ],
                    "out": [
                        "#main/concat/combined"
                    ],
                    "id": "#main/concat"
                },
                {
                    "run": "#count.cwl",
                    "in": [
                        {
                            "source": "#main/download/downloaded_file",
                            "id": "#main/count_download/input_file"
                        }
                    ],
                    "out": [
                        "#main/count_download/count",
                        "#main/count_download/summary"
                    ],
                    "id": "#main/count_download"
                },
                {
                    "run": "#count.cwl",
                    "in": [
                        {
                            "source": "#main/remote_file",
                            "id": "#main/count_remote/input_file"
                        }
                    ],
                    "out": [
                        "#main/count_remote/count",
                        "#main/count_remote/summary"
                    ],
                    "id": "#main/count_remote"
                },
                {
                    "run": {
                        "class": "ExpressionTool",
                        "inputs": [
                            {
                                "type": "File",
                                "id": "#main/describe/run/remote"
                            }
                        ],
                        "outputs": [
                            {
                                "type": "File",
                                "id": "#main/describe/run/note"
                            }
                        ],
                        "expression": "${\n  return {\"note\": {\"class\": \"File\", \"basename\": \"note.txt\",\n                   \"contents\": \"Counted the lines of \" + inputs.remote.basename + \"\\n\"}};\n}\n"
                    },
                    "in": [
                        {
                            "source": "#main/remote_file",
                            "id": "#main/describe/remote"
                        }
                    ],
                    "out": [
                        "#main/describe/note"
                    ],
                    "id": "#main/describe"
                },
                {
                    "run": "#download.cwl",
                    "in": [
                        {
                            "source": "#main/file_url",
                            "id": "#main/download/url"
                        }
                    ],
                    "out": [
                        "#main/download/downloaded_file"
                    ],
                    "id": "#main/download"
                },
                {
                    "run": "#gather.cwl",
                    "in": [
                        {
                            "source": [
                                "#main/count_remote/count",
                                "#main/count_download/count"
                            ],
                            "linkMerge": "merge_flattened",
                            "id": "#main/gather/files"
                        },
                        {
                            "default": [
                                "first",
                                "second"
                            ],
                            "id": "#main/gather/labels"
                        }
                    ],
                    "out": [
                        "#main/gather/gathered",
                        "#main/gather/gathered_file_ids"
                    ],
                    "id": "#main/gather"
                },
                {
                    "run": "#list.cwl",
                    "in": [
                        {
                            "source": "#main/gather/gathered",
                            "id": "#main/list/folder"
                        }
                    ],
                    "out": [
                        "#main/list/listing"
                    ],
                    "id": "#main/list"
                }
            ],
            "id": "#main"
        },
        {
            "class": "CommandLineTool",
            "label": "Gather files (fixture)",
            "baseCommand": [
                "sh",
                "-c",
                "mkdir gathered; n=0\nwhile [ $# -gt 0 ]; do\n  if [ \"$1\" = --file ]; then n=$((n + 1)); cp \"$2\" \"gathered/$n-$(basename \"$2\")\"; shift 2; else shift; fi\ndone\n",
                "gather"
            ],
            "requirements": [
                {
                    "class": "InlineJavascriptRequirement"
                }
            ],
            "hints": [
                {
                    "dockerPull": "example.org/fixtures/coreutils:1.0",
                    "class": "DockerRequirement"
                }
            ],
            "inputs": [
                {
                    "type": {
                        "type": "array",
                        "items": "File",
                        "inputBinding": {
                            "prefix": "--file"
                        }
                    },
                    "inputBinding": {
                        "position": 2
                    },
                    "id": "#gather.cwl/files"
                },
                {
                    "type": {
                        "type": "array",
                        "items": "string"
                    },
                    "inputBinding": {
                        "position": 1,
                        "prefix": "--labels"
                    },
                    "id": "#gather.cwl/labels"
                }
            ],
            "outputs": [
                {
                    "type": "Directory",
                    "outputBinding": {
                        "glob": "gathered"
                    },
                    "id": "#gather.cwl/gathered"
                },
                {
                    "type": {
                        "type": "array",
                        "items": "string"
                    },
                    "outputBinding": {
                        "outputEval": "${ return inputs.files.map(function (f, i) { return \"00000000-0000-0000-0000-00000000000\" + (i + 1); }); }\n"
                    },
                    "id": "#gather.cwl/gathered_file_ids"
                }
            ],
            "id": "#gather.cwl",
            "https://schema.org/keywords": [
                "data transfer"
            ]
        },
        {
            "class": "CommandLineTool",
            "label": "List a folder (fixture)",
            "baseCommand": [
                "ls",
                "-1"
            ],
            "hints": [
                {
                    "dockerPull": "example.org/fixtures/coreutils:1.0",
                    "class": "DockerRequirement"
                }
            ],
            "stdout": "listing.txt",
            "inputs": [
                {
                    "type": "Directory",
                    "inputBinding": {
                        "position": 1
                    },
                    "id": "#list.cwl/folder"
                }
            ],
            "outputs": [
                {
                    "type": "File",
                    "id": "#list.cwl/listing",
                    "outputBinding": {
                        "glob": "listing.txt"
                    }
                }
            ],
            "id": "#list.cwl",
            "https://schema.org/keywords": [
                "data analysis"
            ]
        }
    ],
    "cwlVersion": "v1.2"
}