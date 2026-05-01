"""
设置API路由
"""

from typing import Dict, Any, Optional, List
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import os
import json
import uuid
from pathlib import Path

router = APIRouter()

class SettingsRequest(BaseModel):
    """设置请求模型"""
    llm_provider: Optional[str] = None
    dashscope_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    siliconflow_api_key: Optional[str] = None
    model_name: Optional[str] = None
    base_url: Optional[str] = None
    chunk_size: Optional[int] = None
    min_score_threshold: Optional[float] = None
    max_clips_per_collection: Optional[int] = None
    export_base_dir: Optional[str] = None

class SaveProfileRequest(BaseModel):
    """保存配置档案请求"""
    profile_name: str
    llm_provider: str
    api_key: str
    model_name: str
    base_url: str = ""

class DeleteProfileRequest(BaseModel):
    """删除配置档案请求"""
    profile_id: str

class ApiKeyTestRequest(BaseModel):
    """API密钥测试请求"""
    provider: str
    api_key: str
    model_name: str

class ApiKeyTestResponse(BaseModel):
    """API密钥测试响应"""
    success: bool
    error: Optional[str] = None

def get_settings_file_path() -> Path:
    """获取设置文件路径"""
    from ...core.path_utils import get_settings_file_path as get_settings_path
    return get_settings_path()

def load_settings() -> Dict[str, Any]:
    """加载设置"""
    settings_file = get_settings_file_path()
    default_settings = {
        "llm_provider": "dashscope",
        "dashscope_api_key": "",
        "openai_api_key": "",
        "gemini_api_key": "",
        "siliconflow_api_key": "",
        "model_name": "qwen-plus",
        "base_url": "",
        "chunk_size": 5000,
        "min_score_threshold": 0.7,
        "max_clips_per_collection": 5,
        "export_base_dir": "",
        "saved_profiles": [],
        "active_profile_id": ""
    }

    if settings_file.exists():
        try:
            with open(settings_file, 'r', encoding='utf-8') as f:
                saved_settings = json.load(f)
                default_settings.update(saved_settings)
        except Exception as e:
            print(f"加载设置文件失败: {e}")

    # 确保 saved_profiles 是列表
    if not isinstance(default_settings.get("saved_profiles"), list):
        default_settings["saved_profiles"] = []

    return default_settings


# 各提供商的默认 base_url
PROVIDER_DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "dashscope": "",
    "gemini": "",
    "siliconflow": "https://api.siliconflow.cn/v1",
}

@router.get("/default-base-url")
async def get_default_base_url(provider: str) -> Dict[str, str]:
    """获取指定提供商的默认 base_url"""
    default_url = PROVIDER_DEFAULT_BASE_URLS.get(provider, "")
    return {"default_base_url": default_url}

def save_settings(settings: Dict[str, Any]):
    """保存设置"""
    settings_file = get_settings_file_path()
    settings_file.parent.mkdir(parents=True, exist_ok=True)

    try:
        with open(settings_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存设置失败: {e}")

@router.get("/")
async def get_settings():
    """获取系统设置"""
    try:
        settings = load_settings()
        return settings
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"加载设置失败: {e}")

@router.post("/")
async def update_settings(request: SettingsRequest):
    """更新系统设置"""
    try:
        settings = load_settings()

        if request.llm_provider is not None:
            settings["llm_provider"] = request.llm_provider

        if request.dashscope_api_key is not None:
            settings["dashscope_api_key"] = request.dashscope_api_key
            os.environ["DASHSCOPE_API_KEY"] = request.dashscope_api_key

        if request.openai_api_key is not None:
            settings["openai_api_key"] = request.openai_api_key

        if request.gemini_api_key is not None:
            settings["gemini_api_key"] = request.gemini_api_key

        if request.siliconflow_api_key is not None:
            settings["siliconflow_api_key"] = request.siliconflow_api_key

        if request.model_name is not None:
            settings["model_name"] = request.model_name

        if request.base_url is not None:
            settings["base_url"] = request.base_url.strip().rstrip("/")

        if request.chunk_size is not None:
            settings["chunk_size"] = request.chunk_size

        if request.min_score_threshold is not None:
            settings["min_score_threshold"] = request.min_score_threshold

        if request.max_clips_per_collection is not None:
            settings["max_clips_per_collection"] = request.max_clips_per_collection

        if request.export_base_dir is not None:
            export_dir = request.export_base_dir.strip()
            if export_dir:
                export_path = Path(export_dir)
                if not export_path.is_absolute():
                    raise HTTPException(status_code=400, detail="导出路径必须是绝对路径")
                export_path.mkdir(parents=True, exist_ok=True)
            settings["export_base_dir"] = export_dir

        save_settings(settings)

        try:
            from ...core.llm_manager import get_llm_manager
            llm_manager = get_llm_manager()
            llm_manager.update_settings(settings)
        except Exception as e:
            print(f"更新LLM管理器失败: {e}")

        return {"message": "设置更新成功"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新设置失败: {e}")


# ========== 配置档案 API ==========

@router.get("/saved-profiles")
async def get_saved_profiles():
    """获取所有已保存的配置档案"""
    settings = load_settings()
    return {"profiles": settings.get("saved_profiles", []), "active_profile_id": settings.get("active_profile_id", "")}


@router.post("/saved-profiles")
async def save_profile(request: SaveProfileRequest):
    """保存当前配置为命名档案"""
    settings = load_settings()
    profiles = settings.get("saved_profiles", [])

    # 创建档案
    profile_id = str(uuid.uuid4())[:8]
    profile = {
        "id": profile_id,
        "name": request.profile_name.strip(),
        "llm_provider": request.llm_provider,
        "api_key": request.api_key,
        "model_name": request.model_name,
        "base_url": request.base_url.strip().rstrip("/"),
    }

    profiles.append(profile)
    settings["saved_profiles"] = profiles
    save_settings(settings)

    return {"message": "配置档案已保存", "profile": profile}


@router.post("/saved-profiles/apply")
async def apply_profile(request: DeleteProfileRequest):
    """应用某个配置档案（切换到该档案的配置）"""
    settings = load_settings()
    profiles = settings.get("saved_profiles", [])

    target = None
    for p in profiles:
        if p["id"] == request.profile_id:
            target = p
            break

    if not target:
        raise HTTPException(status_code=404, detail="配置档案不存在")

    # 将档案配置写入当前设置
    provider = target["llm_provider"]
    api_key_field = f"{provider}_api_key"

    settings["llm_provider"] = provider
    settings[api_key_field] = target["api_key"]
    settings["model_name"] = target["model_name"]
    settings["base_url"] = target["base_url"]
    settings["active_profile_id"] = target["id"]

    # 同步环境变量
    if provider == "dashscope":
        os.environ["DASHSCOPE_API_KEY"] = target["api_key"]

    save_settings(settings)

    # 更新 LLM 管理器
    try:
        from ...core.llm_manager import get_llm_manager
        llm_manager = get_llm_manager()
        llm_manager.update_settings(settings)
    except Exception as e:
        print(f"更新LLM管理器失败: {e}")

    return {"message": f"已切换到配置: {target['name']}", "settings": {
        "llm_provider": settings["llm_provider"],
        "model_name": settings["model_name"],
        "base_url": settings["base_url"],
    }}


@router.delete("/saved-profiles/{profile_id}")
async def delete_profile(profile_id: str):
    """删除配置档案"""
    settings = load_settings()
    profiles = settings.get("saved_profiles", [])

    new_profiles = [p for p in profiles if p["id"] != profile_id]
    if len(new_profiles) == len(profiles):
        raise HTTPException(status_code=404, detail="配置档案不存在")

    settings["saved_profiles"] = new_profiles
    # 如果删除的是当前激活的档案，清除激活标记
    if settings.get("active_profile_id") == profile_id:
        settings["active_profile_id"] = ""
    save_settings(settings)

    return {"message": "配置档案已删除"}


# ========== 测试 & 信息 API ==========

@router.post("/test-api-key")
async def test_api_key(request: ApiKeyTestRequest) -> ApiKeyTestResponse:
    """测试API密钥"""
    try:
        from ...core.llm_manager import get_llm_manager
        from ...core.llm_providers import ProviderType

        try:
            provider_type = ProviderType(request.provider)
        except ValueError:
            return ApiKeyTestResponse(success=False, error=f"不支持的提供商类型: {request.provider}")

        llm_manager = get_llm_manager()
        settings = load_settings()
        base_url = settings.get("base_url", "").strip() or None
        success = llm_manager.test_provider_connection(provider_type, request.api_key, request.model_name, base_url=base_url)

        if success:
            return ApiKeyTestResponse(success=True)
        else:
            return ApiKeyTestResponse(success=False, error="API连接测试失败")

    except Exception as e:
        return ApiKeyTestResponse(success=False, error=str(e))

@router.get("/available-models")
async def get_available_models():
    """获取所有可用模型"""
    try:
        from ...core.llm_manager import get_llm_manager
        llm_manager = get_llm_manager()
        return llm_manager.get_all_available_models()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取可用模型失败: {e}")

@router.get("/current-provider")
async def get_current_provider():
    """获取当前提供商信息"""
    try:
        from ...core.llm_manager import get_llm_manager
        llm_manager = get_llm_manager()
        return llm_manager.get_current_provider_info()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取当前提供商信息失败: {e}")
