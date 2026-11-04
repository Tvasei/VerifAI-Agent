TOPLEVEL_LANG = verilog
SIM = icarus

TOPLEVEL = wbuart
MODULE = test_tier_b

RTL = $(PWD)/../local/wsl/external/wbuart32/rtl
VERILOG_SOURCES = \
  $(RTL)/wbuart.v \
  $(RTL)/rxuart.v \
  $(RTL)/txuart.v \
  $(RTL)/ufifo.v

COMPILE_ARGS = -g2012

export COCOTB_RESOLVE_X = ZEROS
export PYTHONPATH := $(PWD):$(PYTHONPATH)
export RESULTS_JSON = $(PWD)/tier_b_results.json

include $(shell cocotb-config --makefiles)/Makefile.sim
