import json
from tempfile import TemporaryDirectory
from s22_interrupt.code import experiment

if __name__=="__main__":
    for decision in ("approve","reject"):
        with TemporaryDirectory() as root:
            print(json.dumps(experiment(root,decision)))
