#!/usr/bin/env cwl-runner
cwlVersion: v1.2

##### MORPH-TOOL #####
##### Test Workflow  #####
class: Workflow

doc: |
  Tests the morph-tool components on two different morphologies. The diff is run twice, comparing
  the first morphology with itself and with the second one, and the test fails unless the first
  comparison reports them identical and the second reports a difference.

label: morph-tool-test-workflow

requirements:
  InlineJavascriptRequirement: {}

# The inputs for this process.
inputs:

  input_file_morph1: File

  input_file_morph2: File

  rtol: float
  
  atol: float

  quiet: boolean

  noquiet: boolean
  
  epsilon: float

  output_file: string

  output_format:
    type: {type: enum, symbols: [SWC, ASC, H5]}

  nrn_order: boolean

  recenter: boolean

  single_point_soma: boolean

  sanitize: boolean
  
  ensure_NRN_area: boolean

  ncores: int
  

steps:
    test-diff-same:
        run: ../diff.cwl
        in:
            input_file_morph1: input_file_morph1
            input_file_morph2: input_file_morph1
            rtol: rtol
            atol: atol
            quiet: quiet
            noquiet: noquiet
        out: [identical, output_stdout, output_stderr]

    test-diff:
        run: ../diff.cwl
        in:
            input_file_morph1: input_file_morph1
            input_file_morph2: input_file_morph2
            rtol: rtol
            atol: atol
            quiet: quiet
            noquiet: noquiet
        out: [identical, output_stdout, output_stderr]

    check-diff:
        run:
            class: ExpressionTool
            inputs:
                same: boolean
                different: boolean
            outputs:
                ok: boolean
            expression: |
                ${
                  if (!inputs.same) { throw "diff reported a morphology different from itself"; }
                  if (inputs.different) { throw "diff reported two different morphologies as identical"; }
                  return {"ok": true};
                }
        in:
            same: test-diff-same/identical
            different: test-diff/identical
        out: [ok]

    test-simplify:
        run: ../simplify.cwl
        in: 
            epsilon: epsilon
            input_file: input_file_morph1
            output_file: output_file
        out: [output_morph, output_stdout, output_stderr]

    test-soma-surface:
        run: ../soma-surface.cwl
        in:
            quiet: quiet
            noquiet: noquiet
            input_file: input_file_morph1
        out: [output_stdout, output_stderr]

    test-convert-file:
        run: ../convert-file.cwl
        in:
            quiet: quiet
            noquiet: noquiet
            nrn_order: nrn_order
            recenter: recenter
            single_point_soma: single_point_soma
            sanitize: sanitize
            ensure_NRN_area: ensure_NRN_area
            input_morph: input_file_morph1
            output_morph: output_file
        
        out: [output_stdout, output_stderr, output_file]

    make-folder:
        run:
            class: ExpressionTool
            inputs:
                morph1: File
                morph2: File
            outputs:
                folder: Directory
            expression: |
                ${ return {"folder": {"class": "Directory", "basename": "morphologies",
                                      "listing": [inputs.morph1, inputs.morph2]}}; }
        in:
            morph1: input_file_morph1
            morph2: input_file_morph2
        out: [folder]

    test-convert-folder:
        run: ../convert-folder.cwl
        in:
            output_format: output_format
            quiet: quiet
            noquiet: noquiet
            nrn_order: nrn_order
            recenter: recenter
            single_point_soma: single_point_soma
            sanitize: sanitize
            ensure_NRN_area: ensure_NRN_area
            ncores: ncores
            input_morph: make-folder/folder
            output_morph: {default: converted}
        out: [output_stdout, output_stderr, output_dir]

outputs:
    output_morph_simplify:
        type: File
        outputSource: test-simplify/output_morph
    output_morph_convert_file:
        type: File
        outputSource: test-convert-file/output_file

    diff_checked:
        type: boolean
        outputSource: check-diff/ok
    diff_stdout:
        type: File
        outputSource: test-diff/output_stdout
    diff_stderr:
        type: File
        outputSource: test-diff/output_stderr

    simplify_stdout:
        type: File
        outputSource: test-simplify/output_stdout
    simplify_stderr:
        type: File
        outputSource: test-simplify/output_stderr

    soma_surface_stdout:
        type: File
        outputSource: test-soma-surface/output_stdout
    soma_surface_stderr:
        type: File
        outputSource: test-soma-surface/output_stderr

    convert_file_stdout:
        type: File
        outputSource: test-convert-file/output_stdout
    convert_file_stderr:
        type: File
        outputSource: test-convert-file/output_stderr
    output_dir_convert_folder:
        type: Directory
        outputSource: test-convert-folder/output_dir

