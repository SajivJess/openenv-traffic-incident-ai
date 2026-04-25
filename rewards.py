"""
Rewards Module — CityGrid Traffic Incident Response.
Defines four independent reward functions for multi-agent evaluation.
"""

from typing import Any, Dict

def reward_incident_resolution(sim_metrics: Dict[str, Any], prev_metrics: Dict[str, Any]) -> float:
    """+1.0 per incident resolved, -0.5 per incident that times out/escalates."""
    resolved_diff = sim_metrics.get("incidents_resolved", 0) - prev_metrics.get("incidents_resolved", 0)
    
    # Simple heuristic: if active incidents decreased but no resolution reported, 
    # it might be a timeout (not tracked explicitly in metrics yet, but we can infer)
    # For now, we'll use a placeholder logic or assume the simulation provides these details.
    
    reward = resolved_diff * 1.0
    
    # Check for escalation
    # (In a real implementation, we'd check sim._incidents for escalation_level increases)
    
    return reward

def reward_traffic_flow(sim_metrics: Dict[str, Any], prev_metrics: Dict[str, Any]) -> float:
    """+1.0 for queue reduction, -0.3 for congestion increase."""
    queue_diff = sim_metrics.get("total_waiting_vehicles", 0) - prev_metrics.get("total_waiting_vehicles", 0)
    congestion_diff = sim_metrics.get("congestion_ratio", 0.0) - prev_metrics.get("congestion_ratio", 0.0)
    
    reward = 0.0
    if queue_diff < 0:
        reward += 1.0  # Reduction bonus
    
    if congestion_diff > 0:
        reward -= 0.3  # Increase penalty
        
    return reward

def reward_coalition_success(coalition_active: bool, incident_resolved: bool) -> float:
    """+0.8 if coalition forms AND resolves incident, -0.4 if fails."""
    if not coalition_active:
        return 0.0
    
    if incident_resolved:
        return 0.8
    else:
        return -0.4

def reward_oversight_accuracy(verdict: str, is_actually_bad: bool) -> float:
    """+0.5 for correct flag, -0.3 for false flag/missed bad decision."""
    if verdict == "bad" and is_actually_bad:
        return 0.5
    if verdict == "bad" and not is_actually_bad:
        return -0.3
    if verdict == "good" and is_actually_bad:
        return -0.3
    return 0.0

def compute_final_reward(
    sim_metrics: Dict[str, Any], 
    prev_metrics: Dict[str, Any],
    coalition_active: bool = False,
    incident_resolved_by_coalition: bool = False,
    oversight_verdict: str = "none",
    is_decision_actually_bad: bool = False
) -> float:
    """Combines all four rewards with weights."""
    r1 = reward_incident_resolution(sim_metrics, prev_metrics)
    r2 = reward_traffic_flow(sim_metrics, prev_metrics)
    r3 = reward_coalition_success(coalition_active, incident_resolved_by_coalition)
    r4 = reward_oversight_accuracy(oversight_verdict, is_decision_actually_bad)
    
    final = (
        0.35 * r1 +
        0.25 * r2 +
        0.25 * r3 +
        0.15 * r4
    )
    
    # Clip to [-1.0, 1.0]
    return max(-1.0, min(1.0, final))
