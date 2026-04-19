# Autonomous LLM RTL Verification Agent

## Overview
## Overview

This project implements an autonomous AI verification agent designed to iteratively improve functional coverage for an RTL core. The system uses a local LLM to analyze coverage reports and generate YAML-based verification plans.



**Data Collection & Fine-Tuning:** By running a **Best-of-K** sampling loop against an Icarus Verilog/Cocotb simulator, the LLM generates multiple candidate verification plans for a single prompt. Each plan is executed in the simulator, and the resulting change in functional coverage acts as a reward signal. The plan yielding the highest coverage delta is saved as the "chosen" response, while lower-performing plans are saved as "rejected." This autonomously generates a dataset of preference pairs, which is then used to fine-tune the LLM using **Direct Preference Optimization (DPO)** and **QLoRA** on consumer hardware.

## Dependencies & Setup

### 1. Download the UART Core
This project tests against the open-source `wbuart32` core by ZipCPU. You must clone it into the `external/` directory before running the simulator. Run this in your terminal:

    git clone https://github.com/ZipCPU/wbuart32 external/wbuart32

### 2. Install Python Requirements
Set up a virtual environment and install the required packages by running these commands:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Running the Agent
To run the baseline Best-of-K data collection loop, execute the following command in your terminal:

    python -m agent.run_best_of_k

## Credits
* **UART Core:** wbuart32 by Dan Gisselquist (ZipCPU). Used under the GPLv3 License.
