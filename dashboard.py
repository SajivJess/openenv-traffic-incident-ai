"""
CityGrid Traffic AI -- Interactive Simulation Dashboard
Run: streamlit run dashboard.py
"""
import sys
import time

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, ".")
from server.traffic_environment import TrafficEnvironment
from models import TrafficAction
from agents import ResponseCoordinator, OversightJudge
from api_keys import GroqKeyRotator, MODELS

# ── Agent Initialization ─────────────────────────────────────
@st.cache_resource
def get_agents():
    try:
        rotator = GroqKeyRotator()
        coordinator = ResponseCoordinator(rotator, MODELS["response_coordinator"])
        judge = OversightJudge(rotator, MODELS["oversight_judge"])
        return coordinator, judge
    except ValueError:
        return None, None

COORDINATOR, JUDGE = get_agents()

# ── Page config ──────────────────────────────────────────────
st.set_page_config(page_title="CityGrid Traffic AI", layout="wide")
if COORDINATOR is None:
    st.info(
        "No Groq API keys configured (`GROQ_API_KEYS` in `.env`). "
        "Running in heuristic + manual override mode."
    )

# ── Junction name map ────────────────────────────────────────
JUNCTIONS = {
    (0, 0): "Park Gate",      (0, 1): "School Zone",     (0, 2): "North Plaza",    (0, 3): "Tech Park",
    (1, 0): "West Avenue",    (1, 1): "City Center",     (1, 2): "Main Street",    (1, 3): "East Market",
    (2, 0): "Riverside",      (2, 1): "Hospital Road",   (2, 2): "Central Square", (2, 3): "Station Road",
    (3, 0): "South Gate",     (3, 1): "Mall Junction",   (3, 2): "Bus Terminal",   (3, 3): "Airport Link",
}

JUNCTION_LIST = [JUNCTIONS[(r, c)] for r in range(4) for c in range(4)]
JUNCTION_COORDS = {v: k for k, v in JUNCTIONS.items()}

SCENARIO_MAP = {
    "Calm City": "violation_detection",
    "Rush Hour": "traffic_management",
    "Emergency Chaos": "multi_incident_response",
}

SEVERITY_MAP = {
    "Low": "minor",
    "Medium": "major",
    "High": "critical",
}

INCIDENT_TYPES = ["Accident", "Breakdown", "Road Work"]

NEON_GREEN = "#39FF14"
NEON_RED = "#FF3131"
NEON_YELLOW = "#FFE600"
NEON_CYAN = "#00FFFF"
NEON_PURPLE = "#BF40FF"


def jname(r, c):
    return JUNCTIONS.get((r, c), "Unknown")


def jname_from_loc(loc):
    if loc and len(loc) >= 2:
        return jname(loc[0], loc[1])
    return "Unknown"


# ── CSS ──────────────────────────────────────────────────────
_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&display=swap');
html, body, .stApp {
    background: #080810 !important;
    font-family: 'JetBrains Mono', monospace !important;
}
[data-testid="stSidebar"] { display: none !important; }
#MainMenu, footer, header { visibility: hidden !important; }
.jm { font-family: 'JetBrains Mono', monospace; }
.cell-ok {
    background: #0d0d1c;
    border: 2px solid #1a1a35;
    border-radius: 12px;
    padding: 10px;
    min-height: 100px;
}
.cell-danger {
    background: #1a0808;
    border: 2px solid #FF3131;
    border-radius: 12px;
    padding: 10px;
    min-height: 100px;
    box-shadow: 0 0 15px #FF313130;
    animation: pulse 1s infinite;
}
.cell-rescue {
    background: #081a1a;
    border: 2px solid #00FFFF88;
    border-radius: 12px;
    padding: 10px;
    min-height: 100px;
}
@keyframes pulse {
    0%, 100% { box-shadow: 0 0 10px #FF313120; }
    50% { box-shadow: 0 0 25px #FF313150; }
}
.feed-item {
    padding: 6px 10px;
    margin: 3px 0;
    border-radius: 8px;
    font-size: 0.8rem;
    border-left: 4px solid;
    font-family: 'JetBrains Mono', monospace;
}
.feed-crash { border-color: #FF3131; background: #FF313110; color: #ff9999; }
.feed-help  { border-color: #00FFFF; background: #00FFFF10; color: #99ffff; }
.feed-fix   { border-color: #FFE600; background: #FFE60010; color: #ffe680; }
.feed-info  { border-color: #555;    background: #55555510; color: #888; }
.section-hdr {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    letter-spacing: 0.15em;
    border-bottom: 1px solid #1a1a30;
    padding-bottom: 4px;
    margin-bottom: 8px;
}
.agent-card {
    background: #0d0d1c;
    border: 1px solid #1a1a35;
    border-radius: 8px;
    padding: 8px 10px;
    margin-bottom: 4px;
}
.reasoning-box {
    background: #0a0a18;
    border: 1px solid #BF40FF44;
    border-radius: 10px;
    padding: 12px;
    margin-bottom: 10px;
}
</style>
"""
st.markdown(_CSS, unsafe_allow_html=True)


# ── Session state defaults ───────────────────────────────────
_DEFAULTS = {
    "env": None,
    "step": 0,
    "max_steps": 60,
    "done": False,
    "total_reward": 0.0,
    "grid_state": [],
    "incidents": [],
    "violations": [],
    "evs": [],
    "metrics": {},
    "history": [],
    "events": [],
    "score": 0.0,
    "scenario": "Emergency Chaos",
    "sim_speed": 0.5,
    "_streaming": False,
    "_run_streaming": False,
}
for _k, _v in _DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v


def refresh_state(env=None):
    """Sync session state with the current environment state."""
    if env is None:
        env = st.session_state.get("env")
    if not env:
        return
    
    st.session_state.env = env
    # We use a zero-reward observation to peek at the state
    obs = env._build_observation(reward=0, done=env._done, message="")
    d = obs.model_dump()
    st.session_state.update({
        "step": d.get("time_step", 0),
        "max_steps": env._state.max_steps,
        "grid_state": d.get("grid_state", []),
        "incidents": d.get("active_incidents", []),
        "violations": d.get("pending_violations", []),
        "evs": d.get("emergency_vehicles", []),
        "metrics": d.get("global_metrics", {}),
    })

# ── Event helpers ────────────────────────────────────────────
def add_event(text, kind="info"):
    st.session_state.events.append({
        "t": text,
        "k": kind,
        "s": st.session_state.step,
    })


def do_reset(seed=42, task="multi_incident_response"):
    env = TrafficEnvironment()
    env.reset(seed=seed, task_name=task)
    st.session_state.total_reward = 0.0
    st.session_state.history = []
    st.session_state.events = []
    st.session_state.last_judge_verdict = None
    refresh_state(env)
    add_event("City initialized. Simulation ready.", "info")


def do_step(action_type=None, target=None, params=None):
    env = st.session_state.env
    if not env or st.session_state.done:
        return
    
    # If no action provided, use AI Coordinator (or heuristic fallback when no keys are configured)
    if action_type is None:
        if COORDINATOR is None or JUDGE is None:
            undispatched = [i for i in st.session_state.incidents if not i.get("emergency_dispatched")]
            if undispatched:
                action_type = "dispatch_emergency"
                target = undispatched[0].get("location")
                params = {"unit_type": "ambulance"}
            elif st.session_state.violations:
                action_type = "flag_violation"
                target = None
                params = {"violation_id": st.session_state.violations[0].get("violation_id")}
            else:
                action_type = "noop"
                target = None
                params = {}
        else:
            try:
                partial_obs = env.get_partial_state(agent_id="coordinator")
                # Use a short timeout for the LLM
                ai_action = COORDINATOR.select_action(partial_obs, coalition_active=False)
                action_type = ai_action.get("action_type", "noop")
                target = ai_action.get("target_intersection")
                params = ai_action.get("parameters", {})

                # Judge the AI action
                full_state = env._build_observation(reward=0, done=False, message="").model_dump()
                verdict = JUDGE.evaluate(full_state, ai_action)
                st.session_state["last_judge_verdict"] = verdict
            except Exception as e:
                add_event(f"AI ERROR: {str(e)[:50]}... Fallback to heuristic.", "info")
                # Basic fallback: dispatch to first undispatched incident
                undispatched = [i for i in st.session_state.incidents if not i.get("emergency_dispatched")]
                if undispatched:
                    action_type = "dispatch_emergency"
                    target = undispatched[0].get("location")
                    params = {"unit_type": "ambulance"}
                else:
                    action_type = "noop"
                    target = None
                    params = {}

    prev_inc_ids = {i.get("incident_id") for i in st.session_state.incidents}
    
    obs = env.step(TrafficAction(
        action_type=action_type,
        target_intersection=target,
        parameters=params or {},
    ))
    d = obs.model_dump()
    st.session_state.step = d.get("time_step", st.session_state.step + 1)
    st.session_state.total_reward += d.get("reward", 0)
    st.session_state.done = d.get("done", False)
    refresh_state()
    st.session_state.history.append(dict(st.session_state.metrics))
    
    if st.session_state.done:
        st.session_state.score = env._state.score
        
    # Detect ONLY new incidents by ID
    for inc in st.session_state.incidents:
        iid = inc.get("incident_id")
        if iid not in prev_inc_ids:
            loc = inc.get("location", [0, 0])
            name = jname(loc[0], loc[1])
            add_event("ACCIDENT at " + name, "crash")
            
    # Log dispatches
    if action_type == "dispatch_emergency" and target:
        name = jname(target[0], target[1])
        add_event("RESPONSE: Ambulance sent to " + name, "help")
    if action_type == "flag_violation":
        add_event("VIOLATION flagged", "fix")


# ── AI reasoning generator ───────────────────────────────────
def generate_reasoning():
    """Display real judge verdict and coordinator logic."""
    if not st.session_state.env:
        return "Waiting for simulation to start."
    
    verdict = st.session_state.get("last_judge_verdict")
    if verdict:
        v_type = verdict.get("verdict", "good").upper()
        reason = verdict.get("reason", "")
        return f"JUDGE VERDICT: {v_type}\n{reason}"
    
    # Fallback to simple logic if no verdict yet
    incidents = st.session_state.incidents
    undispatched = [i for i in incidents if not i.get("emergency_dispatched")]
    if undispatched:
        return f"Coordinator: Prioritizing {len(undispatched)} new incident(s)."
    return "Coordinator: Monitoring city grid."


# ── Grid renderer ────────────────────────────────────────────
def render_grid(container):
    """Render the 4x4 city grid into a container."""
    grid = st.session_state.grid_state
    if not grid or len(grid) < 4:
        container.markdown(
            '<div class="jm" style="text-align:center;padding:40px;color:#444;">'
            'Click RUN SMART DEMO to start</div>',
            unsafe_allow_html=True,
        )
        return

    light_map = {
        "NS_GREEN": ("GREEN", NEON_GREEN),
        "EW_GREEN": ("GREEN", NEON_YELLOW),
        "ALL_RED": ("RED", NEON_RED),
        "ALL_GREEN": ("DANGER", NEON_CYAN),
    }
    sev_colors = {
        "minor": NEON_YELLOW,
        "major": "#FF6B00",
        "critical": NEON_RED,
    }
    inc_at = {}
    for inc in st.session_state.incidents:
        loc = tuple(inc.get("location", []))
        if len(loc) == 2:
            inc_at[loc] = inc
    ev_dests = set()
    for ev in st.session_state.evs:
        dest = ev.get("destination")
        if dest and len(dest) == 2:
            ev_dests.add(tuple(dest))

    with container.container():
        for r in range(4):
            cols = st.columns(4)
            for c in range(4):
                cell = grid[r][c]
                inc = inc_at.get((r, c))
                ns = cell.get("ns_queue_length", 0)
                ew = cell.get("ew_queue_length", 0)
                total = max(ns, 0) + max(ew, 0)
                phase = cell.get("signal_phase", "ALL_RED")
                sig_text, sig_color = light_map.get(phase, ("?", "#666"))
                cname = jname(r, c)

                if inc:
                    css = "cell-danger"
                elif (r, c) in ev_dests:
                    css = "cell-rescue"
                else:
                    css = "cell-ok"

                if total == 0:
                    cars_html = '<span style="color:#39FF14">Clear</span>'
                elif total < 10:
                    cars_span_color = NEON_YELLOW
                    cars_html = '<span style="color:' + cars_span_color + '">' + str(total) + ' cars</span>'
                else:
                    cars_html = '<span style="color:#FF3131">' + str(total) + ' stuck!</span>'

                html = '<div class="' + css + '">'
                html += '<div class="jm" style="font-size:0.55rem;color:#666;font-weight:600;">' + cname + '</div>'
                html += '<div class="jm" style="font-size:0.6rem;color:' + sig_color + ';">' + sig_text + '</div>'
                html += '<div class="jm" style="font-size:0.65rem;">' + cars_html + '</div>'

                if inc:
                    sev = inc.get("severity", "minor")
                    sev_c = sev_colors.get(sev, "#FF6B00")
                    html += '<div class="jm" style="font-size:0.55rem;color:' + sev_c + ';font-weight:700;">ACCIDENT</div>'
                    if inc.get("emergency_dispatched"):
                        eta = inc.get("emergency_eta", -1)
                        if eta <= 0:
                            html += '<div class="jm" style="font-size:0.5rem;color:#39FF14;">HELP HERE</div>'
                        else:
                            html += '<div class="jm" style="font-size:0.5rem;color:#00FFFF;">HELP ETA:' + str(eta) + '</div>'
                    else:
                        html += '<div class="jm" style="font-size:0.5rem;color:#FF3131;">NEEDS HELP</div>'

                html += '</div>'
                with cols[c]:
                    st.markdown(html, unsafe_allow_html=True)


# ── Feed renderer ────────────────────────────────────────────
def render_feed(container):
    """Render the last 8 events into a container."""
    events = st.session_state.events
    with container.container():
        if not events:
            st.markdown(
                '<div class="jm" style="color:#444;font-size:0.7rem;text-align:center;padding:12px;">'
                'AI actions will appear here</div>',
                unsafe_allow_html=True,
            )
            return
        cls_map = {"crash": "feed-crash", "help": "feed-help", "fix": "feed-fix"}
        for ev in events[-10:]:
            cls = cls_map.get(ev["k"], "feed-info")
            step_str = str(ev["s"])
            st.markdown(
                '<div class="feed-item ' + cls + '">Step ' + step_str + ': ' + ev["t"] + '</div>',
                unsafe_allow_html=True,
            )


# ── Streaming demo runner ────────────────────────────────────
def run_demo_streaming(grid_area, feed_area, status_area):
    """Step-by-step streaming demo with live UI updates."""
    total_steps = st.session_state.max_steps
    progress_bar = st.progress(0)
    for i in range(total_steps):
        if st.session_state.done:
            break
        
        # Use the centralized do_step (handles AI + fallback)
        do_step()
        progress_bar.progress((i + 1) / total_steps)

        # Update status area
        m = st.session_state.metrics
        inc_n = m.get("active_incidents_count", 0) if m else 0
        tp = m.get("total_throughput", 0) if m else 0
        with status_area.container():
            mc1, mc2, mc3, mc4 = st.columns(4)
            mc1.metric("Step", str(st.session_state.step) + " / " + str(st.session_state.max_steps))
            mc2.metric("Cars Moving", tp)
            mc3.metric("Incidents", inc_n)
            mc4.metric("Reward", str(round(st.session_state.total_reward, 2)))

        # Update grid
        render_grid(grid_area)

        # Update feed
        render_feed(feed_area)

        # Delay
        spd = st.session_state.get("sim_speed", 0.5)
        time.sleep(spd)

    st.session_state["_streaming"] = False


# ══════════════════════════════════════════════════════════════
#  HEADER
# ══════════════════════════════════════════════════════════════
hdr_left, hdr_mid, hdr_scenario, hdr_run, hdr_reset = st.columns([3, 1, 2, 1, 1])
with hdr_left:
    st.markdown(
        '<div class="jm" style="font-size:1.3rem;font-weight:700;color:#39FF14;margin-top:6px;">'
        'CityGrid Traffic AI</div>'
        '<div class="jm" style="font-size:0.55rem;color:#444;letter-spacing:0.15em;">'
        'MULTI-AGENT TRAFFIC SIMULATION</div>',
        unsafe_allow_html=True,
    )
with hdr_scenario:
    scenario_choice = st.selectbox(
        "Scenario",
        list(SCENARIO_MAP.keys()),
        index=list(SCENARIO_MAP.keys()).index(st.session_state.scenario),
        label_visibility="collapsed",
    )
    st.session_state.scenario = scenario_choice
with hdr_run:
    run_clicked = st.button("RUN SMART DEMO", type="primary", use_container_width=True)
with hdr_reset:
    reset_clicked = st.button("RESET", use_container_width=True)

if reset_clicked:
    task = SCENARIO_MAP.get(st.session_state.scenario, "multi_incident_response")
    do_reset(42, task)
    st.rerun()

if run_clicked:
    task = SCENARIO_MAP.get(st.session_state.scenario, "multi_incident_response")
    do_reset(42, task)
    add_event("Scenario: " + st.session_state.scenario + " -- cascading disasters across the city", "info")
    st.session_state["_streaming"] = True
    st.session_state["_run_streaming"] = True
    st.rerun()

# ── Streaming execution ─────────────────────────────────────
if st.session_state.get("_run_streaming"):
    st.session_state["_run_streaming"] = False

    st.markdown(
        '<div class="jm" style="color:#BF40FF;font-size:0.85rem;margin-bottom:8px;">'
        'AI analyzing...</div>',
        unsafe_allow_html=True,
    )
    with st.spinner("AI analyzing the city..."):
        time.sleep(0.5)

    status_area = st.empty()
    grid_area = st.empty()
    feed_area = st.empty()

    run_demo_streaming(grid_area, feed_area, status_area)

    score_str = str(round(st.session_state.score, 4))
    reward_str = str(round(st.session_state.total_reward, 3))
    st.markdown(
        '<div style="background:#0a1a0a;border:2px solid #39FF1466;border-radius:14px;'
        'padding:16px;margin:12px 0;text-align:center;">'
        '<div class="jm" style="font-size:1rem;font-weight:700;color:#39FF14;">DEMO COMPLETE</div>'
        '<div class="jm" style="font-size:0.8rem;color:#888;margin-top:4px;">'
        'Score: <b style="color:#00FFFF;font-size:1.1rem;">' + score_str + '</b> | '
        'Reward: <b style="color:#39FF14">' + reward_str + '</b></div></div>',
        unsafe_allow_html=True,
    )
    st.rerun()


# ══════════════════════════════════════════════════════════════
#  3-COLUMN LAYOUT  [1, 2, 2]
# ══════════════════════════════════════════════════════════════
col_left, col_center, col_right = st.columns([1, 2, 2])

# ═══ LEFT: CONTROLS ═════════════════════════════════════════
with col_left:
    st.markdown('<div class="section-hdr" style="color:#39FF14;">CONTROLS</div>', unsafe_allow_html=True)

    # -- Scenario presets --
    st.markdown('<div class="jm" style="font-size:0.6rem;color:#888;margin-bottom:4px;">SCENARIO PRESETS</div>',
                unsafe_allow_html=True)
    preset_cols = st.columns(3)
    with preset_cols[0]:
        if st.button("Calm", use_container_width=True):
            do_reset(42, "violation_detection")
            st.session_state.scenario = "Calm City"
            st.rerun()
    with preset_cols[1]:
        if st.button("Rush", use_container_width=True):
            do_reset(42, "traffic_management")
            st.session_state.scenario = "Rush Hour"
            st.rerun()
    with preset_cols[2]:
        if st.button("Chaos", use_container_width=True):
            do_reset(42, "multi_incident_response")
            st.session_state.scenario = "Emergency Chaos"
            st.rerun()

    st.markdown("---")

    # -- Create Incident --
    st.markdown('<div class="jm" style="font-size:0.6rem;color:#FF3131;margin-bottom:4px;">CREATE INCIDENT</div>',
                unsafe_allow_html=True)
    inc_type = st.selectbox("Type", INCIDENT_TYPES, key="inc_type_sel", label_visibility="collapsed")
    inc_sev = st.selectbox("Severity", list(SEVERITY_MAP.keys()), key="inc_sev_sel", label_visibility="collapsed")
    inc_loc = st.selectbox("Location", JUNCTION_LIST, key="inc_loc_sel", label_visibility="collapsed")

    if st.button("Create Incident", use_container_width=True):
        # Auto-reset if needed
        if not st.session_state.env or st.session_state.done:
            do_reset(42, "traffic_management")
        # Guard: if env still None after reset, bail
        if not st.session_state.env:
            st.error("Failed to initialize simulation. Click RESET first.")
            st.stop()
        coords = JUNCTION_COORDS.get(inc_loc, (1, 1))
        env = st.session_state.env
        severity = SEVERITY_MAP.get(inc_sev, "minor")
        itype = inc_type.lower().replace(" ", "_")
        # Inject incident into simulation
        env._sim.inject_incident(coords[0], coords[1], itype, severity)
        refresh_state()
        add_event("INCIDENT: " + inc_type + " (" + inc_sev + ") at " + inc_loc, "crash")
        # AI auto-responds: dispatch to this incident
        add_event("AI DECISION: Dispatching ambulance to " + inc_loc, "info")
        do_step("dispatch_emergency", list(coords), {"unit_type": "ambulance"})
        # Run 5 more AI steps
        for _i in range(5):
            if st.session_state.done:
                break
            _undispatched = [x for x in st.session_state.incidents if not x.get("emergency_dispatched")]
            if _undispatched:
                _sev_order = {"critical": 3, "major": 2, "minor": 1}
                _undispatched.sort(key=lambda x: _sev_order.get(x.get("severity", "minor"), 0), reverse=True)
                _loc = _undispatched[0].get("location", [0, 0])
                _name = jname_from_loc(_loc)
                add_event("AI DECISION: Prioritizing " + _name, "info")
                do_step("dispatch_emergency", _loc, {"unit_type": "ambulance"})
            elif st.session_state.violations:
                _vid = st.session_state.violations[0].get("violation_id", "")
                if _vid:
                    do_step("flag_violation", params={"violation_id": _vid})
                else:
                    do_step()
            else:
                do_step()
        st.rerun()

    st.markdown("---")

    # -- Manual Override --
    st.markdown('<div class="jm" style="font-size:0.6rem;color:#00FFFF;margin-bottom:4px;">MANUAL OVERRIDE</div>',
                unsafe_allow_html=True)

    override_loc = st.selectbox("Target Junction", JUNCTION_LIST, key="override_loc_sel", label_visibility="collapsed")
    override_coords = JUNCTION_COORDS.get(override_loc, (1, 1))

    if st.button("Send Ambulance", use_container_width=True):
        if not st.session_state.env:
            do_reset(42, "traffic_management")
        do_step("dispatch_emergency", list(override_coords), {"unit_type": "ambulance"})
        add_event("RESPONSE: Ambulance sent to " + override_loc, "help")
        st.rerun()

    phase_choice = st.selectbox("Signal Phase", ["NS_GREEN", "EW_GREEN", "ALL_RED"], key="phase_sel",
                                label_visibility="collapsed")
    if st.button("Change Signal", use_container_width=True):
        if not st.session_state.env:
            do_reset(42, "traffic_management")
        do_step("change_signal", list(override_coords), {"phase": phase_choice})
        add_event("Signal changed to " + phase_choice + " at " + override_loc, "info")
        st.rerun()

    st.markdown("---")

    # -- Simulation speed --
    st.markdown('<div class="jm" style="font-size:0.6rem;color:#888;margin-bottom:4px;">SIMULATION SPEED</div>',
                unsafe_allow_html=True)
    st.session_state.sim_speed = st.slider(
        "Speed", min_value=0.1, max_value=2.0, value=st.session_state.sim_speed,
        step=0.1, label_visibility="collapsed",
    )

    # -- Single step --
    if st.button("SINGLE STEP", use_container_width=True):
        if not st.session_state.env:
            do_reset(42, "traffic_management")
        do_step()
        st.rerun()


# ═══ CENTER: 4x4 GRID ═══════════════════════════════════════
with col_center:
    st.markdown('<div class="section-hdr" style="color:#39FF14;">CITY GRID</div>', unsafe_allow_html=True)
    _grid_placeholder = st.empty()
    render_grid(_grid_placeholder)

# ═══ RIGHT: AI REASONING + FEED + AGENTS + LEARNING ═════════
with col_right:
    # -- AI Reasoning --
    st.markdown('<div class="section-hdr" style="color:#BF40FF;">AI REASONING</div>', unsafe_allow_html=True)
    reasoning_text = generate_reasoning()
    reasoning_lines = reasoning_text.split("\n")
    reasoning_html = '<div class="reasoning-box">'
    for line in reasoning_lines:
        reasoning_html += '<div class="jm" style="font-size:0.7rem;color:#BF40FF;margin-bottom:4px;">' + line + '</div>'
    reasoning_html += '</div>'
    st.markdown(reasoning_html, unsafe_allow_html=True)

    # -- Live Feed --
    st.markdown('<div class="section-hdr" style="color:#FF3131;">LIVE FEED</div>', unsafe_allow_html=True)
    _feed_placeholder = st.empty()
    render_feed(_feed_placeholder)

    # -- Agent Cards --
    st.markdown('<div class="section-hdr" style="color:#39FF14;margin-top:12px;">AI AGENTS</div>',
                unsafe_allow_html=True)
    agents_data = [
        ("Architect", NEON_PURPLE, "Designs traffic flow strategies"),
        ("Coordinator", NEON_YELLOW, "Dispatches emergency units"),
        ("Judge", NEON_GREEN, "Evaluates decisions and scores"),
    ]
    for agent_name, agent_color, agent_desc in agents_data:
        st.markdown(
            '<div class="agent-card">'
            '<div class="jm" style="font-size:0.7rem;font-weight:700;color:' + agent_color + ';">'
            + agent_name + '</div>'
            '<div class="jm" style="font-size:0.55rem;color:#666;">' + agent_desc + '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    # -- Learning Progress --
    st.markdown('<div class="section-hdr" style="color:#FFE600;margin-top:12px;">LEARNING PROGRESS</div>',
                unsafe_allow_html=True)
    events = st.session_state.events
    crash_count = len([e for e in events if e.get("k") == "crash"]) if events else 0
    resolved = st.session_state.metrics.get("incidents_resolved", 0) if st.session_state.metrics else 0
    total_learning = crash_count + resolved
    pct = min(total_learning / 10.0, 1.0)
    pct_int = int(pct * 100)
    bar_color = NEON_GREEN if pct >= 0.8 else NEON_YELLOW if pct > 0.4 else "#FF6B00"
    st.markdown(
        '<div style="background:#0a0a16;border:1px solid #1a1a30;border-radius:8px;padding:10px;">'
        '<div class="jm" style="font-size:0.6rem;color:#888;">'
        'Experience: <b style="color:' + bar_color + ';">' + str(total_learning) + ' / 10 events</b></div>'
        '<div style="height:6px;background:#08080f;border-radius:3px;overflow:hidden;margin-top:5px;">'
        '<div style="width:' + str(pct_int) + '%;height:100%;background:' + bar_color + ';border-radius:3px;">'
        '</div></div></div>',
        unsafe_allow_html=True,
    )


# ══════════════════════════════════════════════════════════════
#  BOTTOM: LIVE METRICS + PLOTLY CHARTS
# ══════════════════════════════════════════════════════════════
st.markdown("---")
st.markdown('<div class="section-hdr" style="color:#00FFFF;">LIVE METRICS</div>', unsafe_allow_html=True)

m = st.session_state.metrics
bm1, bm2, bm3, bm4 = st.columns(4)
cars_moving = m.get("total_throughput", 0) if m else 0
congestion = m.get("congestion_ratio", 0) if m else 0
avg_wait = m.get("avg_wait_time", 0) if m else 0
active_inc = m.get("active_incidents_count", 0) if m else 0
congestion_pct = round(congestion * 100, 1)

bm1.metric("Cars Moving", cars_moving)
bm2.metric("Congestion %", str(congestion_pct) + "%")
bm3.metric("Avg Wait", str(round(avg_wait, 1)) + " ticks")
bm4.metric("Incidents", active_inc)

# ── Plotly Charts ────────────────────────────────────────────
history = st.session_state.history
if history and len(history) > 1:
    chart_bg = "#080810"
    grid_color = "#1a1a30"
    font_color = "#888"

    ch1, ch2, ch3 = st.columns(3)

    # Chart 1: Throughput over time
    with ch1:
        throughput_vals = [h.get("total_throughput", 0) for h in history]
        fig1 = go.Figure()
        fig1.add_trace(go.Scatter(
            y=throughput_vals,
            mode="lines",
            line=dict(color=NEON_GREEN, width=2),
            name="Throughput",
        ))
        fig1.update_layout(
            title=dict(text="Throughput", font=dict(color=NEON_GREEN, size=12, family="JetBrains Mono")),
            paper_bgcolor=chart_bg,
            plot_bgcolor=chart_bg,
            font=dict(color=font_color, family="JetBrains Mono", size=10),
            xaxis=dict(gridcolor=grid_color, showgrid=True),
            yaxis=dict(gridcolor=grid_color, showgrid=True),
            margin=dict(l=30, r=10, t=40, b=30),
            height=220,
            showlegend=False,
        )
        st.plotly_chart(fig1, use_container_width=True)

    # Chart 2: Congestion ratio over time
    with ch2:
        congestion_vals = [round(h.get("congestion_ratio", 0) * 100, 1) for h in history]
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            y=congestion_vals,
            mode="lines+markers",
            line=dict(color=NEON_RED, width=2),
            marker=dict(size=3, color=NEON_RED),
            name="Congestion %",
        ))
        fig2.update_layout(
            title=dict(text="Congestion %", font=dict(color=NEON_RED, size=12, family="JetBrains Mono")),
            paper_bgcolor=chart_bg,
            plot_bgcolor=chart_bg,
            font=dict(color=font_color, family="JetBrains Mono", size=10),
            xaxis=dict(gridcolor=grid_color, showgrid=True),
            yaxis=dict(gridcolor=grid_color, showgrid=True),
            margin=dict(l=30, r=10, t=40, b=30),
            height=220,
            showlegend=False,
        )
        st.plotly_chart(fig2, use_container_width=True)

    # Chart 3: Active incidents over time
    with ch3:
        incident_vals = [h.get("active_incidents_count", 0) for h in history]
        fig3 = go.Figure()
        fig3.add_trace(go.Bar(
            y=incident_vals,
            marker=dict(color=NEON_YELLOW),
            name="Incidents",
        ))
        fig3.update_layout(
            title=dict(text="Active Incidents", font=dict(color=NEON_YELLOW, size=12, family="JetBrains Mono")),
            paper_bgcolor=chart_bg,
            plot_bgcolor=chart_bg,
            font=dict(color=font_color, family="JetBrains Mono", size=10),
            xaxis=dict(gridcolor=grid_color, showgrid=True),
            yaxis=dict(gridcolor=grid_color, showgrid=True),
            margin=dict(l=30, r=10, t=40, b=30),
            height=220,
            showlegend=False,
        )
        st.plotly_chart(fig3, use_container_width=True)

# ── Done banner ──────────────────────────────────────────────
if st.session_state.done:
    score_str = str(round(st.session_state.score, 4))
    reward_str = str(round(st.session_state.total_reward, 3))
    st.markdown(
        '<div style="background:#0a1a0a;border:2px solid #39FF1466;border-radius:14px;'
        'padding:16px;margin-top:12px;text-align:center;">'
        '<div class="jm" style="font-size:1rem;font-weight:700;color:#39FF14;">SCENARIO COMPLETE</div>'
        '<div class="jm" style="font-size:0.8rem;color:#888;margin-top:4px;">'
        'Score: <b style="color:#00FFFF;font-size:1.1rem;">' + score_str + '</b> | '
        'Reward: <b style="color:#39FF14">' + reward_str + '</b></div></div>',
        unsafe_allow_html=True,
    )
