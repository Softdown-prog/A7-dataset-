import argparse
import json
from .batch import generate, replay
from .geometry import PROFILES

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
    gen.add_argument("--profile", choices=tuple(PROFILES), default="classic")
    rnd = sub.add_parser("render")
    rnd.add_argument("--manifest", required=True)
    rnd.add_argument("--index", type=int, required=True)
    rnd.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            print(json.dumps(generate(args.output, args.count, args.seed, args.size, args.recipes_only, args.maps, args.profile)))
        else:
            replay(args.manifest, args.index, args.output)
    except (ValueError, OSError, IndexError, KeyError, TypeError) as exc:
        parser.exit(2, f"error: {exc}\n")

if __name__ == "__main__":
    main()
