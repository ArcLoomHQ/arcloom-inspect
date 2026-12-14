import argparse
from pathlib import Path

from . import public_view, read_events, render, summarize


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--run")
    parser.add_argument("--output", type=Path, default=Path("results/trace.html"))
    parser.add_argument("--private", action="store_true", help="Include raw fields for a trusted local viewer")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Choose an .html output file")
    try:
        runs = summarize(read_events(args.source), args.run)
        if not args.private:
            runs = summarize(public_view([event for row in runs for event in row["events"]]))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(render(runs), encoding="utf8")
        print(len(runs), "runs", args.output)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
