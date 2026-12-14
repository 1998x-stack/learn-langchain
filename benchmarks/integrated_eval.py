"""Real local execution; scripted model decisions, no inference-quality claim."""
import argparse
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from s24_integrated.code import experiment

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--trace-dir")
    args=p.parse_args()
    if args.trace_dir:
        Path(args.trace_dir).mkdir(parents=True,exist_ok=True)
    for decision in ("approve","reject"):
        with TemporaryDirectory() as root:
            result,rows=experiment(root,decision)
            print(json.dumps(result))
            if args.trace_dir:
                with (Path(args.trace_dir)/f"{decision}.jsonl").open("x",encoding="utf-8") as out:
                    for row in rows:
                        out.write(json.dumps(row)+"\n")

if __name__=="__main__":
    main()
