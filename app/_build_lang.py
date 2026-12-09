# -*- coding: utf-8 -*-
"""构建期默认语言（打包脚本会改写这个文件）。

源码运行 = 中文；打英文安装包时，build_release.ps1 会把 staging 里的
这个文件改成 DEFAULT_LANG = "en"，这样首次启动的注册界面、默认任务/成就/
物品就都是英语。
"""

DEFAULT_LANG = "zh"
