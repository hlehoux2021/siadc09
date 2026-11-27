"""Level 1 behavioral tests for ticket 18.16 — the per-zone prefetch queue.

Executes the REAL core/class/siaDC09.class.php (`_handlePrefetchResult()`, through reflection)
and core/class/siaDC09Cmd.class.php (`execute()` of burglarAlarm and disarm) via `php`, with the
Jeedom framework replaced by minimal stubs: `cache` is a plain array, `eqLogic` a bare class.

Reference: _bmad-output/initiative-my-project/epic-18-ftps-alarm-media-upload/
           story-18-16-manual-alarm-event-as-the-single-media-source-one-entr-plan.md
"""
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).parent.parent.parent
_EQ_FILE = _ROOT / "core/class/siaDC09.class.php"
_CMD_FILE = _ROOT / "core/class/siaDC09Cmd.class.php"

pytestmark = pytest.mark.skipif(shutil.which("php") is None, reason="php CLI not installed")

_STUBS = r"""
class log {
    public static array $entries = [];
    public static function add($plugin, $level, $message): void {
        self::$entries[] = ['level' => $level, 'message' => $message];
    }
}
function __($text, $file = '') { return $text; }
class cache {
    public static array $store = [];
    public ?array $value = null;
    public static function byKey($key) { $c = new self(); $c->value = self::$store[$key] ?? null; return $c; }
    public function getValue($default = null) { return $this->value ?? $default; }
    public static function set($key, $value, $lifetime = 0): void { self::$store[$key] = $value; }
    public static function delete($key): void { unset(self::$store[$key]); }
}
class eqLogic {
    public array $config = [];
    public array $eqCache = [];
    public function getId() { return 7; }
    public function getCache($key, $default = null) { return $this->eqCache[$key] ?? $default; }
    public function setCache($key, $value): void { $this->eqCache[$key] = $value; }
    public function getConfiguration($key, $default = null) { return $this->config[$key] ?? $default; }
}
class cmd {
    public string $logicalId = '';
    public $eqLogic = null;
    public function getLogicalId() { return $this->logicalId; }
    public function getEqLogic() { return $this->eqLogic; }
}
"""

_DRIVER = r"""
$scenario = json_decode(file_get_contents($argv[1]), true);
$eq = new siaDC09();
$eq->config = ['sia_zone_mappings' => $scenario['zones'], 'media_transport' => 'url',
    'frigate_media_url_template' => 'https://cams.example/'];
$sent = [];
foreach ($scenario['steps'] as $step) {
    if ($step['op'] === 'result') {
        $m = new ReflectionMethod('siaDC09', '_handlePrefetchResult');
        $m->invoke(null, $eq, $step['data']);
    } elseif ($step['op'] === 'seed') {
        cache::set(siaDC09::prefetchQueueKey(7, $step['zone']), $step['queue']);
    } else {
        $cmd = new siaDC09Cmd();
        $cmd->logicalId = $step['op'];
        $cmd->eqLogic = $eq;
        $cmd->execute(['title' => $step['zone'] ?? '']);
    }
}
echo json_encode(['sent' => siaDC09::$sent, 'store' => (object) cache::$store, 'logs' => log::$entries]);
"""

_ZONES = [
    {"zone_name": "Salon", "zone_number": 3, "frigate_camera_eqlogic_id": 42},
    {"zone_name": "Garage", "zone_number": 4, "frigate_camera_eqlogic_id": 42},
]


def _run(steps: list[dict[str, Any]]) -> dict[str, Any]:
    """Run the steps in order against the real classes; return sent payloads, cache, logs."""
    eq_src = _EQ_FILE.read_text(encoding="utf-8").replace("<?php", "", 1)
    cmd_src = _CMD_FILE.read_text(encoding="utf-8").replace("<?php", "", 1)
    strip = r"^require_once .*;\s*$"
    eq_src = re.sub(strip, "", eq_src, flags=re.MULTILINE)
    cmd_src = re.sub(strip, "", cmd_src, flags=re.MULTILINE)
    # Only what the tests exercise: sendToDaemon is recorded instead of sent.
    eq_src = eq_src.replace(
        "class siaDC09 extends eqLogic {",
        "class siaDC09 extends eqLogic {\n    public static array $sent = [];\n"
        "    public static function sendToDaemon(array $p): void { self::$sent[] = $p; }",
        1,
    )
    eq_src = re.sub(r"\n    (public )?static function sendToDaemon\(array \$params[^\n]*\{.*?\n    \}\n",
                    "\n", eq_src, count=1, flags=re.DOTALL) if "function sendToDaemon(array $params" in eq_src else eq_src
    with tempfile.TemporaryDirectory() as tmp:
        harness = Path(tmp) / "harness.php"
        # siaDC09Cmd needs the siaDC09 constants at call time only, so load the classes in order.
        harness.write_text("<?php\n" + _STUBS + cmd_src + eq_src + _DRIVER, encoding="utf-8")
        scenario = Path(tmp) / "s.json"
        scenario.write_text(json.dumps({"zones": _ZONES, "steps": steps}), encoding="utf-8")
        out = subprocess.run(["php", str(harness), str(scenario)], capture_output=True, text=True,
                             timeout=10, check=False)
    assert out.returncode == 0, f"PHP execution failed: {out.stderr}\n{out.stdout}"
    return json.loads(out.stdout)


def _result(zone: str | None, event_id: str, found: int = 1) -> dict[str, Any]:
    data: dict[str, Any] = {"type": "prefetch_result", "camera_eqlogic_id": 42, "found": found,
                            "event_id": event_id if found else ""}
    if zone is not None:
        data["zone"] = zone
    return {"op": "result", "data": data}


def _queues(out: dict[str, Any]) -> dict[str, list[str]]:
    """Queue contents by key suffix: {'<zone-md5>': [event ids]} (single equipment id 7)."""
    return {k: [e["event_id"] for e in v] for k, v in out["store"].items()}


def _key(zone: str) -> str:
    import hashlib
    return f"siaDC09_prefetch_7_{hashlib.md5(zone.lower().strip().encode()).hexdigest()}"


def test_results_append_in_order_to_the_zone_queue() -> None:
    """
    Matrix "Two trips, one zone": two results arrive for the same zone.

    Expected result:
    - the queue holds [e1, e2] in arrival order, each with a ts
    """
    out = _run([_result("Salon", "e1"), _result("Salon", "e2")])
    # Assert: arrival order
    assert _queues(out) == {_key("Salon"): ["e1", "e2"]}
    # Assert: timestamps present
    assert all(isinstance(e["ts"], int) for e in out["store"][_key("Salon")])


def test_two_zones_on_one_camera_keep_separate_queues() -> None:
    """
    Matrix "Two zones on one camera": results of two zones, same camera.

    Expected result:
    - one queue per zone; label case and spacing do not matter
    """
    out = _run([_result("Salon", "s1"), _result("  garage ", "g1"), _result("SALON", "s2")])
    # Assert: no exchange between zones
    assert _queues(out) == {_key("Salon"): ["s1", "s2"], _key("Garage"): ["g1"]}


@pytest.mark.parametrize("data", [
    _result(None, "e1"),
    _result("", "e1"),
    _result("Cave", "e1"),
])
def test_result_without_zone_or_with_unknown_zone_queues_nothing(data: dict[str, Any]) -> None:
    """
    Matrix "Result without zone, or zone unknown".

    Expected result:
    - nothing queued; one WARNING
    """
    out = _run([data])
    # Assert: no queue
    assert out["store"] == {}
    # Assert: warning logged
    assert [e for e in out["logs"] if e["level"] == "warning"]


def test_refused_create_queues_nothing() -> None:
    """
    Matrix "Create refused": found=0.

    Expected result:
    - nothing queued
    """
    out = _run([_result("Salon", "", found=0)])
    # Assert: empty store
    assert out["store"] == {}


def test_append_prunes_expired_entries() -> None:
    """
    Expected result:
    - an entry older than 120 s is dropped when a new result is appended
    """
    old = {"event_id": "old", "ts": int(time.time()) - 500}
    out = _run([{"op": "seed", "zone": "Salon", "queue": [old]}, _result("Salon", "new")])
    # Assert: only the new entry
    assert _queues(out) == {_key("Salon"): ["new"]}


def test_ba_takes_oldest_then_the_next_ba_takes_the_next() -> None:
    """
    Matrix "Two trips, one zone before BAs": queue [e1, e2].

    Expected result:
    - BA1 uploads e1, BA2 uploads e2; the queue is empty afterwards
    """
    out = _run([_result("Salon", "e1"), _result("Salon", "e2"),
                {"op": "burglarAlarm", "zone": "Salon"}, {"op": "burglarAlarm", "zone": "Salon"}])
    ba = [p for p in out["sent"] if p["cmd"] == "burglarAlarm"]
    # Assert: pairing by order
    assert "/e1/" in ba[0]["media"][0]["url"]
    assert "/e2/" in ba[1]["media"][0]["url"]
    # Assert: queue emptied (key removed)
    assert out["store"] == {}


def test_ba_in_one_zone_does_not_take_another_zones_event() -> None:
    """
    Matrix "Two zones": results of two zones.

    Expected result:
    - the Salon BA uses the Salon event and leaves the Garage queue untouched
    """
    out = _run([_result("Salon", "s1"), _result("Garage", "g1"), {"op": "burglarAlarm", "zone": "Salon"}])
    # Assert: own zone's event
    assert "/s1/" in out["sent"][0]["media"][0]["url"]
    # Assert: other zone untouched
    assert _queues(out) == {_key("Garage"): ["g1"]}


def test_disarm_empties_every_queue_of_the_equipment() -> None:
    """
    Matrix "Disarm": queues in two zones, then disarm.

    Expected result:
    - all queues deleted
    """
    out = _run([_result("Salon", "s1"), _result("Garage", "g1"), {"op": "disarm"}])
    # Assert: nothing left
    assert out["store"] == {}


def test_arm_and_alarm_reset_leave_the_queues() -> None:
    """
    Decision: only disarm empties the queues.

    Expected result:
    - arm and alarmReset keep the queue
    """
    out = _run([_result("Salon", "s1"), {"op": "arm"}, {"op": "alarmReset"}])
    # Assert: still queued
    assert _queues(out) == {_key("Salon"): ["s1"]}
