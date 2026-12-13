"""舱隙 · 共享会议舱拼时推荐。按命令和资源名称注册业务入口。"""
from domain import release_handler
from domain import request_handler
from domain import fit_handler
from domain import hold_handler
from domain import settle_handler

ACTIONS = {
    'release': release_handler,
    'request': request_handler,
    'fit': fit_handler,
    'hold': hold_handler,
    'settle': settle_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '舱隙 · 共享会议舱拼时推荐'
