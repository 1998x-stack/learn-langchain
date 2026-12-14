import unittest
try:
    from langgraph.types import Command
    from s22_interrupt.official import build
except ModuleNotFoundError as exc:
    if exc.name!="langgraph": raise
    Command=None

@unittest.skipIf(Command is None,"install parity extra")
class HarnessParity(unittest.TestCase):
    def test_official_interrupt_resume(self):
        graph=build()
        config={"configurable":{"thread_id":"demo"}}
        first=graph.invoke({},config)
        self.assertIn("__interrupt__",first)
        self.assertTrue(graph.invoke(Command(resume=True),config)["approved"])
