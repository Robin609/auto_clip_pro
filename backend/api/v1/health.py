"""
健康检查API路由
"""

from fastapi import APIRouter
from datetime import datetime
from typing import Dict, Any

router = APIRouter()


@router.get("/")
async def health_check() -> Dict[str, Any]:
    """健康检查端点."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    }


@router.get("/video-categories")
async def get_video_categories() -> Dict[str, Any]:
    """获取视频分类配置（注意：此路由实际路径为 /api/v1/health/video-categories）."""
    # 实际使用的端点在 main.py 中直接注册，路径为 /api/v1/video-categories
    return _get_categories_data()


def _get_categories_data() -> Dict[str, Any]:
    """获取分类数据，供 main.py 调用."""
    return {
        "categories": [
            {
                "value": "knowledge",
                "name": "知识科普",
                "description": "科学、技术、历史、文化等知识类内容",
                "icon": "book",
                "color": "#1890ff"
            },
            {
                "value": "entertainment_pro_match",
                "name": "职业比赛",
                "description": "电竞职业赛事高光、精彩操作集锦",
                "icon": "trophy",
                "color": "#52c41a"
            },
            {
                "value": "entertainment_streamer",
                "name": "主播直播",
                "description": "主播直播互动、搞笑名场面",
                "icon": "video-camera",
                "color": "#faad14"
            },
            {
                "value": "entertainment_hot_event",
                "name": "热点事件",
                "description": "网络热点、名场面、高传播性片段",
                "icon": "fire",
                "color": "#ff4d4f"
            },
            {
                "value": "experience",
                "name": "生活经验",
                "description": "生活技巧、美食、旅行、手工等实用内容",
                "icon": "heart",
                "color": "#fa8c16"
            },
            {
                "value": "opinion",
                "name": "观点评论",
                "description": "时事评论、观点分享、社会话题等",
                "icon": "message",
                "color": "#722ed1"
            },
            {
                "value": "business",
                "name": "商业财经",
                "description": "商业分析、财经资讯、投资理财等",
                "icon": "dollar",
                "color": "#13c2c2"
            },
            {
                "value": "speech",
                "name": "演讲访谈",
                "description": "演讲、访谈、对话等口语化内容",
                "icon": "sound",
                "color": "#eb2f96"
            }
        ],
        "default_category": "knowledge"
    }