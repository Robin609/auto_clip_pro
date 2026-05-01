"""
任务提交工具
独立的工具函数，避免循环导入问题
支持 Celery 异步和直接同步两种执行模式
"""

import logging
import threading
import uuid
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# 检测 Celery worker 是否可用
_celery_available = False
try:
    from ..core.celery_app import celery_app
    # 尝试检查 worker 是否在线
    inspect = celery_app.control.inspect(timeout=2)
    active_queues = inspect.active_queues()
    if active_queues:
        _celery_available = True
        logger.info("Celery worker 在线，使用异步模式")
    else:
        logger.warning("Celery worker 不在线，将使用同步模式")
except Exception as e:
    logger.warning(f"Celery 不可用 ({e})，将使用同步模式")


def _run_pipeline_sync(project_id: str, input_video_path: str, input_srt_path: str):
    """在后台线程中同步运行 pipeline"""
    import asyncio
    try:
        logger.info(f"[同步模式] 开始处理项目: {project_id}")
        from backend.services.simple_pipeline_adapter import create_simple_pipeline_adapter
        from backend.core.database import SessionLocal
        from backend.models.project import Project

        # 读取视频分类
        video_category = None
        db = SessionLocal()
        try:
            project = db.query(Project).filter(Project.id == project_id).first()
            if project and project.processing_config:
                video_category = project.processing_config.get("video_category")
        finally:
            db.close()

        task_id = str(uuid.uuid4())
        pipeline_adapter = create_simple_pipeline_adapter(project_id, task_id, video_category=video_category)
        result = asyncio.run(pipeline_adapter.process_project_sync(input_video_path, input_srt_path))

        # 更新项目状态
        db = SessionLocal()
        try:
            project = db.query(Project).filter(Project.id == project_id).first()
            if project:
                if result.get("status") == "failed":
                    project.status = "failed"
                else:
                    project.status = "completed"
                from datetime import datetime
                project.updated_at = datetime.utcnow()
                project.completed_at = datetime.utcnow()
                db.commit()
                logger.info(f"[同步模式] 项目 {project_id} 处理完成: {project.status}")
        finally:
            db.close()

    except Exception as e:
        logger.error(f"[同步模式] 处理项目 {project_id} 失败: {e}")
        # 标记项目为失败
        try:
            from backend.core.database import SessionLocal
            from backend.models.project import Project
            from datetime import datetime
            db = SessionLocal()
            try:
                project = db.query(Project).filter(Project.id == project_id).first()
                if project:
                    project.status = "failed"
                    project.updated_at = datetime.utcnow()
                    db.commit()
            finally:
                db.close()
        except Exception:
            pass


def submit_video_pipeline_task(project_id: str, input_video_path: str, input_srt_path: str) -> Dict[str, Any]:
    """
    提交视频流水线任务
    优先使用 Celery 异步模式，不可用时退回同步线程模式

    Args:
        project_id: 项目ID
        input_video_path: 输入视频路径
        input_srt_path: 输入SRT路径

    Returns:
        任务提交结果
    """
    global _celery_available

    try:
        logger.info(f"提交视频流水线任务: {project_id}")

        if _celery_available:
            try:
                celery_task = celery_app.send_task(
                    'backend.tasks.processing.process_video_pipeline',
                    args=[project_id, input_video_path, input_srt_path]
                )
                logger.info(f"视频流水线任务已提交(Celery): {celery_task.id}")
                return {
                    'success': True,
                    'task_id': celery_task.id,
                    'status': 'PENDING',
                    'message': '视频流水线任务已提交'
                }
            except Exception as e:
                logger.warning(f"Celery 提交失败，切换到同步模式: {e}")
                _celery_available = False

        # 同步模式：在后台线程中运行
        task_id = str(uuid.uuid4())
        logger.info(f"[同步模式] 在后台线程中启动处理: {project_id}")
        thread = threading.Thread(
            target=_run_pipeline_sync,
            args=(project_id, input_video_path, input_srt_path),
            daemon=True,
            name=f"pipeline-{project_id[:8]}"
        )
        thread.start()

        return {
            'success': True,
            'task_id': task_id,
            'status': 'PENDING',
            'message': '视频流水线任务已提交(同步模式)'
        }

    except Exception as e:
        logger.error(f"提交视频流水线任务失败: {project_id}, 错误: {e}")
        return {
            'success': False,
            'error': str(e),
            'message': '任务提交失败'
        }


def submit_single_step_task(project_id: str, step: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    提交单个步骤任务

    Args:
        project_id: 项目ID
        step: 步骤名称
        config: 处理配置

    Returns:
        任务提交结果
    """
    try:
        logger.info(f"提交单个步骤任务: {project_id}, {step}")

        if _celery_available:
            try:
                celery_task = celery_app.send_task(
                    'tasks.processing.process_single_step',
                    args=[project_id, step, config]
                )
                logger.info(f"单个步骤任务已提交: {celery_task.id}")
                return {
                    'success': True,
                    'task_id': celery_task.id,
                    'step': step,
                    'status': 'PENDING',
                    'message': f'步骤 {step} 任务已提交'
                }
            except Exception:
                _celery_available = False

        return {
            'success': False,
            'error': 'Celery不可用且不支持同步单步任务',
            'message': '任务提交失败'
        }

    except Exception as e:
        logger.error(f"提交单个步骤任务失败: {project_id}, {step}, 错误: {e}")
        return {
            'success': False,
            'error': str(e),
            'message': '任务提交失败'
        }
