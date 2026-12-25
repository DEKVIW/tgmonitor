"""Background runtime for cleaning invalid learning-resource records.

The cleanup is intentionally a singleton runtime task.  It keeps one small
status file instead of creating database rows or an unbounded task history.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
import uuid
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.models import engine
from app.services.learning_resources import (
    LearningCleanupStopped,
    cleanup_invalid_learning_resources,
)
from app.services.link_check.validator import LinkCheckStopped

logger = logging.getLogger(__name__)

TASK_STATUS_PATH = Path(__file__).resolve().parents[2] / "data" / "runtime" / "learning_invalid_cleanup.json"
MAX_LOG_LINES = 40
MAX_FAILURES = 100
FINAL_STATUS_RETENTION_SECONDS = 60 * 60
RUNNING_STATUSES = {"queued", "running", "stopping"}
FINAL_STATUSES = {"completed", "failed", "stopped"}

_status_lock = threading.RLock()
_worker_thread: Optional[threading.Thread] = None
_worker_task_id: Optional[str] = None
_status: Optional[dict[str, Any]] = None


def _now_iso() -> str:
    return datetime.now().isoformat()


def _parse_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _clone(status: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    return deepcopy(status) if status is not None else None


def _read_status() -> Optional[dict[str, Any]]:
    if not TASK_STATUS_PATH.exists():
        return None
    try:
        payload = json.loads(TASK_STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("failed to read learning cleanup status: %s", exc)
        return None
    return payload if isinstance(payload, dict) else None


def _write_status(status: dict[str, Any]) -> None:
    TASK_STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = TASK_STATUS_PATH.with_name(
        f"{TASK_STATUS_PATH.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    )
    temporary_path.write_text(
        json.dumps(status, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    os.replace(temporary_path, TASK_STATUS_PATH)


def _clear_status() -> None:
    try:
        TASK_STATUS_PATH.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("failed to clear learning cleanup status: %s", exc)


def _normalize_logs(logs: Any) -> list[str]:
    values = [str(item) for item in logs or [] if str(item).strip()]
    return values[-MAX_LOG_LINES:]


def _build_status(task_id: str) -> dict[str, Any]:
    now = _now_iso()
    return {
        "task_id": task_id,
        "status": "queued",
        "progress": 0,
        "current_phase": "queued",
        "total_resources": 0,
        "total_links": 0,
        "checked_links": 0,
        "valid_links": 0,
        "invalid_links": 0,
        "uncertain_links": 0,
        "failed_records": 0,
        "deleted_resources": 0,
        "skipped_resources": 0,
        "deletion_total": 0,
        "deletion_checked": 0,
        "failures": [],
        "failure_count": 0,
        "error": None,
        "started_at": now,
        "updated_at": now,
        "completed_at": None,
        "stop_requested": False,
        "owner_pid": os.getpid(),
        "logs": [f"[{datetime.now().strftime('%H:%M:%S')}] 清理任务已创建，等待开始"],
    }


def _set_status(*, persist: bool = True, append_log: Optional[str] = None, **fields: Any) -> dict[str, Any]:
    global _status
    with _status_lock:
        current = _status or _read_status() or {}
        if append_log:
            logs = _normalize_logs(current.get("logs"))
            logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {append_log}")
            current["logs"] = _normalize_logs(logs)
        current.update(fields)
        current["logs"] = _normalize_logs(current.get("logs"))
        current["updated_at"] = _now_iso()
        _status = current
        if persist:
            try:
                _write_status(current)
            except OSError as exc:
                logger.warning("failed to persist learning cleanup status: %s", exc)
        return deepcopy(current)


def _load_current_status() -> Optional[dict[str, Any]]:
    global _status
    with _status_lock:
        if _status is None:
            _status = _read_status()
        return _clone(_status)


def _mark_stale_locked(status: dict[str, Any], reason: str) -> dict[str, Any]:
    global _status
    status.update(
        {
            "status": "stopped",
            "current_phase": "stopped",
            "stop_requested": True,
            "error": reason,
            "completed_at": _now_iso(),
        }
    )
    logs = _normalize_logs(status.get("logs"))
    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {reason}")
    status["logs"] = _normalize_logs(logs)
    status["updated_at"] = _now_iso()
    _status = status
    try:
        _write_status(status)
    except OSError as exc:
        logger.warning("failed to persist stale learning cleanup status: %s", exc)
    return deepcopy(status)


def _get_running_status_locked() -> Optional[dict[str, Any]]:
    global _status
    status = _status or _read_status()
    if not status or status.get("status") not in RUNNING_STATUSES:
        return None

    worker_alive = (
        _worker_thread is not None
        and _worker_thread.is_alive()
        and _worker_task_id == str(status.get("task_id") or "")
    )
    try:
        owner_pid = int(status.get("owner_pid") or 0)
    except (TypeError, ValueError):
        owner_pid = 0
    if owner_pid != os.getpid() or not worker_alive:
        return _mark_stale_locked(status, "服务已重启，未完成的清理任务已安全停止")
    _status = status
    return deepcopy(status)


def _prune_expired_final_locked(status: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not status or status.get("status") not in FINAL_STATUSES:
        return status
    updated_at = _parse_datetime(status.get("updated_at"))
    if updated_at is None or datetime.now() - updated_at <= timedelta(seconds=FINAL_STATUS_RETENTION_SECONDS):
        return status
    global _status
    _status = None
    _clear_status()
    return None


def start_cleanup_invalid_task() -> tuple[dict[str, Any], bool]:
    global _status, _worker_thread, _worker_task_id
    with _status_lock:
        current = _get_running_status_locked()
        if current is not None and current.get("status") in RUNNING_STATUSES:
            current["reused_existing"] = True
            return current, False

        task_id = str(uuid.uuid4())
        _status = _build_status(task_id)
        _write_status(_status)
        _worker_task_id = task_id
        _worker_thread = threading.Thread(
            target=_run_cleanup_task,
            args=(task_id,),
            daemon=True,
            name=f"learning-cleanup-{task_id[:8]}",
        )
        _worker_thread.start()
        return deepcopy(_status), True


def get_cleanup_invalid_task_status(task_id: str) -> Optional[dict[str, Any]]:
    with _status_lock:
        status = _status or _read_status()
        if not status or str(status.get("task_id") or "") != str(task_id):
            return None
        if status.get("status") in RUNNING_STATUSES:
            return _get_running_status_locked()
        return _prune_expired_final_locked(status)


def get_active_cleanup_invalid_task() -> Optional[dict[str, Any]]:
    with _status_lock:
        status = _get_running_status_locked()
        return status if status and status.get("status") in RUNNING_STATUSES else None


def request_cleanup_invalid_task_stop(task_id: str) -> Optional[dict[str, Any]]:
    with _status_lock:
        status = _status or _read_status()
        if not status or str(status.get("task_id") or "") != str(task_id):
            return None
        if status.get("status") in FINAL_STATUSES:
            return deepcopy(status)
        return _set_status(
            status="stopping",
            stop_requested=True,
            current_phase=status.get("current_phase") or "stopping",
            append_log="已收到停止请求，正在安全结束当前检测",
        )


def _stop_requested(task_id: str) -> bool:
    with _status_lock:
        status = _status or _read_status() or {}
        return str(status.get("task_id") or "") == task_id and bool(status.get("stop_requested"))


async def _run_cleanup(task_id: str) -> None:
    last_progress_persist = 0.0

    async def on_progress(payload: dict[str, Any]) -> None:
        nonlocal last_progress_persist
        phase = str(payload.get("phase") or "checking_links")
        total_links = int(payload.get("total_links") or 0)
        checked_links = int(payload.get("checked_links") or 0)
        deletion_total = int(payload.get("deletion_total") or 0)
        deletion_checked = int(payload.get("deletion_checked") or 0)
        if phase == "deleting":
            progress = 90 if deletion_total <= 0 else 90 + int(deletion_checked / deletion_total * 10)
        else:
            progress = 0 if total_links <= 0 else int(checked_links / total_links * 90)
        now = time.monotonic()
        if checked_links == total_links or deletion_checked == deletion_total or now - last_progress_persist >= 1:
            last_progress_persist = now
            _set_status(
                persist=True,
                status="stopping" if _stop_requested(task_id) else "running",
                current_phase=phase,
                progress=min(99, max(0, progress)),
                total_resources=int(payload.get("total_resources") or 0),
                total_links=total_links,
                checked_links=checked_links,
                valid_links=int(payload.get("valid_links") or 0),
                invalid_links=int(payload.get("invalid_links") or 0),
                uncertain_links=int(payload.get("uncertain_links") or 0),
                failed_records=int(payload.get("failed_records") or 0),
                deletion_total=deletion_total,
                deletion_checked=deletion_checked,
            )

    try:
        _set_status(status="running", current_phase="preparing", append_log="开始扫描已发布和失败资料")
        with Session(engine) as session:
            result = await cleanup_invalid_learning_resources(
                session,
                progress_callback=on_progress,
                should_stop=lambda: _stop_requested(task_id),
            )
            session.commit()

        failures = list(result.get("failures") or [])
        _set_status(
            status="completed",
            current_phase="completed",
            progress=100,
            total_resources=int(result.get("total_resources") or 0),
            total_links=int(result.get("total_links") or 0),
            checked_links=int(result.get("checked_links") or 0),
            valid_links=int(result.get("valid_links") or 0),
            invalid_links=int(result.get("invalid_links") or 0),
            uncertain_links=int(result.get("uncertain_links") or 0),
            failed_records=int(result.get("failed_records") or 0),
            deleted_resources=int(result.get("deleted_resources") or 0),
            skipped_resources=int(result.get("skipped_resources") or 0),
            deletion_total=int(result.get("deletion_total") or 0),
            deletion_checked=int(result.get("deletion_total") or 0),
            failures=failures[:MAX_FAILURES],
            failure_count=len(failures),
            error=None,
            completed_at=_now_iso(),
            append_log=(
                f"清理完成：删除 {int(result.get('deleted_resources') or 0)} 条，"
                f"保留 {int(result.get('skipped_resources') or 0)} 条"
            ),
        )
    except (LearningCleanupStopped, LinkCheckStopped) as exc:
        _set_status(
            status="stopped",
            current_phase="stopped",
            error=str(exc) or "任务已停止",
            completed_at=_now_iso(),
            append_log="清理任务已停止，未提交本轮删除结果",
        )
    except Exception as exc:
        logger.exception("learning cleanup task %s failed", task_id)
        _set_status(
            status="failed",
            current_phase="failed",
            error=str(exc),
            completed_at=_now_iso(),
            append_log=f"清理任务失败：{exc}",
        )


def _run_cleanup_task(task_id: str) -> None:
    global _worker_thread, _worker_task_id
    try:
        asyncio.run(_run_cleanup(task_id))
    finally:
        with _status_lock:
            if _worker_task_id == task_id:
                _worker_thread = None
                _worker_task_id = None
