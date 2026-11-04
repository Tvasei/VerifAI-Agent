TOPLEVEL_LANG = verilog
SIM = icarus

TOPLEVEL = wbuart
MODULE = test_tier_a

RTL = $(CURDIR)/../rtl
VERILOG_SOURCES = \
  $(RTL)/wbuart.v \
  $(RTL)/rxuart.v \
  $(RTL)/txuart.v \
  $(RTL)/ufifo.v

COMPILE_ARGS = -g2012

export COCOTB_RESOLVE_X = ZEROS
export PYTHONPATH := $(CURDIR):$(PYTHONPATH)
export RESULTS_JSON = $(CURDIR)/tier_a_results.json

include $(shell cocotb-config --makefiles)/Makefile.sim
