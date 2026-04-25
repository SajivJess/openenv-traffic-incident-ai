"""
Adaptive Difficulty Controller — CityGrid Traffic Incident Response.
Adjusts scenario complexity based on agent performance.
"""

from typing import List, Dict, Any

class DifficultyController:
    def __init__(self):
        self.score_history: List[float] = []

    def track_score_history(self, scores: List[float]):
        self.score_history.extend(scores)

    def get_next_difficulty(self) -> str:
        if not self.score_history:
            return "MEDIUM"
        
        avg_score = sum(self.score_history[-5:]) / min(len(self.score_history), 5)
        
        if avg_score > 0.85:
            return "HARD"
        elif avg_score > 0.6:
            return "MEDIUM"
        else:
            return "EASY"

    def generate_scenario_config(self, difficulty: str) -> Dict[str, Any]:
        """
        Generates scenario parameters for the ScenarioArchitect LLM.
        """
        if difficulty == "HARD":
            return {
                "num_incidents": (2, 4),
                "incident_severity": ["major", "critical"],
                "sensor_failure_rate": 0.4,
                "time_limit": 60,
                "emergency_units_available": 2
            }
        elif difficulty == "MEDIUM":
            return {
                "num_incidents": (1, 2),
                "incident_severity": ["minor", "major"],
                "sensor_failure_rate": 0.1,
                "time_limit": 40,
                "emergency_units_available": 3
            }
        else: # EASY
            return {
                "num_incidents": (0, 1),
                "incident_severity": ["minor"],
                "sensor_failure_rate": 0.0,
                "time_limit": 20,
                "emergency_units_available": 5
            }
