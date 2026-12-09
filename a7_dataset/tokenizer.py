"""Fixed, lossless typed tokens for structured drawing supervision.

Token IDs are categorical; numeric payloads are separate binary64 values.
The vocabulary is authored from the public schema, never fitted to a corpus.
"""
import math
from dataclasses import dataclass

import numpy as np

from .commands import encode, decode

SCHEMA = "A7_TYPED_TOKENS_V1"
MAX_TOKENS = 4096
MAX_DEPTH = 16
# Append-only for V1; changes to existing IDs require a new schema.
SPECIAL = ("PAD", "BOS", "EOS", "DICT", "END_DICT", "LIST", "END_LIST",
           "STRING", "END_STRING", "NULL", "TRUE", "FALSE", "INT", "FLOAT")
SYMBOLS = (
    "schema", "commands", "op", "params", "formula", "version", "size",
    "depth", "light", "parts", "variant", "sockets", "id", "parent",
    "primitive", "center", "rx", "ry", "angle", "color", "ambient", "specular",
    "material", "name", "phase", "frequency", "strength", "child", "pixel",
    "language", "instruction", "attributes", "kind", "category", "canvas",
    "aspect", "relief", "materials", "A7_DRAW_COMMANDS_V1", "pt-BR",
    "surface", "begin_object", "add_part", "contact", "end_object",
    "ellipsoid", "capsule", "bevel", "cone", "ring", "diamond", "hexagon",
    "cross", "scallop", "crescent", "blade", "roof",
    "sword", "shield", "tree", "house", "chest", "tower",
    "wood", "metal", "stone", "leather", "fabric", "standard", "alternate",
    "guard", "grip", "pommel", "rim", "face", "boss", "trunk", "crown",
    "left", "right", "walls", "door", "window_left", "window_right",
    "body", "lid", "lock", "shaft", "window", "composition",
    "wide", "tall", "balanced", "low", "medium", "high",
)
VOCAB = SPECIAL + tuple("BYTE_%03d" % i for i in range(256)) + tuple("SYM:" + s for s in SYMBOLS)
IDS = {name: i for i, name in enumerate(VOCAB)}
SYMBOL_IDS = {s: IDS["SYM:" + s] for s in SYMBOLS}
BYTE_START = len(SPECIAL)
SYMBOL_START = BYTE_START + 256
VOCAB_SIZE = len(VOCAB)
PAD, BOS, EOS = (IDS[x] for x in ("PAD", "BOS", "EOS"))
NUMERIC_IDS = (IDS["INT"], IDS["FLOAT"])

@dataclass(frozen=True)
class Tokens:
    ids: list
    numbers: list

    def as_dict(self):
        return {"ids": self.ids, "numbers": self.numbers}

def pack(value):
    ids, nums = [], []
    def emit(token, number=0.):
        if len(ids) >= MAX_TOKENS:
            raise ValueError("token limit exceeded")
        ids.append(token)
        nums.append(number)
    def visit(x, depth):
        if depth > MAX_DEPTH:
            raise ValueError("token nesting limit")
        if x is None:
            emit(IDS["NULL"])
        elif type(x) is bool:
            emit(IDS["TRUE" if x else "FALSE"])
        elif type(x) is int:
            if abs(x) > 2**53:
                raise ValueError("integer exceeds exact binary64 range")
            emit(IDS["INT"], float(x))
        elif type(x) is float:
            if not math.isfinite(x):
                raise ValueError("nonfinite number")
            emit(IDS["FLOAT"], x)
        elif isinstance(x, str):
            if x in SYMBOL_IDS:
                emit(SYMBOL_IDS[x])
            else:
                emit(IDS["STRING"])
                for byte in x.encode("utf-8"):
                    emit(BYTE_START + byte)
                emit(IDS["END_STRING"])
        elif isinstance(x, list):
            emit(IDS["LIST"])
            for item in x:
                visit(item, depth + 1)
            emit(IDS["END_LIST"])
        elif isinstance(x, dict):
            if any(not isinstance(k, str) for k in x):
                raise ValueError("dictionary keys must be strings")
            emit(IDS["DICT"])
            for key in sorted(x):
                visit(key, depth + 1)
                visit(x[key], depth + 1)
            emit(IDS["END_DICT"])
        else:
            raise ValueError("unsupported token value")
    emit(BOS)
    visit(value, 0)
    emit(EOS)
    return Tokens(ids, nums)

def unpack(tokens):
    ids, nums = tokens.ids, tokens.numbers
    if (not isinstance(ids, list) or not isinstance(nums, list)
            or not 3 <= len(ids) <= MAX_TOKENS or len(ids) != len(nums)
            or ids[0] != BOS or ids[-1] != EOS):
        raise ValueError("invalid token envelope")
    for token, num in zip(ids, nums):
        if (type(token) is not int or not 0 <= token < VOCAB_SIZE
                or type(num) not in (int, float) or not math.isfinite(num)
                or (token not in NUMERIC_IDS and num != 0)):
            raise ValueError("invalid token or numeric payload")
    pos = 1
    def peek():
        if pos >= len(ids)-1:
            raise ValueError("truncated token tree")
        return ids[pos]
    def take():
        nonlocal pos
        token = peek()
        num = nums[pos]
        pos += 1
        return token, num
    def visit(depth):
        if depth > MAX_DEPTH:
            raise ValueError("token nesting limit")
        token, num = take()
        if token >= SYMBOL_START:
            return SYMBOLS[token-SYMBOL_START]
        if token == IDS["STRING"]:
            data = bytearray()
            while peek() != IDS["END_STRING"]:
                b, _ = take()
                if not BYTE_START <= b < SYMBOL_START:
                    raise ValueError("invalid string byte")
                data.append(b-BYTE_START)
            take()
            return data.decode("utf-8")
        if token == IDS["INT"]:
            if abs(num) > 2**53 or int(num) != num:
                raise ValueError("invalid integer payload")
            return int(num)
        if token == IDS["FLOAT"]:
            return float(num)
        if token == IDS["NULL"]:
            return None
        if token == IDS["TRUE"]:
            return True
        if token == IDS["FALSE"]:
            return False
        if token == IDS["LIST"]:
            result = []
            while peek() != IDS["END_LIST"]:
                result.append(visit(depth+1))
            take()
            return result
        if token == IDS["DICT"]:
            result = {}
            previous = None
            while peek() != IDS["END_DICT"]:
                key = visit(depth+1)
                if not isinstance(key, str) or (previous is not None and key <= previous):
                    raise ValueError("noncanonical dictionary keys")
                result[key] = visit(depth+1)
                previous = key
            take()
            return result
        raise ValueError("unexpected token")
    value = visit(0)
    if pos != len(ids)-1 or pack(value) != tokens:
        raise ValueError("noncanonical token stream")
    return value

def target_tokens(recipe):
    return pack(encode(recipe))

def decode_target(tokens):
    return decode(unpack(tokens))

def padded_batch(sequences):
    """NumPy arrays ready for torch.from_numpy, without a torch dependency."""
    if not sequences:
        raise ValueError("empty batch")
    width = max(len(s.ids) for s in sequences)
    if width > MAX_TOKENS:
        raise ValueError("token limit exceeded")
    ids = np.full((len(sequences), width), PAD, dtype=np.int64)
    nums = np.zeros(ids.shape, dtype=np.float64)
    attention = np.zeros(ids.shape, dtype=bool)
    for i, seq in enumerate(sequences):
        unpack(seq)
        n = len(seq.ids)
        ids[i, :n] = seq.ids
        nums[i, :n] = seq.numbers
        attention[i, :n] = True
    return {"ids": ids, "numbers": nums, "attention_mask": attention,
            "numeric_mask": attention & np.isin(ids, NUMERIC_IDS)}
