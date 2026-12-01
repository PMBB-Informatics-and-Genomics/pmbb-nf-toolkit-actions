nextflow.enable.dsl = 2

process SAY_HELLO {
    label 'process_single'
    publishDir params.outdir, mode: 'copy'
    input:  val name
    output: path 'hello.txt'
    script: "echo 'hello ${name}' > hello.txt"
    stub:   "touch hello.txt"
}

workflow {
    SAY_HELLO(Channel.of(params.name))
}
