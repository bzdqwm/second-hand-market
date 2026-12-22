"""Step 19 智能找货的门面（facade）。

实现已经搬到 `app/chains/guide_graph.py`，这里只重导出，保证
`from app.services import guide` 这种老路径不断。

## 为什么留这层

`routers/guide.py` 里写的是 `guide_service.run_guide(...)`。
如果不留门面，就得同时改路由、改测试脚本、改所有调用点——
重构的目的是让人好找，不是让人多改十处 import。

新代码请直接：
    from app.chains.guide_graph import run_guide
"""

from app.chains.guide_graph import (  # noqa: F401
    Candidate,
    GuideState,
    build_graph,
    route_after_decide,
    run_guide,
)

__all__ = ["run_guide", "build_graph", "Candidate", "GuideState", "route_after_decide"]
