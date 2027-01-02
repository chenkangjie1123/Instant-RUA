"""Run a reusable prefix before Fast-RUA's language loop. Never reset after a handoff."""

from rua_harness.benches.libero.proxy import Robot
from rua_harness.kernel.host import CallFailed, Stop
from rua_harness.runtime.episode import Episode

from . import prepared, repair
from .memory import snapshot


class Prepared(Episode):
    direct_only = False

    def propose(self, robot, note):
        prepared.run(robot, self.session, note, trace=self.trace)

    def _loop(self):
        session = self.session
        notes = []
        self.trace = {}

        def note(*args):
            notes.append(" ".join(map(str, args)))

        def dispatch(name, args, kwargs):
            self.robot_calls[name] = self.robot_calls.get(name, 0) + 1
            if name != "wait":
                return session.dispatch(name, args, kwargs)
            # Prefix calls bypass the kernel's timing log. Stop can end a wait partway through.
            before = session.step
            try:
                return session.dispatch(name, args, kwargs)
            finally:
                steps = session.step - before
                if steps:
                    self.rec.event({"kind": "prefix_wait", "steps": steps})

        try:
            self.propose(Robot(dispatch), note)
        except (Stop, CallFailed) as exc:
            # Stop also signals that the last action solved the task.
            self.trace["decision"] = str(exc)
        if "decision" in self.trace:
            note(self.trace["decision"])
        self.trace.update(prefix_steps=session.step, terminal=session.over, notes=notes)
        self.rec.write_json("route.json", self.trace)
        if session.step:
            self.rec.frames("program", session.frames())
        if session.over:
            self.end = "episode_over"
            return
        if self.direct_only:
            self.end = "needs_model"
            return

        if session.step:
            status = self._cell("print(robot.state())\nrobot.look('all',tile=True)")
            feedback = "\n".join(notes)[-1300:]
            self.conv.user(
                "The arm has moved. Continue the original task from the current state. Feedback:\n"
                + feedback
                + "\n"
                + status,
                self.turn_pictures,
            )
            self.turn_pictures = []
        elif session.host.scene is not None and self.trace.get("route") not in {
            "cold",
            "miss",
            "projection_error",
        }:
            # Clear provisional perception records without resetting the physics.
            session.host.scene.close()
            session.host.scene = session._scene(self.s)
            if session.host.scene is None:
                raise RuntimeError("Could not reinitialize perception")
            session.host.scene.bind(session.host.views, hand=session.host._tcp)
        return super()._loop()


class Direct(Prepared):
    """Diagnostic mode. Stop before any fallback, without contacting a model server."""

    direct_only = True


class Online(Prepared):
    """Use only earlier, successful episodes in the current stream."""

    def propose(self, robot, note):
        session = self.session
        self.obs = snapshot(session, robot)
        try:
            candidate, self.trace = self.memory.choose(session.instruction, self.obs)
        except (Stop, CallFailed) as exc:
            if session.step:
                raise
            self.trace = {"parent": None, "route": "projection_error", "reason": str(exc)}
            return
        if candidate is not None:
            plan, points = candidate
            text = session.instruction.lower().strip(" .")
            self.trace["decision"] = repair.execute(robot, plan, points, text, note)
