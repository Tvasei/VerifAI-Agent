# agent/llm_local_adapter.py
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel

BASE = "Qwen/Qwen2.5-Coder-3B-Instruct"
ADAPTER = "logs/dpo_adapter"

class LocalLLMAdapter:
    def __init__(self, base=BASE, adapter=ADAPTER):
        self.tokenizer = AutoTokenizer.from_pretrained(base, use_fast=True)
        
        # Configure BitsAndBytes for 4-bit quantization
        # Setting bnb_4bit_compute_dtype=torch.float16 matches the model's dtype
        # and prevents the slow inference warning you were seeing.
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_compute_dtype=torch.float16
        )
        
        base_model = AutoModelForCausalLM.from_pretrained(
            base,
            device_map="auto",
            quantization_config=bnb_config,
            torch_dtype=torch.float16
        )
        self.model = PeftModel.from_pretrained(base_model, adapter)

    @torch.no_grad()
    def generate_diff(self, system: str, user: str, temperature=0.7, top_p=0.9, max_new_tokens=400):
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(text, return_tensors="pt").to(self.model.device)
        out = self.model.generate(
            **inputs,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            max_new_tokens=max_new_tokens,
            eos_token_id=self.tokenizer.eos_token_id
        )
        gen = self.tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        return gen.strip()