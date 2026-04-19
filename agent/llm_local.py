import torch
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig,
    StoppingCriteria,
    StoppingCriteriaList,
)

DEFAULT_MODEL = "Qwen/Qwen2.5-Coder-3B-Instruct"

class StopOnSubstrings(StoppingCriteria):
    def __init__(self, tokenizer, stop_strings, prompt_len: int):
        super().__init__()
        self.tokenizer = tokenizer
        self.stop_strings = list(stop_strings or [])
        self.prompt_len = int(prompt_len)

    def __call__(self, input_ids, scores, **kwargs):
        gen_ids = input_ids[0][self.prompt_len :]
        text = self.tokenizer.decode(gen_ids, skip_special_tokens=True)
        return any(s in text for s in self.stop_strings)

class LocalLLM:
    def __init__(self, model_name=DEFAULT_MODEL, load_in_4bit=True):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)

        kwargs = dict(device_map="auto")
        if load_in_4bit:
            bnb_cfg = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
            )
            kwargs["quantization_config"] = bnb_cfg

        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16,
            **kwargs,
        )
        self.model.eval()

        if self.tokenizer.pad_token_id is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

    @torch.no_grad()
    def generate_diff(
        self,
        system: str,
        user: str,
        temperature=0.3,
        top_p=0.95,
        top_k=0,
        max_new_tokens=1500,  # Increased to prevent cutoff
        do_sample=True,
        stop_strings=None,
        repetition_penalty=1.15,  # Added to prevent looping
    ) -> str:
        if stop_strings is None:
            stop_strings = ["END_PLAN_YAML"]

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )

        inputs = self.tokenizer(text, return_tensors="pt").to(self.model.device)
        prompt_len = inputs["input_ids"].shape[1]

        stopping = StoppingCriteriaList(
            [StopOnSubstrings(self.tokenizer, stop_strings=stop_strings, prompt_len=prompt_len)]
        )

        # Build dynamic generation arguments
        gen_kwargs = dict(
            **inputs,
            do_sample=bool(do_sample),
            max_new_tokens=int(max_new_tokens),
            eos_token_id=self.tokenizer.eos_token_id,
            pad_token_id=self.tokenizer.pad_token_id,
            stopping_criteria=stopping,
            repetition_penalty=float(repetition_penalty),  # Applied here
        )
        
        # If deterministic, disable sampling knobs to avoid warnings/no-ops.
        if do_sample:
            gen_kwargs.update(dict(temperature=float(temperature), top_p=float(top_p)))
            if top_k is not None:
                gen_kwargs["top_k"] = int(top_k)
        else:
            gen_kwargs.update(dict(temperature=1.0, top_p=1.0, top_k=0))

        out = self.model.generate(**gen_kwargs)
        gen = self.tokenizer.decode(out[0][prompt_len:], skip_special_tokens=True)
        return gen.strip()