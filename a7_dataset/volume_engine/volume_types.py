"""Native JSON types for volumetric authoring (Python 3.11+)."""
from typing import Literal, NotRequired, TypedDict, TypeAlias

Number: TypeAlias = int | float
Vec3: TypeAlias = list[Number]
RGB: TypeAlias = list[int]
RegionState: TypeAlias = Literal["pending", "present", "absent"]
Texture: TypeAlias = Literal["plain", "grain", "weave", "marble", "stone"]


class Camera(TypedDict):
    elevation: Number
    span: Number
    target: Vec3


class MaterialProfile(TypedDict, total=False):
    roughness: Number
    metallic: Number
    emission: Number
    texture: Texture
    frequency: Number
    contrast: Number
    saturation: Number
    rimStrength: Number
    rimPower: Number
    shadowAmbient: Number
    toneSteps: int
    mossCoverage: Number
    mossColor: RGB
    reliefPattern: Literal["grooves", "hammered"]
    reliefStrength: Number
    reliefFrequency: Number


class Lighting(TypedDict, total=False):
    direction: Vec3
    ambient: Number
    diffuse: Number
    specular: Number
    shadows: bool


class SolidPart(TypedDict):
    id: str
    kind: Literal["box", "ellipsoid"]
    material: str
    center: Vec3
    radii: Vec3
    rotation: NotRequired[Vec3]


class TubePart(TypedDict):
    id: str
    kind: Literal["tube"]
    material: str
    points: list[Vec3]
    radii: list[Number]
    sides: NotRequired[int]


class TorusPart(TypedDict):
    id: str
    kind: Literal["torus"]
    material: str
    center: Vec3
    majorRadius: Number
    minorRadius: Number
    majorSegments: NotRequired[int]
    minorSegments: NotRequired[int]
    rotation: NotRequired[Vec3]


class FacetedRing(TypedDict):
    z: Number
    radial: list[Number]


class FacetedPart(TypedDict):
    id: str
    kind: Literal["faceted"]
    material: str
    center: Vec3
    radii: Vec3
    rings: list[FacetedRing]
    rotation: NotRequired[Vec3]


class CylinderPart(TypedDict):
    id: str
    kind: Literal["cylinder"]
    material: str
    center: Vec3
    radius: Number
    height: Number
    sides: int
    scale: NotRequired[Vec3]
    rotation: NotRequired[Vec3]
    phase: NotRequired[Number]


class FrustumPart(TypedDict):
    id: str
    kind: Literal["frustum"]
    material: str
    center: Vec3
    bottomRadius: Number
    topRadius: Number
    height: Number
    sides: int
    scale: NotRequired[Vec3]
    rotation: NotRequired[Vec3]
    phase: NotRequired[Number]


class IcospherePart(TypedDict):
    id: str
    kind: Literal["icosphere"]
    material: str
    center: Vec3
    radii: Vec3
    subdivisions: int
    rotation: NotRequired[Vec3]


class BezierTubePart(TypedDict):
    id: str
    kind: Literal["bezierTube"]
    material: str
    points: list[Vec3]
    radii: list[Number]
    resolution: int
    bevelResolution: int
    fillCaps: NotRequired[bool]
    leftHandles: NotRequired[list[Vec3]]
    rightHandles: NotRequired[list[Vec3]]


class PolygonPart(TypedDict):
    id: str
    kind: Literal["polygonSolid"]
    material: str
    points: list[Vec3]
    thickness: Number
    offset: NotRequired[Number]
    center: NotRequired[Vec3]
    rotation: NotRequired[Vec3]
    bevel: NotRequired[Number]
    bevelSegments: NotRequired[int]
    smoothNormals: NotRequired[Literal[True]]


class RegionPrismPart(TypedDict):
    id: str
    kind: Literal["regionPrism"]
    material: str
    cellsGrid: list[list[int]]
    canvasTransform: list[Number]
    canvasOffset: list[Number]
    thickness: Number
    depthCenter: NotRequired[Number]


class BooleanPrismPart(TypedDict):
    id: str
    kind: Literal["booleanPrism"]
    material: str
    family: str
    program: dict
    shapeBoolean: dict
    meshResolution: int
    canvasTransform: list[Number]
    canvasOffset: list[Number]
    thickness: Number
    depthCenter: NotRequired[Number]


Part: TypeAlias = (SolidPart | TubePart | TorusPart | CylinderPart | FrustumPart
                   | IcospherePart | BezierTubePart | PolygonPart | RegionPrismPart | BooleanPrismPart | FacetedPart)


class RigJoint(TypedDict):
    name: str
    pivot: Vec3
    parent: str | None


class IKChainSpec(TypedDict):
    joints: list[str]
    limits: NotRequired[list[list[Number] | None]]
    pole: NotRequired[Vec3]


class EquipmentContactBase(TypedDict):
    part: str
    socket: Vec3
    effector: Vec3


class JointEquipmentContactSpec(EquipmentContactBase):
    joint: str


class ChainEquipmentContactSpec(EquipmentContactBase):
    chain: str
    orientation: NotRequired[Vec3]


EquipmentContactSpec: TypeAlias = JointEquipmentContactSpec | ChainEquipmentContactSpec


class RigSpec(TypedDict):
    contract: Literal["A7_VOLUME_RIG_V1"]
    joints: list[RigJoint]
    bindings: dict[str, str]
    skinChains: NotRequired[dict[str, list[str]]]
    ikChains: NotRequired[dict[str, IKChainSpec]]
    equipmentContacts: NotRequired[dict[str, EquipmentContactSpec]]


class RecipeMetadata(TypedDict):
    contract: Literal["A7_VOLUMETRIC_V1"]
    materials: dict[str, RGB]
    camera: Camera
    assetId: NotRequired[str]
    materialProfiles: NotRequired[dict[str, MaterialProfile]]
    lighting: NotRequired[Lighting]
    rig: NotRequired[RigSpec]


class VolumeRecipe(RecipeMetadata):
    parts: list[Part]


class Region(TypedDict):
    state: RegionState
    description: str
    parts: list[Part]


class HumanoidForm(TypedDict):
    contract: Literal["A7_HUMANOID_FORM_V1"]
    recipe: RecipeMetadata
    regions: dict[str, Region]
    partOrder: NotRequired[list[str]]
    reviewGoals: NotRequired[list[str]]


class GenericRegionForm(TypedDict):
    contract: Literal["A7_REGION_FORM_V1"]
    regionSchema: list[str]
    recipe: RecipeMetadata
    regions: dict[str, Region]
    partOrder: NotRequired[list[str]]
    reviewGoals: NotRequired[list[str]]
