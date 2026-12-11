"""Build an opt-in IK comparison from the existing V4 pirate and its FK clips."""
from copy import deepcopy
import json
from pathlib import Path

_EXAMPLES = Path(__file__).resolve().parent
_STEM = "volumetric_abyssal_pirate_04"


def pirate_pilot():
    """Return original recipe and gait clips, followed by their IK counterparts."""
    recipe = json.loads((_EXAMPLES / (_STEM + ".json")).read_text(encoding="utf-8"))
    clips = json.loads((_EXAMPLES / (_STEM + ".clips.json")).read_text(encoding="utf-8"))
    gait_clips = [clip for clip in clips if clip["id"] in ("walk", "run")]
    ik_recipe = deepcopy(recipe)
    pivots = {joint["name"]: joint["pivot"] for joint in recipe["rig"]["joints"]}
    ik_recipe["rig"]["ikChains"] = {}
    for side in ("r", "l"):
        hip, knee, ankle = (joint + "_" + side for joint in ("hip", "knee", "ankle"))
        x, _, z = pivots[knee]
        ik_recipe["rig"]["ikChains"]["leg_" + side] = {
            "joints": [hip, knee, ankle],
            "pole": [x, -.8, z],
            "limits": [[4, 145]],
        }

    ik_clips = deepcopy(gait_clips)
    for clip in ik_clips:
        contacts = clip.pop("footContacts")
        for contact in contacts:
            side = contact["part"][-1]
            contact["chain"] = "leg_" + side
            if clip["id"] == "walk":
                # Full overlap at weight transfer, with the authored FK keys intact.
                contact["start"], contact["end"] = (
                    (.9375, .5625) if side == "r" else (.4375, .0625))
        clip["footIK"] = {"contacts": contacts, "maxPelvisHeight": .18, "maxPelvisShift": .10}
    return recipe, gait_clips, ik_recipe, ik_clips

