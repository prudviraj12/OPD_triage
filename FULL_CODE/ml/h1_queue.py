"""Compatibility module. The two-doctor queue simulation lives in the top-level ``simulation`` package."""

from simulation.doctor_scheduling import schedule
from simulation.wait_time_analysis import compare, simulate

__all__ = ["compare", "schedule", "simulate"]
