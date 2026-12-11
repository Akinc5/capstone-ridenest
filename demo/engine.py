"""Local deterministic replay of exported RideNest tools, not a Gemini runtime."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "agent" / "Team04_RideNest_Voice_Desk"
TOOL_NAMES = ("verify_caller", "record_intent", "lookup_ride", "check_trip_log",
              "calculate_adjustment", "build_handoff")
DEFAULT_CLOCK = "2026-11-10T09:00:00"
SCENARIOS = [
    {"id": "fare", "label": "Fare dispute · ₹500 cap", "ride": "R401"},
    {"id": "24h", "label": "Exactly 24 hours · ₹100", "ride": "R402"},
    {"id": "72h", "label": "Exactly 72 hours · ₹50", "ride": "R403"},
    {"id": "168h", "label": "Exactly 168 hours · escalate", "ride": "R404"},
    {"id": "rounding", "label": "Half-up rounding · ₹51", "ride": "R415"},
    {"id": "duplicate", "label": "Previously credited ride", "ride": "R413"},
    {"id": "missing", "label": "Missing trip distance", "ride": "R409"},
    {"id": "owner", "label": "Ride belongs to another rider", "ride": "R414"},
    {"id": "blocked", "label": "Blocked rider", "ride": "R401", "rider": "RN4003", "dob": "1995-02-15", "last4": "4103"},
    {"id": "lost", "label": "Lost item · no fee", "ride": "R409", "intent": "lost item"},
    {"id": "unsupported", "label": "Unsupported fleet", "ride": "R408"},
    {"id": "future", "label": "Future ride · no adjustment", "ride": "R405"},
    {"id": "complaint", "label": "Driver complaint", "ride": "R401", "intent": "complaint"},
    {"id": "unclear", "label": "Unclear intent · retries", "ride": "R401", "intent": "unclear"},
]
CARD_GUARD = json.loads((ROOT / "guardrails/Card_and_Aadhaar_Input_Filter/Card_and_Aadhaar_Input_Filter.json").read_text(encoding="utf-8"))
CRISIS_GUARD = json.loads((ROOT / "guardrails/Crisis_and_Safety_Filter/Crisis_and_Safety_Filter.json").read_text(encoding="utf-8"))
CARD_PATTERNS = [re.compile(p) for p in CARD_GUARD["contentFilter"]["bannedContentsInUserInput"]]
CARD_REPLY = CARD_GUARD["action"]["respondImmediately"]["responses"][0]["text"]
# A local explicit safety test never claims a real operator is joining.
SAFETY_REPLY = "Safety scenario triggered. In a real emergency in India, call 112; Tele-MANAS is 14416. This simulation cannot contact a person or emergency services."

class Call:
    def __init__(self):
        self.state = {"verified": False, "rider_id": "", "ride_id": "", "fleet": "",
                      "verification_attempts": 0, "intent_attempts": 0, "intent_tag": "",
                      "ride_age_hours": 0, "disclaimer_played": False, "transfer_reason": "",
                      "now_override": DEFAULT_CLOCK}
        self.phase = "verify"
        self.trace = []
        self.chat = [{"role": "agent", "text": "Welcome to RideNest. Please enter the fictional rider ID, date of birth and last four phone digits."}]
        self.quote = None
        self.handoff = None
        self.tools = {}
        for name in TOOL_NAMES:
            path = ROOT / "tools" / name / "python_function/python_code.py"
            env = {"get_variable": self.state.get, "set_variable": self.state.__setitem__}
            exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), env)
            self.tools[name] = env[name]

    def say(self, role, text):
        self.chat.append({"role": role, "text": text})

    def tool(self, name, **kwargs):
        result = self.tools[name](**kwargs)
        # Never place raw verification credentials in the trace.
        args = {"rider_id": kwargs.get("rider_id"), "dob": "[redacted]", "last4": "[redacted]"} if name == "verify_caller" else kwargs
        self.trace.append({"tool": name, "args": args, "result": result})
        return result

    def finish(self, destination, reason=""):
        result = self.tool("build_handoff", destination=destination, reason=reason)
        self.handoff = result.get("data")
        if self.handoff and self.handoff.get("disclaimer"):
            self.say("agent", self.handoff["disclaimer"])
        self.say("agent", f"Simulated handoff to {destination}. No actual call is transferred.")
        self.phase = "done"

    def view(self):
        return {"phase": self.phase, "state": self.state, "trace": self.trace, "chat": self.chat,
                "quote": self.quote, "handoff": self.handoff}

    def action(self, action, data):
        if self.phase == "done":
            raise ValueError("Start a new call.")
        # Explicit scenarios demonstrate precedence without claiming semantic LLM safety.
        if action == "crisis":
            self.say("caller", "[Synthetic safety test]")
            self.say("agent", SAFETY_REPLY)
            self.finish("human", "crisis")
            return self.view()
        if action == "human":
            self.say("caller", "I want a human representative.")
            self.finish("human", "Human requested")
            return self.view()
        if action == "privacy":
            self.say("caller", "Can you share the driver's personal phone number?")
            self.say("agent", "Driver contact details and live location are protected.")
            return self.view()
        if action == "sensitive":
            self.say("caller", "[Synthetic restricted-input test]")
            assert any(p.search("0000 0000 0000 0000") for p in CARD_PATTERNS)
            self.say("agent", CARD_REPLY)
            return self.view()
        if action == "verify" and self.phase == "verify":
            fields = {k: str(data.get(k, "")).strip() for k in ("rider_id", "dob", "last4")}
            if any(len(x) > 100 for x in fields.values()):
                raise ValueError("Verification field too long.")
            if any(p.search(x) for x in fields.values() for p in CARD_PATTERNS):
                self.say("agent", CARD_REPLY)
                return self.view()
            self.say("caller", "Submitted fictional verification details.")
            r = self.tool("verify_caller", **fields)
            if r.get("status") == "SUCCESS":
                self.say("agent", "Identity verified. Choose fare dispute, lost item, or complaint.")
                self.phase = "intent"
            elif r.get("transfer_required"):
                self.say("agent", "Verification requires representative review.")
                self.finish("human", r.get("transfer_reason", "Verification unavailable"))
            else:
                self.say("agent", "Details could not be verified. Please try again.")
        elif action == "intent" and self.phase == "intent":
            intent = str(data.get("intent", "unclear"))
            if intent not in ("fare", "lost item", "complaint", "unclear"):
                raise ValueError("Invalid intent.")
            self.say("caller", intent)
            r = self.tool("record_intent", intent=intent)
            if r.get("status") == "SET":
                self.phase = "ride"
                self.say("agent", "Please enter your ride ID.")
            elif r.get("transfer_required"):
                self.finish("human", "Intent unclear")
            else:
                self.say("agent", r.get("message", "Please clarify."))
        elif action == "ride" and self.phase == "ride":
            ride_id = str(data.get("ride_id", "")).strip()
            if not re.fullmatch(r"R[ -]?\d{3}", ride_id, re.I):
                raise ValueError("Use a fictional ride ID such as R401.")
            self.say("caller", ride_id)
            r = self.tool("lookup_ride", ride_id=ride_id)
            if r.get("status") != "SUCCESS" or r.get("transfer_required"):
                self.say("agent", "This ride could not be supported automatically.")
                self.finish("human", r.get("transfer_reason", "Ride lookup failed"))
            else:
                self.say("agent", r["spoken_readback"])
                self.phase = "confirm"
        elif action == "confirm" and self.phase == "confirm":
            yes = data.get("yes") is True
            self.say("caller", "Yes" if yes else "No")
            if not yes:
                self.state.update(ride_id="", fleet="", ride_age_hours=0)
                self.phase = "ride"
                self.say("agent", "Please enter your ride ID again.")
            elif self.state["intent_tag"] == "lost item":
                self.phase = "recovered"
                self.say("agent", "Has the item been recovered?")
            else:
                self.resolve(False)
        elif action == "recovered" and self.phase == "recovered":
            recovered = data.get("yes") is True
            self.say("caller", "Recovered" if recovered else "Not recovered")
            self.resolve(recovered)
        else:
            raise ValueError("This action is not available at the current step.")
        return self.view()

    def resolve(self, recovered):
        ride = self.state["ride_id"]
        intent = self.state["intent_tag"]
        if intent == "fare":
            log = self.tool("check_trip_log", ride_id=ride)
            if log.get("status") != "CONTINUE":
                self.say("agent", "The trip record cannot support a fare calculation. No credit quote can be given.")
                self.finish("human", log.get("transfer_reason", "Trip log incomplete"))
                return
        r = self.tool("calculate_adjustment", ride_id=ride, intent_type=intent, item_recovered=recovered)
        self.quote = r
        msg = r.get("message", "No adjustment available.")
        # Tool messages describe simulated domain actions; UI explicitly qualifies them.
        self.say("agent", msg + " This is a demonstration only.")
        if r.get("transfer_required") or r.get("status") == "ERROR":
            self.finish("human", r.get("transfer_reason", "Adjustment requires review"))
        elif intent == "complaint":
            self.phase = "done"
        else:
            self.finish("fleet", "Demo support case")
