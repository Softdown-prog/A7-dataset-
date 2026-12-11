"""Small migration contract checks, discoverable by standard-library unittest."""
import importlib
import pkgutil
import unittest

from a7_dataset import volume_engine
from a7_dataset.volume_engine.volume_rig_spec import compile_rig
from a7_dataset.volume_engine.volume_types import (
    ChainEquipmentContactSpec, IKChainSpec, JointEquipmentContactSpec, RigSpec,
)


def fixture():
    return {
        "contract": "A7_VOLUME_RIG_V1",
        "joints": [
            {"name": "root", "pivot": [0, 0, 0], "parent": None},
            {"name": "shoulder", "pivot": [0, 0, 1], "parent": "root"},
            {"name": "elbow", "pivot": [1, 0, 1], "parent": "shoulder"},
            {"name": "hand", "pivot": [2, 0, 1], "parent": "elbow"},
        ],
        "bindings": {"staff": "root", "palm": "hand"},
        "ikChains": {"arm": {"joints": ["shoulder", "elbow", "hand"],
                             "limits": [[10, 160]], "pole": [0, 1, 1]}},
        "equipmentContacts": {
            "grip": {"part": "staff", "socket": [1, 1, 1],
                     "effector": [2, 0, 1], "chain": "arm",
                     "orientation": [0, 0, 90]},
            "check": {"part": "staff", "socket": [1, 1, 1],
                      "effector": [2, 0, 1], "joint": "hand"},
        },
    }


class VolumeEngineContractTests(unittest.TestCase):
    def test_package_imports(self):
        for module in pkgutil.iter_modules(volume_engine.__path__):
            with self.subTest(module=module.name):
                importlib.import_module(f"{volume_engine.__name__}.{module.name}")

    def test_types_expose_accepted_optional_fields(self):
        self.assertEqual(RigSpec.__optional_keys__,
                         {"skinChains", "ikChains", "equipmentContacts"})
        self.assertEqual(IKChainSpec.__optional_keys__, {"limits", "pole"})
        self.assertEqual(JointEquipmentContactSpec.__required_keys__,
                         {"part", "socket", "effector", "joint"})
        self.assertEqual(ChainEquipmentContactSpec.__required_keys__,
                         {"part", "socket", "effector", "chain"})
        self.assertEqual(ChainEquipmentContactSpec.__optional_keys__, {"orientation"})

    def test_compiler_preserves_chain_and_contact_semantics(self):
        rig = compile_rig(fixture(), {"staff", "palm"})
        self.assertEqual(rig.ik_chains["arm"].limits, ((10, 160),))
        self.assertEqual(rig.ik_order, ("arm",))
        self.assertEqual(rig.equipment_contacts["grip"].joint, "hand")
        self.assertEqual(rig.equipment_contacts["grip"].orientation, (0, 0, 90))
        self.assertIsNone(rig.equipment_contacts["check"].chain)

    def test_contact_rejects_dual_driver_or_joint_orientation(self):
        spec = fixture()
        spec["equipmentContacts"]["grip"]["joint"] = "hand"
        with self.assertRaisesRegex(ValueError, "exactly one"):
            compile_rig(spec)
        spec = fixture()
        spec["equipmentContacts"]["check"]["orientation"] = [0, 0, 90]
        with self.assertRaisesRegex(ValueError, "Orientation requires"):
            compile_rig(spec)

    def test_legacy_rig_without_ik_fields_still_compiles(self):
        spec = fixture()
        del spec["ikChains"]
        del spec["equipmentContacts"]
        rig = compile_rig(spec)
        self.assertEqual(rig.ik_order, ())
        self.assertEqual(rig.equipment_contacts, {})


if __name__ == "__main__":
    unittest.main()
