# GUI waveform demo: ONE injected fault (11/sa1 on c17), the fault-free outputs g and the faulty outputs f0 are shown together.
# In ModelSim:  cd to this folder, then  do wave_demo.do
vlib work
vlog c17_onefault_tb.v
vsim -voptargs=+acc -onfinish stop work.tb
add wave -radix binary /tb/pi
add wave -radix binary /tb/g
add wave -radix binary /tb/f0
run -all
wave zoom full
