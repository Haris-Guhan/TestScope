# ModelSim/Questa macro. Usage (command line):  vsim -c -do "set ckt c17; do batch.do"
# Inside the GUI transcript:                     set ckt c17 ; do batch.do
# ckt = c17 | fulladder | s27 | c432   (each <ckt>_tb.v is a testbench with module name tb)
if {![info exists ckt]} {set ckt c17}
vlib work
vlog ${ckt}_tb.v
vsim -voptargs=+acc -onfinish stop work.tb
run -all
if {[batch_mode]} {quit -f}
