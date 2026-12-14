"""Real process termination and replay, not a simulated recovery metric."""
import json
from tempfile import TemporaryDirectory
from s17_checkpoint.code import experiment

if __name__=="__main__":
    for trial in range(1,4):
        with TemporaryDirectory() as root:
            print(json.dumps({"trial":trial,**experiment(root)}))
