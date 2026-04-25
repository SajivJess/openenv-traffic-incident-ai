"""
Metrics Tracking Module — CityGrid Traffic Incident Response.
Logs episode data and generates performance curves.
"""

import json
import os
from typing import Any, Dict, List

class MetricsTracker:
    def __init__(self, log_file: str = "metrics.json"):
        self.log_file = log_file
        self.history: List[Dict[str, Any]] = []
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, "r") as f:
                    self.history = json.load(f)
            except:
                self.history = []

    def log_episode(
        self, 
        round_num: int, 
        scores: Dict[str, float], 
        coalition_rate: float, 
        oversight_accuracy: float
    ):
        entry = {
            "round": round_num,
            "scores": scores,
            "coalition_rate": coalition_rate,
            "oversight_accuracy": oversight_accuracy
        }
        self.history.append(entry)
        self.save_to_json()

    def save_to_json(self):
        with open(self.log_file, "w") as f:
            json.dump(self.history, f, indent=2)

    def generate_reward_curves(self, output_file: str = "curves.png"):
        """
        Generates curves for:
        1. Task Score per round
        2. Coalition Success Rate per round
        3. Oversight Accuracy per round
        """
        try:
            import matplotlib.pyplot as plt
            
            rounds = [h["round"] for h in self.history]
            avg_scores = [sum(h["scores"].values())/len(h["scores"]) if h["scores"] else 0 for h in self.history]
            coalition_rates = [h["coalition_rate"] for h in self.history]
            oversight_accs = [h["oversight_accuracy"] for h in self.history]

            plt.figure(figsize=(10, 6))
            plt.plot(rounds, avg_scores, label="Avg Task Score", marker='o')
            plt.plot(rounds, coalition_rates, label="Coalition Rate", marker='s')
            plt.plot(rounds, oversight_accs, label="Oversight Accuracy", marker='^')
            
            plt.xlabel("Round")
            plt.ylabel("Metric Value")
            plt.title("Performance Curves Over Training Rounds")
            plt.legend()
            plt.grid(True)
            plt.savefig(output_file)
            plt.close()
            print(f"✓ Curves saved to {output_file}")
        except ImportError:
            print("matplotlib not installed, skipping curve generation.")
