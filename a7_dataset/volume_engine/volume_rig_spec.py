"""Declarative rigs embedded in a volumetric recipe."""
from .volume_ik_rig import EquipmentContact, IKChain
from .volume_rig import Joint, Rig
from .volume_validation import array, fields, identifier, number, obj, vector, fail

CONTRACT = "A7_VOLUME_RIG_V1"


def compile_rig(spec, part_ids=None):
    data = fields(spec, "rig", {"contract", "joints", "bindings"},
                  {"skinChains", "ikChains", "equipmentContacts"})
    if data["contract"] != CONTRACT:
        fail("rig.contract", "Unsupported rig contract")
    joints = []
    for i, item in enumerate(array(data["joints"], "rig.joints", 1, 256)):
        path = f"rig.joints[{i}]"
        item = fields(item, path, {"name", "pivot", "parent"}, set())
        identifier(item["name"], path+".name")
        vector(item["pivot"], path+".pivot", -20, 20)
        if item["parent"] is not None:
            identifier(item["parent"], path+".parent")
        joints.append(Joint(item["name"], tuple(item["pivot"]), item["parent"]))
    bindings = obj(data["bindings"], "rig.bindings")
    if not 1 <= len(bindings) <= 256:
        fail("rig.bindings", "Expected 1..256 part bindings")
    for part, joint in bindings.items():
        identifier(part, "rig.bindings.part")
        identifier(joint, "rig.bindings."+part)
    if part_ids is not None and set(bindings) != set(part_ids):
        fail("rig.bindings", "Every recipe part must have exactly one binding")
    skins = obj(data.get("skinChains", {}), "rig.skinChains")
    if len(skins) > len(bindings):
        fail("rig.skinChains", "Too many skin chains")
    for part, chain in skins.items():
        identifier(part, "rig.skinChains.part")
        for i, joint in enumerate(array(chain, "rig.skinChains."+part, 2, 64)):
            identifier(joint, f"rig.skinChains.{part}[{i}]")
    chains = compile_ik_chains(data.get("ikChains", {}))
    equipment = compile_equipment(data.get("equipmentContacts", {}), chains)
    try:
        return Rig(joints, bindings, skin_chains=skins, ik_chains=chains,
                   equipment_contacts=equipment)
    except ValueError as error:
        fail("rig", str(error))


def compile_ik_chains(spec):
    chains = {}
    for name, item in obj(spec, "rig.ikChains").items():
        path = f"rig.ikChains.{name}"
        identifier(name, path)
        item = fields(item, path, {"joints"}, {"limits", "pole"})
        joints = array(item["joints"], path+".joints", 3, 64)
        for index, joint in enumerate(joints):
            identifier(joint, f"{path}.joints[{index}]")
        limits = [None] * (len(joints)-2)
        if "limits" in item:
            limits = array(item["limits"], path+".limits", len(limits), len(limits))
            for index, limit in enumerate(limits):
                if limit is None:
                    continue
                bounds = f"{path}.limits[{index}]"
                lower, upper = array(limit, bounds, 2, 2)
                number(lower, bounds+"[0]", 0, 180)
                number(upper, bounds+"[1]", lower, 180)
        pole = None
        if "pole" in item:
            vector(item["pole"], path+".pole", -40, 40)
            pole = tuple(item["pole"])
        chains[name] = IKChain(tuple(joints), tuple(None if limit is None else tuple(limit)
                                                   for limit in limits), pole)
    return chains


def compile_equipment(spec, chains):
    contacts = {}
    for name, item in obj(spec, "rig.equipmentContacts").items():
        path = f"rig.equipmentContacts.{name}"
        identifier(name, path)
        item = fields(item, path, {"part", "socket", "effector"},
                      {"joint", "chain", "orientation"})
        identifier(item["part"], path+".part")
        vector(item["socket"], path+".socket", -40, 40)
        vector(item["effector"], path+".effector", -40, 40)
        if ("joint" in item) == ("chain" in item):
            fail(path, "Specify exactly one of joint and chain")
        chain = item.get("chain")
        if "chain" in item:
            identifier(chain, path+".chain")
            if chain not in chains:
                fail(path+".chain", "Unknown IK chain")
            joint = chains[chain].joints[-1]
        else:
            joint = item["joint"]
            identifier(joint, path+".joint")
        if "orientation" in item:
            if chain is None:
                fail(path+".orientation", "Orientation requires a solved chain")
            vector(item["orientation"], path+".orientation", -180, 180)
        contacts[name] = EquipmentContact(item["part"], tuple(item["socket"]), joint,
                                          tuple(item["effector"]), chain,
                                          tuple(item.get("orientation", (0, 0, 0))))
    return contacts
