import os
import torch
from datasets import load_dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import LoraConfig
from trl import DPOTrainer, DPOConfig

MODEL = "Qwen/Qwen2.5-Coder-3B-Instruct"

def main():
    ds = load_dataset("json", data_files="logs/prefs.jsonl")["train"]

    tok = AutoTokenizer.from_pretrained(MODEL, use_fast=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    # FIX: Use BitsAndBytesConfig to handle 4-bit loading and set compute_dtype to float16
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
    )

    model = AutoModelForCausalLM.from_pretrained(
        MODEL,
        device_map="auto",
        quantization_config=bnb_config
    )

    peft_config = LoraConfig(
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=["q_proj","k_proj","v_proj","o_proj"]
    )

    cfg = DPOConfig(
        output_dir="logs/dpo_out",
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        num_train_epochs=1,
        learning_rate=2e-4,
        bf16=False,
        fp16=True,
        logging_steps=5,
        save_steps=50,
        max_length=1024,
        max_prompt_length=768,
        max_completion_length=256,       # FIX: Renamed from max_target_length
        remove_unused_columns=False,     # FIX: Required for DPODataCollatorWithPadding
        gradient_checkpointing=True,     # FIX: Prevents CUDA Out of Memory error
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )

    trainer = DPOTrainer(
        model=model,
        ref_model=None,   # TRL will create a reference internally when needed (ok for small demo)
        args=cfg,
        train_dataset=ds,
        tokenizer=tok,
        peft_config=peft_config,
    )
    
    trainer.train()
    trainer.save_model("logs/dpo_adapter")
    tok.save_pretrained("logs/dpo_adapter")

if __name__ == "__main__":
    main()