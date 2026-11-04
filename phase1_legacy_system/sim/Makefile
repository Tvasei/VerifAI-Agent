TOPLEVEL_LANG = verilog
SIM = icarus

# DUT top module from ZipCPU repo
TOPLEVEL = wbuart

# Cocotb test module (python file without .py)
MODULE = test_wbuart_plan

# RTL sources (Added ufifo.v here!)
VERILOG_SOURCES = \
  $(PWD)/../external/wbuart32/rtl/wbuart.v \
  $(PWD)/../external/wbuart32/rtl/rxuart.v \
  $(PWD)/../external/wbuart32/rtl/txuart.v \
  $(PWD)/../external/wbuart32/rtl/ufifo.v

# Icarus flags (SystemVerilog not needed here)
COMPILE_ARGS = -g2012

# Let cocotb resolve unknown 'X' states as 0
export COCOTB_RESOLVE_X = ZEROS

# Let cocotb find python
export PYTHONPATH := $(PWD)/../cocotb:$(PYTHONPATH)

include $(shell cocotb-config --makefiles)/Makefile.sim
