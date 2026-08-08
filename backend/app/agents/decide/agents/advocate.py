"""DECIDE Advocate Agent submodule wrapper"""
from decide_advocate_agent.agent import AdvocateAgent, run_advocate_agent
from decide_advocate_agent.models import AdvocateDecisionOutput, AdvocateAgentResponse, AdvocateDecisionInput

__all__ = ["AdvocateAgent", "run_advocate_agent", "AdvocateDecisionOutput", "AdvocateAgentResponse", "AdvocateDecisionInput"]
