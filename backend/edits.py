import sqlite3
from threading import Lock

from backend.errors import AgentError
from backend.storage import load_proposal, mark_proposal_applied
from backend.proposal_files import inspect_proposal_file, write_proposal_change

_apply_lock = Lock()

# 只展示核对状态，不回显文件正文或备份路径。
_CONTENT_STATUS = {
    "original": "当前文件仍是原版。",
    "matches_proposal": "当前文件内容与提案结果一致。",
    "changed": "当前文件有其他变化。",
    "unknown": "无法确认当前文件内容。",
}


def apply_proposal(
    conversation_id: str,
    proposal_id: str,
) -> dict:
    # 输入：conversation_id和proposal_id为str，仅按编号从数据库读取提案；用户确认和来源检查由HTTP入口负责。
    # 返回：成功时{'proposal_id': 提案编号, 'status': 'applied'}；失败抛AgentError。
    # 副作用：在进程内锁中检查、备份并实际修改演练文件，再记录数据库状态和备份路径；文件与数据库不是联合事务。
    with _apply_lock:
        proposal = load_proposal(conversation_id, proposal_id)

        if proposal is None:
            raise AgentError(
                "proposal_not_found",
                "没有找到属于该会话的提案",
                status_code=404,
            )

        if proposal["status"] != "pending":
            raise AgentError(
                "tool_rejected",
                "提案不是待应用状态，不能继续",
            )

        try:
            backup_path = write_proposal_change(proposal)
        except OSError:
            raise AgentError(
                "proposal_write_uncertain",
                "文件操作未正常完成。核对结果："
                + _CONTENT_STATUS[inspect_proposal_file(proposal)]
                + "请检查文件和备份，不要直接重试。",
                status_code=500,
            ) from None

        try:
            recorded = mark_proposal_applied(
                conversation_id,
                proposal_id,
                str(backup_path),
            )
        except sqlite3.Error:
            recorded = False

        if not recorded:
            raise AgentError(
                "proposal_record_failed",
                "提案状态未能确认保存。核对结果："
                + _CONTENT_STATUS[inspect_proposal_file(proposal)]
                + "请检查文件、数据库和备份，不要直接重试。",
                status_code=500,
            ) from None

        return {
            "proposal_id": proposal_id,
            "status": "applied",
        }

def inspect_saved_proposal(conversation_id: str, proposal_id: str) -> dict[str, str]:
    with _apply_lock:
        proposal = load_proposal(conversation_id, proposal_id)

        if proposal is None:
            raise AgentError(
                "proposal_not_found",
                "没有找到属于该会话的提案",
                status_code=404,
            )

        else:
            return{
                'status': proposal["status"],
                "content_status": inspect_proposal_file(proposal)
            }