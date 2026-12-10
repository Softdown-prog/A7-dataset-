import argparse
import json
from .batch import generate, replay
from .geometry import PROFILES
from .audit import audit, review_sheet
from .supervised import export_supervised
from .baseline import evaluate
from .token_export import export_tokens
from .vector_export import export_vectors

def main():
    parser = argparse.ArgumentParser(description="A7 Dataset Forge")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("--count", type=int, required=True)
    gen.add_argument("--seed", type=int, default=729)
    gen.add_argument("--size", type=int, default=96)
    gen.add_argument("--output", required=True)
    gen.add_argument("--recipes-only", action="store_true")
    gen.add_argument("--maps", action="store_true")
    gen.add_argument("--materials", action="store_true")
    gen.add_argument("--profile", choices=tuple(PROFILES), default="classic")
    rnd = sub.add_parser("render")
    rnd.add_argument("--manifest", required=True)
    rnd.add_argument("--index", type=int, required=True)
    rnd.add_argument("--output", required=True)
    check = sub.add_parser("audit")
    check.add_argument("batches", nargs="+")
    sheet = sub.add_parser("review")
    sheet.add_argument("--batch", required=True)
    sheet.add_argument("--output", required=True)
    sheet.add_argument("--per-family", type=int, default=3)
    sheet.add_argument("--by-material", action="store_true")
    export = sub.add_parser("export-supervised")
    export.add_argument("batches", nargs="+")
    export.add_argument("--output", required=True)
    domain = sub.add_parser("export-in-domain")
    domain.add_argument("--train-batch", action="append", required=True)
    domain.add_argument("--validation-batch", action="append", required=True)
    domain.add_argument("--test-batch", action="append", required=True)
    domain.add_argument("--output", required=True)
    baseline = sub.add_parser("baseline")
    baseline.add_argument("--corpus", required=True)
    baseline.add_argument("--split", choices=("validation", "test"), default="validation")
    baseline.add_argument("--final-test", action="store_true")
    tokens = sub.add_parser("tokenize")
    tokens.add_argument("--corpus", required=True)
    tokens.add_argument("--output", required=True)
    tokens.add_argument("--split", choices=("train", "validation", "test"), default="train")
    tokens.add_argument("--input-mode", choices=("attributes", "text"), default="attributes")
    tokens.add_argument("--final-test", action="store_true")
    vectors = sub.add_parser("export-vectors")
    vectors.add_argument("--corpus", required=True)
    vectors.add_argument("--output", required=True)
    vectors.add_argument("--split", choices=("train", "validation", "test"), default="train")
    vectors.add_argument("--final-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "generate":
            print(json.dumps(generate(args.output, args.count, args.seed, args.size, args.recipes_only, args.maps, args.profile, args.materials)))
        elif args.command == "render":
            replay(args.manifest, args.index, args.output)
        elif args.command == "audit":
            report = audit(args.batches)
            print(json.dumps(report))
            if report["exact_duplicates_found"]:
                parser.exit(1, "exact duplicates found; review before training\n")
        elif args.command == "export-supervised":
            print(json.dumps(export_supervised(args.batches, args.output)))
        elif args.command == "export-in-domain":
            print(json.dumps(export_supervised([], args.output, {
                "train": args.train_batch, "validation": args.validation_batch, "test": args.test_batch})))
        elif args.command == "baseline":
            print(json.dumps(evaluate(args.corpus, args.split, args.final_test)))
        elif args.command == "tokenize":
            print(json.dumps(export_tokens(args.corpus, args.output, args.split, args.final_test, args.input_mode)))
        elif args.command == "export-vectors":
            print(json.dumps(export_vectors(args.corpus, args.output, args.split, args.final_test)))
        else:
            review_sheet(args.batch, args.output, args.per_family, args.by_material)
    except (ValueError, OSError, IndexError, KeyError, TypeError) as exc:
        parser.exit(2, f"error: {exc}\n")

if __name__ == "__main__":
    main()
