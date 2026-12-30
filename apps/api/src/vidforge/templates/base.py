"""视频母版抽象基类与工厂注册表。

横向扩展指南：
    新增母版时，在 ``templates/`` 目录下新建继承自 :class:`VideoTemplate` 的类，
    定义类属性并实现 :meth:`VideoTemplate.build_storyboard`，最后添加
    ``@TemplateRegistry.register`` 装饰器即可自动暴露至前后台。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from vidforge.domain.schemas import (
    AspectRatio,
    AssetItem,
    Storyboard,
    TemplateMeta,
    ViralRecipe,
)


class VideoTemplate(ABC):
    """视频母版基类，用于通过固定骨架与节奏限制 AI 自由度以换取产出稳定性。"""

    template_id: str
    name: str
    category: str
    tag: str
    summary: str
    rhythm_label: str
    default_duration_sec: int = 20
    default_aspect_ratio: AspectRatio = "9:16"
    estimated_cost_cny: float = 4.6
    accent_gradient: str = "from-[#1E1B4B] via-[#4338CA] to-[#F97316]"
    supports_hud_shell: bool = False

    def metadata(self) -> TemplateMeta:
        return TemplateMeta(
            id=self.template_id,
            name=self.name,
            category=self.category,
            tag=self.tag,
            summary=self.summary,
            rhythm_label=self.rhythm_label,
            default_duration_sec=self.default_duration_sec,
            default_aspect_ratio=self.default_aspect_ratio,
            estimated_cost_cny=self.estimated_cost_cny,
            accent_gradient=self.accent_gradient,
            supports_hud_shell=self.supports_hud_shell,
        )

    @abstractmethod
    def build_storyboard(
        self,
        *,
        brief: str,
        aspect_ratio: AspectRatio,
        language: str,
        assets: list[AssetItem],
        target_duration_sec: int | None = None,
        recipe: ViralRecipe | None = None,
    ) -> Storyboard:
        """按目标总时长与受约束结构生成强类型多幕分镜蓝图。"""


class TemplateRegistry:
    """Factory + Registry for horizontally extensible golden templates."""

    _templates: dict[str, type[VideoTemplate]] = {}

    @classmethod
    def register(cls, template_cls: type[VideoTemplate]) -> type[VideoTemplate]:
        cls._templates[template_cls.template_id] = template_cls
        return template_cls

    @classmethod
    def create(cls, template_id: str) -> VideoTemplate:
        template_cls = cls._templates.get(template_id)
        if template_cls is None:
            raise ValueError(f"Unknown template: {template_id}")
        return template_cls()

    @classmethod
    def list_metadata(cls) -> list[TemplateMeta]:
        return [template_cls().metadata() for template_cls in cls._templates.values()]
