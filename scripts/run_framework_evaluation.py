"""CLI and compatibility imports for Evaluation Engine v3."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from framework_eval.dataset import TASKS_FILE
from framework_eval.meter import Meter
from framework_eval.adapters import RUNNERS,run_mini,run_official,MiniMetered,build_official_model
from framework_eval.scoring import evaluate_answer,rag_success,agent_success,_arguments_ok
from framework_eval.metrics import aggregate,tool_accuracy,latency_stats,paired_summary
from framework_eval.local_checks import deterministic_mini,deterministic_official,deterministic_approval
from framework_eval.engine import main

if __name__=="__main__":
    raise SystemExit(main())
