#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""adapter 注册表。"""

from .openatom import OpenAtomAdapter
from .datafountain import DataFountainAdapter
from .devpost import DevpostAdapter
from .modelscope import ModelScopeAdapter
from .kczg import KczgAdapter
from .tianchi import TianchiAdapter
from .cvmart import CvmartAdapter
from .ctftime import CtftimeAdapter

ADAPTERS = {
    "openatom": OpenAtomAdapter,
    "datafountain": DataFountainAdapter,
    "devpost": DevpostAdapter,
    "modelscope": ModelScopeAdapter,
    "kczg": KczgAdapter,
    "tianchi": TianchiAdapter,
    "cvmart": CvmartAdapter,
    "ctftime": CtftimeAdapter,
}


def get_adapter(source):
    """按 parser 或 id 找 adapter；找不到返回 None（采集器会标 no_adapter）。"""
    key = source.get("parser") or source.get("id")
    return ADAPTERS.get(key)
