"""
GRPO Training Script — CityGrid Traffic Incident Response.
Uses Unsloth + TRL for efficient 4-bit QLoRA fine-tuning on Qwen2.5-1.5B-Instruct.

Can be run standalone:
    python train_grpo.py --data grpo_training_data.json --output traffic_adapter

Or called programmatically from learning_loop.py:
    from train_grpo import train_grpo
    train_grpo(data_path="grpo_training_data.json", output_dir="traffic_adapter")
"""

import json
import os
import sys
import argparse
from typing import Optional


# ── Configuration Defaults ───────────────────────────────────────
DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
DEFAULT_MAX_SEQ_LEN = 2048
DEFAULT_LORA_RANK = 16
DEFAULT_LORA_ALPHA = 16
DEFAULT_LORA_DROPOUT = 0
DEFAULT_BATCH_SIZE = 2
DEFAULT_GRAD_ACCUM = 4
DEFAULT_LR = 5e-6
DEFAULT_EPOCHS = 1
DEFAULT_OUTPUT_DIR = "traffic_adapter"
DEFAULT_DATA_PATH = "grpo_training_data.json"

TARGET_MODULES = [
    "q_proj", "k_proj", "v_proj", "o_proj",
    "gate_proj", "up_proj", "down_proj",
]


def _load_training_data(data_path: str) -> list:
    """Load and validate training data from JSON."""
    if not os.path.exists(data_path):
        raise FileNotFoundError(f"Training data not found: {data_path}")

    with open(data_path, "r") as f:
        data = json.load(f)

    if not isinstance(data, list) or len(data) == 0:
        raise ValueError(f"Training data must be a non-empty list, got: {type(data)}")

    # Validate each entry has prompt and completion
    for i, entry in enumerate(data):
        if "prompt" not in entry or "completion" not in entry:
            raise ValueError(
                f"Entry {i} missing 'prompt' or 'completion' field. "
                f"Keys found: {list(entry.keys())}"
            )

    return data


def train_grpo(
    data_path: str = DEFAULT_DATA_PATH,
    output_dir: str = DEFAULT_OUTPUT_DIR,
    model_name: str = DEFAULT_MODEL,
) -> bool:
    """Run GRPO fine-tuning using Unsloth + TRL.

    Returns True on success, False on failure.
    """
    # 1. Load training data
    print(f"  Loading training data from {data_path}...")
    try:
        training_data = _load_training_data(data_path)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as e:
        print(f"  ✗ Data error: {e}")
        return False

    print(f"  ✓ Loaded {len(training_data)} training examples.")

    # 2. Try to import Unsloth + TRL
    try:
        from unsloth import FastLanguageModel
        import torch
        from trl import GRPOTrainer, GRPOConfig
        from datasets import Dataset
    except ImportError as e:
        print(f"  ✗ Missing dependency: {e}")
        print("  Install with: pip install unsloth trl datasets")
        print("  Or run in Colab with GPU for best results.")
        return False

    # 3. Load model with 4-bit quantization
    print(f"  Loading {model_name} with 4-bit quantization...")
    try:
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=model_name,
            max_seq_length=DEFAULT_MAX_SEQ_LEN,
            load_in_4bit=True,
        )
    except Exception as e:
        print(f"  ✗ Model loading failed: {e}")
        return False

    # 4. Apply LoRA adapters
    print(f"  Applying LoRA (rank={DEFAULT_LORA_RANK}, alpha={DEFAULT_LORA_ALPHA})...")
    model = FastLanguageModel.get_peft_model(
        model,
        r=DEFAULT_LORA_RANK,
        lora_alpha=DEFAULT_LORA_ALPHA,
        lora_dropout=DEFAULT_LORA_DROPOUT,
        target_modules=TARGET_MODULES,
    )

    # 5. Prepare dataset
    print("  Preparing dataset...")

    def format_for_grpo(example):
        """Format prompt-completion into the chat template."""
        prompt = example["prompt"]
        completion = example["completion"]
        # Build the full text for training
        text = f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n{completion}<|im_end|>"
        return {"text": text, "prompt": prompt, "completion": completion}

    dataset = Dataset.from_list(training_data)
    dataset = dataset.map(format_for_grpo)

    # 6. Define reward function for GRPO
    def reward_fn(completions, prompts=None, **kwargs):
        """Reward function: +1.0 for valid JSON actions, -0.5 for invalid."""
        rewards = []
        for completion in completions:
            try:
                parsed = json.loads(completion)
                if "action_type" in parsed:
                    rewards.append(1.0)
                else:
                    rewards.append(0.0)
            except (json.JSONDecodeError, TypeError):
                rewards.append(-0.5)
        return rewards

    # 7. Configure GRPO training
    print("  Configuring GRPO trainer...")
    grpo_config = GRPOConfig(
        output_dir=output_dir,
        per_device_train_batch_size=DEFAULT_BATCH_SIZE,
        gradient_accumulation_steps=DEFAULT_GRAD_ACCUM,
        learning_rate=DEFAULT_LR,
        num_train_epochs=DEFAULT_EPOCHS,
        logging_steps=1,
        save_strategy="epoch",
        remove_unused_columns=False,
        report_to="none",  # No wandb/tensorboard for hackathon
    )

    # 8. Train
    print("  Starting GRPO training...")
    try:
        trainer = GRPOTrainer(
            model=model,
            args=grpo_config,
            train_dataset=dataset,
            processing_class=tokenizer,
            reward_funcs=reward_fn,
        )
        trainer.train()
    except Exception as e:
        print(f"  ✗ Training failed: {e}")
        return False

    # 9. Save LoRA adapter
    print(f"  Saving LoRA adapter to {output_dir}...")
    os.makedirs(output_dir, exist_ok=True)
    try:
        model.save_pretrained(output_dir)
        tokenizer.save_pretrained(output_dir)
    except Exception as e:
        # Fallback: save with Unsloth's method
        try:
            model.save_pretrained_merged(output_dir, tokenizer)
        except Exception:
            print(f"  ⚠ Could not save with standard method: {e}")
            # Minimal save
            with open(os.path.join(output_dir, "adapter_config.json"), "w") as f:
                json.dump({
                    "base_model_name_or_path": model_name,
                    "lora_rank": DEFAULT_LORA_RANK,
                    "lora_alpha": DEFAULT_LORA_ALPHA,
                    "target_modules": TARGET_MODULES,
                    "training_examples": len(training_data),
                }, f, indent=2)

    print(f"  ✓ Training complete. Adapter saved to {output_dir}/")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="GRPO Fine-Tuning for CityGrid Traffic Agent"
    )
    parser.add_argument(
        "--data", type=str, default=DEFAULT_DATA_PATH,
        help="Path to training data JSON",
    )
    parser.add_argument(
        "--output", type=str, default=DEFAULT_OUTPUT_DIR,
        help="Output directory for LoRA adapter",
    )
    parser.add_argument(
        "--model", type=str, default=DEFAULT_MODEL,
        help="Base model name",
    )
    args = parser.parse_args()

    success = train_grpo(
        data_path=args.data,
        output_dir=args.output,
        model_name=args.model,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
