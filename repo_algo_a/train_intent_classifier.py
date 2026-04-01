import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from intent_config import INTENT_LABELS


DEFAULT_TRAINING_MODEL = "distilbert-base-multilingual-cased"
DEFAULT_TRAINING_OUTPUT_DIR = "models/intent_classifier_3way"


class IntentDataset(Dataset):
    def __init__(self, encodings, labels):
        self.encodings = encodings
        self.labels = labels

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        item = {
            key: value[index]
            for key, value in self.encodings.items()
        }
        item["labels"] = torch.tensor(self.labels[index], dtype=torch.long)
        return item


def load_examples(data_path):
    examples = []
    with data_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            record = json.loads(line)
            text = record.get("text", "").strip()
            label = record.get("label", "").strip()

            if not text:
                raise ValueError(f"Missing text on line {line_number}.")
            if label not in INTENT_LABELS:
                raise ValueError(
                    f"Invalid label '{label}' on line {line_number}. "
                    f"Expected one of: {', '.join(INTENT_LABELS)}"
                )

            examples.append(record)

    if len(examples) < len(INTENT_LABELS) * 2:
        raise ValueError("Dataset is too small. Add at least two examples per intent.")

    return examples


def stratified_split(examples, eval_ratio, seed):
    grouped_examples = defaultdict(list)
    for example in examples:
        grouped_examples[example["label"]].append(example)

    train_examples = []
    eval_examples = []
    random_generator = random.Random(seed)

    for label in INTENT_LABELS:
        label_examples = grouped_examples[label]
        random_generator.shuffle(label_examples)

        eval_count = max(1, int(len(label_examples) * eval_ratio))
        if eval_count >= len(label_examples):
            eval_count = len(label_examples) - 1

        eval_examples.extend(label_examples[:eval_count])
        train_examples.extend(label_examples[eval_count:])

    random_generator.shuffle(train_examples)
    random_generator.shuffle(eval_examples)
    return train_examples, eval_examples


def encode_examples(tokenizer, examples, max_length):
    texts = [example["text"] for example in examples]
    labels = [INTENT_LABELS.index(example["label"]) for example in examples]
    encodings = tokenizer(
        texts,
        truncation=True,
        padding=True,
        max_length=max_length,
        return_tensors="pt",
    )
    return IntentDataset(encodings, labels)


def evaluate_model(model, data_loader, device):
    model.eval()
    total_predictions = 0
    correct_predictions = 0
    total_loss = 0.0

    with torch.no_grad():
        for batch in data_loader:
            batch = {key: value.to(device) for key, value in batch.items()}
            outputs = model(**batch)
            total_loss += outputs.loss.item()

            predictions = torch.argmax(outputs.logits, dim=1)
            total_predictions += batch["labels"].size(0)
            correct_predictions += (predictions == batch["labels"]).sum().item()

    average_loss = total_loss / max(1, len(data_loader))
    accuracy = correct_predictions / max(1, total_predictions)
    return average_loss, accuracy


def train_model(args):
    data_path = Path(args.data_path)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    examples = load_examples(data_path)
    train_examples, eval_examples = stratified_split(examples, args.eval_ratio, args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model_name,
        num_labels=len(INTENT_LABELS),
        id2label={index: label for index, label in enumerate(INTENT_LABELS)},
        label2id={label: index for index, label in enumerate(INTENT_LABELS)},
    )

    train_dataset = encode_examples(tokenizer, train_examples, args.max_length)
    eval_dataset = encode_examples(tokenizer, eval_examples, args.max_length)

    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True)
    eval_loader = DataLoader(eval_dataset, batch_size=args.batch_size)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    best_accuracy = 0.0

    for epoch in range(args.epochs):
        model.train()
        running_loss = 0.0

        for batch in train_loader:
            batch = {key: value.to(device) for key, value in batch.items()}
            outputs = model(**batch)
            loss = outputs.loss

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            running_loss += loss.item()

        train_loss = running_loss / max(1, len(train_loader))
        eval_loss, eval_accuracy = evaluate_model(model, eval_loader, device)

        print(
            f"Epoch {epoch + 1}/{args.epochs} | "
            f"train_loss={train_loss:.4f} | "
            f"eval_loss={eval_loss:.4f} | "
            f"eval_accuracy={eval_accuracy:.2%}"
        )

        if eval_accuracy >= best_accuracy:
            best_accuracy = eval_accuracy
            model.save_pretrained(output_dir)
            tokenizer.save_pretrained(output_dir)

    metadata = {
        "model_name": args.model_name,
        "labels": INTENT_LABELS,
        "best_eval_accuracy": best_accuracy,
        "train_examples": len(train_examples),
        "eval_examples": len(eval_examples),
    }
    metadata_path = output_dir / "training_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print(f"Saved best model to {output_dir}")
    print(f"Best eval accuracy: {best_accuracy:.2%}")


def build_argument_parser():
    parser = argparse.ArgumentParser(
        description="Fine-tune a DistilBERT intent classifier for StoryWeaver."
    )
    parser.add_argument(
        "--data-path",
        default="data/intent_training.jsonl",
        help="Path to the JSONL training file.",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_TRAINING_OUTPUT_DIR,
        help="Directory where the fine-tuned model will be saved.",
    )
    parser.add_argument(
        "--model-name",
        default=DEFAULT_TRAINING_MODEL,
        help="Base Hugging Face model name.",
    )
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=96)
    parser.add_argument("--eval-ratio", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    return parser


if __name__ == "__main__":
    arguments = build_argument_parser().parse_args()
    train_model(arguments)