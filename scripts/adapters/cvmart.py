#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极市平台 adapter：SPA/接口需参数，未验证公开列表，标 blocked。"""

from .base import Adapter, BlockedError


class CvmartAdapter(Adapter):
    id = "cvmart"

    def fetch(self):
        raise BlockedError(
            "极市打榜列表为 SPA（/api/competition/list 返回 HTML 壳）；"
            "需浏览器或登录态，标 blocked，改人工/搜索")
