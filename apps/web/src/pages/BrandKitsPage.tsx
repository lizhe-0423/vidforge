import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Image as ImageIcon,
  Layers,
  Loader2,
  Palette,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { useMemo, useState } from 'react';

import { api } from '../api/client';
import { MediaPickerModal } from '../components/flow/MediaPickerModal';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { AspectRatio, AssetItem, BrandKitItem } from '../types/vidforge';

interface BrandKitsPageProps {
  kits: BrandKitItem[];
  assets: AssetItem[];
}

const STYLE_CHIPS = [
  '影棚商业写实风格',
  '深灰金属科技渲染',
  '自然柔光生活方式',
  '极简纯白电商主图',
  '复古胶片电影质感',
];

function isImageAsset(asset: AssetItem): boolean {
  return asset.kind === 'product_image' || asset.kind === 'generated_image';
}

export function BrandKitsPage({ kits, assets }: BrandKitsPageProps) {
  const queryClient = useQueryClient();
  const { setActivePage, setStudioTab, showToast } = useWorkspaceStore();

  const [modalOpen, setModalOpen] = useState(false);
  const [editingKit, setEditingKit] = useState<BrandKitItem | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);

  const [name, setName] = useState('');
  const [visualStyle, setVisualStyle] = useState(STYLE_CHIPS[0]);
  const [colors, setColors] = useState<string[]>(['#1D1D1F', '#F97316', '#F6F5FC']);
  const [sellingPointsText, setSellingPointsText] = useState('');
  const [forbiddenText, setForbiddenText] = useState('');
  const [anchorIds, setAnchorIds] = useState<string[]>([]);
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>('9:16');

  const assetsById = useMemo(
    () => Object.fromEntries(assets.map((a) => [a.id, a])),
    [assets]
  );

  const projectGroups = useMemo(() => {
    const map = new Map<string, AssetItem[]>();
    for (const a of assets) {
      if (!isImageAsset(a)) continue;
      const g = a.group_name?.trim() || '未归类项目';
      const arr = map.get(g) ?? [];
      arr.push(a);
      map.set(g, arr);
    }
    return Array.from(map.entries());
  }, [assets]);

  const createMutation = useMutation({
    mutationFn: api.createBrandKit,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['brand-kits'] });
      setModalOpen(false);
      showToast('定妆风格卡已创建');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: Parameters<typeof api.updateBrandKit>[1] }) =>
      api.updateBrandKit(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['brand-kits'] });
      setModalOpen(false);
      setEditingKit(null);
      showToast('定妆风格卡已更新');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteBrandKit,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['brand-kits'] });
      showToast('定妆风格卡已删除');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const openCreateModal = () => {
    setEditingKit(null);
    setName('');
    setVisualStyle(STYLE_CHIPS[0]);
    setColors(['#1D1D1F', '#F97316', '#F6F5FC']);
    setSellingPointsText('');
    setForbiddenText('');
    setAnchorIds([]);
    setAspectRatio('9:16');
    setModalOpen(true);
  };

  const openEditModal = (kit: BrandKitItem) => {
    setEditingKit(kit);
    setName(kit.name);
    setVisualStyle(kit.visual_style);
    setColors(kit.color_palette.length >= 3 ? kit.color_palette.slice(0, 3) : ['#1D1D1F', '#F97316', '#F6F5FC']);
    setSellingPointsText(kit.selling_points.join('\n'));
    setForbiddenText(kit.forbidden_words.join('、'));
    setAnchorIds(kit.anchor_asset_ids);
    setAspectRatio(kit.default_aspect_ratio);
    setModalOpen(true);
  };

  const handleQuickCreateFromFolder = (groupName: string, items: AssetItem[]) => {
    createMutation.mutate({
      name: groupName,
      visual_style: STYLE_CHIPS[0],
      color_palette: ['#1D1D1F', '#F97316', '#F6F5FC'],
      selling_points: [],
      forbidden_words: [],
      anchor_asset_ids: items.slice(0, 4).map((a) => a.id),
      default_aspect_ratio: '9:16',
    });
  };

  const handleSave = () => {
    const cleanName = name.trim();
    if (!cleanName) {
      showToast('请输入定妆卡名称');
      return;
    }
    const sellingPoints = sellingPointsText
      .split(/[\n,，、;；]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    const forbiddenWords = forbiddenText
      .split(/[\n,，、;；]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    const payload = {
      name: cleanName,
      visual_style: visualStyle.trim() || STYLE_CHIPS[0],
      color_palette: colors,
      selling_points: sellingPoints,
      forbidden_words: forbiddenWords,
      anchor_asset_ids: anchorIds,
      default_aspect_ratio: aspectRatio,
    };
    if (editingKit) {
      updateMutation.mutate({ id: editingKit.id, payload });
    } else {
      createMutation.mutate(payload);
    }
  };

  const handleUploadFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsUploading(true);
    try {
      const added: string[] = [];
      for (const file of files) {
        const base = file.name.replace(/\.[^.]+$/, '') || '定妆图';
        const created = await api.uploadAsset({
          file,
          groupName: name.trim() || '定妆锚点',
          tagHandle: base.slice(0, 12),
          title: base,
          kind: 'product_image',
          category: '',
        });
        added.push(created.id);
      }
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      setAnchorIds((prev) => Array.from(new Set([...prev, ...added])));
    } catch (err) {
      showToast(err instanceof Error ? err.message : '上传失败');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 className="text-[16px] font-semibold text-[#1D1D1F]">主体定妆与品牌风格</h2>
          <span className="text-[12px] text-[#8E8E93] tabular-nums">{kits.length} 套</span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {projectGroups.length > 0 && (
            <select
              defaultValue=""
              onChange={(e) => {
                const groupName = e.target.value;
                if (!groupName) return;
                const found = projectGroups.find(([g]) => g === groupName);
                if (found) handleQuickCreateFromFolder(found[0], found[1]);
                e.target.value = '';
              }}
              className="h-9 py-0 px-3 rounded-full bg-white border border-black/[0.08] text-[12px] leading-9 font-medium text-[#374151] whitespace-nowrap outline-none cursor-pointer"
            >
              <option value="">从项目素材快速建卡</option>
              {projectGroups.map(([g, items]) => (
                <option key={g} value={g}>
                  {g} · {items.length} 图
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            onClick={openCreateModal}
            className="h-9 px-4 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>新建定妆卡</span>
          </button>
        </div>
      </div>

      {kits.length === 0 ? (
        <div className="rounded-[24px] bg-white border border-dashed border-black/15 p-12 text-center space-y-3">
          <div className="w-11 h-11 rounded-2xl bg-[#FFF4ED] text-[#EA580C] mx-auto flex items-center justify-center">
            <Palette className="w-5 h-5" />
          </div>
          <div className="text-[14px] font-semibold text-[#1D1D1F]">暂无主体定妆风格卡</div>
          <div className="flex items-center justify-center gap-2 pt-1">
            <button
              type="button"
              onClick={openCreateModal}
              className="h-9 px-4 rounded-full bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-semibold cursor-pointer"
            >
              创建第一套定妆卡
            </button>
            {projectGroups[0] && (
              <button
                type="button"
                onClick={() => handleQuickCreateFromFolder(projectGroups[0][0], projectGroups[0][1])}
                className="h-9 px-4 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] text-[#1D1D1F] text-[12px] font-medium cursor-pointer"
              >
                用「{projectGroups[0][0]}」一键建卡
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {kits.map((kit) => {
            const thumbs = kit.anchor_asset_ids
              .map((id) => assetsById[id])
              .filter((a): a is AssetItem => Boolean(a));
            return (
              <div
                key={kit.id}
                className="rounded-[22px] bg-white border border-black/[0.06] p-4 flex flex-col justify-between gap-3.5 shadow-[0_2px_10px_rgba(15,23,42,0.03)]"
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <h3 className="text-[14px] font-semibold text-[#1D1D1F] truncate">
                          {kit.name}
                        </h3>
                        <span className="text-[10px] px-2 py-0.5 rounded-full bg-[#F6F5FC] text-[#4B5563] font-medium">
                          {kit.default_aspect_ratio}
                        </span>
                      </div>
                      <div className="text-[12px] text-[#6E6E73] mt-0.5 truncate">
                        {kit.visual_style}
                      </div>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      {kit.color_palette.slice(0, 3).map((hex, i) => (
                        <span
                          key={i}
                          style={{ backgroundColor: hex }}
                          className="w-4 h-4 rounded-full border border-black/15"
                        />
                      ))}
                    </div>
                  </div>

                  {/* 锁定锚点图条 */}
                  <div className="grid grid-cols-4 gap-2">
                    {[0, 1, 2, 3].map((slot) => {
                      const item = thumbs[slot];
                      return (
                        <div
                          key={slot}
                          className="aspect-square rounded-xl overflow-hidden bg-[#F4F3FA] border border-black/[0.05] flex items-center justify-center"
                        >
                          {item ? (
                            <img
                              src={item.file_url}
                              alt={item.title}
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <ImageIcon className="w-4 h-4 text-[#C4C4CC]" />
                          )}
                        </div>
                      );
                    })}
                  </div>

                  {(kit.selling_points.length > 0 || kit.forbidden_words.length > 0) && (
                    <div className="flex flex-wrap gap-1.5">
                      {kit.selling_points.slice(0, 4).map((sp, i) => (
                        <span
                          key={`sp-${i}`}
                          className="text-[11px] px-2 py-0.5 rounded-md bg-[#FFF4ED] text-[#EA580C]"
                        >
                          {sp}
                        </span>
                      ))}
                      {kit.forbidden_words.slice(0, 3).map((fw, i) => (
                        <span
                          key={`fw-${i}`}
                          className="text-[11px] px-2 py-0.5 rounded-md bg-red-50 text-red-600"
                        >
                          禁用 {fw}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex items-center justify-between gap-2 pt-2.5 border-t border-black/[0.05]">
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => openEditModal(kit)}
                      className="h-8 px-3 rounded-full bg-[#F6F5FC] hover:bg-black/[0.06] text-[12px] font-medium text-[#374151] inline-flex items-center gap-1 cursor-pointer"
                    >
                      <Pencil className="w-3 h-3" />
                      <span>编辑</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteMutation.mutate(kit.id)}
                      className="w-8 h-8 rounded-full hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 flex items-center justify-center cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setActivePage('studio');
                      setStudioTab('image');
                      showToast(`可在图片生成顶部直接选择「${kit.name}」套用`);
                    }}
                    className="h-8 px-3.5 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Sparkles className="w-3 h-3 text-[#F97316]" />
                    <span>去工坊套用</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* 新建与编辑定妆卡弹窗 */}
      {modalOpen && (
        <div
          onClick={() => setModalOpen(false)}
          className="fixed inset-0 z-50 bg-[#0F172A]/30 backdrop-blur-[4px] flex items-center justify-center p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-[540px] rounded-[24px] bg-white border border-black/[0.08] shadow-2xl p-5 space-y-4 max-h-[88vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-[15px] font-semibold text-[#1D1D1F]">
                {editingKit ? '编辑定妆风格卡' : '新建定妆风格卡'}
              </h3>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="w-8 h-8 rounded-full hover:bg-black/[0.05] flex items-center justify-center text-[#6E6E73] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3 text-[12px]">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                <div className="sm:col-span-2 space-y-1">
                  <label className="font-medium text-[#4B5563]">定妆卡名称</label>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="例如 STEAM 电子积木"
                    className="w-full h-9 px-3 rounded-xl bg-[#FAFAFD] border border-black/[0.08] focus:border-[#F97316] outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-medium text-[#4B5563]">常用画幅</label>
                  <select
                    value={aspectRatio}
                    onChange={(e) => setAspectRatio(e.target.value as AspectRatio)}
                    className="w-full h-9 px-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] outline-none"
                  >
                    <option value="9:16">9:16</option>
                    <option value="16:9">16:9</option>
                    <option value="1:1">1:1</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="font-medium text-[#4B5563]">锁定视觉风格</label>
                <input
                  type="text"
                  value={visualStyle}
                  onChange={(e) => setVisualStyle(e.target.value)}
                  className="w-full h-9 px-3 rounded-xl bg-[#FAFAFD] border border-black/[0.08] focus:border-[#F97316] outline-none"
                />
                <div className="flex flex-wrap gap-1.5">
                  {STYLE_CHIPS.map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => setVisualStyle(chip)}
                      className={`px-2.5 py-1 rounded-full text-[11px] border cursor-pointer ${
                        visualStyle === chip
                          ? 'bg-[#FFF4ED] border-[#F97316] text-[#EA580C]'
                          : 'bg-white border-black/[0.08] text-[#6B7280]'
                      }`}
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="font-medium text-[#4B5563]">品牌色板</label>
                <div className="flex items-center gap-3">
                  {colors.map((c, idx) => (
                    <label
                      key={idx}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] cursor-pointer"
                    >
                      <input
                        type="color"
                        value={c}
                        onChange={(e) =>
                          setColors((prev) => prev.map((v, i) => (i === idx ? e.target.value : v)))
                        }
                        className="w-5 h-5 rounded border-0 bg-transparent cursor-pointer"
                      />
                      <span className="font-mono text-[11px] text-[#4B5563]">{c}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label className="font-medium text-[#4B5563]">
                    主体锚点参考图 · 已选 {anchorIds.length} 张
                  </label>
                  <button
                    type="button"
                    onClick={() => setPickerOpen(true)}
                    className="text-[#EA580C] font-medium hover:underline inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Layers className="w-3 h-3" />
                    <span>选择参考图</span>
                  </button>
                </div>
                {anchorIds.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {anchorIds.map((id) => {
                      const a = assetsById[id];
                      if (!a) return null;
                      return (
                        <div key={id} className="relative w-14 h-14 rounded-xl overflow-hidden border border-black/[0.08]">
                          <img src={a.file_url} alt={a.title} className="w-full h-full object-cover" />
                          <button
                            type="button"
                            onClick={() => setAnchorIds((prev) => prev.filter((x) => x !== id))}
                            className="absolute top-0.5 right-0.5 w-4 h-4 rounded-full bg-black/70 text-white flex items-center justify-center cursor-pointer"
                          >
                            <X className="w-2.5 h-2.5" />
                          </button>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div className="space-y-1">
                  <label className="font-medium text-[#4B5563]">核心卖点</label>
                  <textarea
                    rows={3}
                    value={sellingPointsText}
                    onChange={(e) => setSellingPointsText(e.target.value)}
                    placeholder="每行或顿号分隔一条卖点"
                    className="w-full p-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] outline-none resize-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-medium text-[#4B5563]">品牌禁忌词</label>
                  <textarea
                    rows={3}
                    value={forbiddenText}
                    onChange={(e) => setForbiddenText(e.target.value)}
                    placeholder="每行或顿号分隔禁用词"
                    className="w-full p-2.5 rounded-xl bg-[#FAFAFD] border border-black/[0.08] outline-none resize-none"
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-black/[0.05]">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="h-9 px-4 rounded-full bg-[#F6F5FC] text-[12px] font-medium text-[#4B5563] cursor-pointer"
              >
                取消
              </button>
              <button
                type="button"
                disabled={createMutation.isPending || updateMutation.isPending}
                onClick={handleSave}
                className="h-9 px-5 rounded-full bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {(createMutation.isPending || updateMutation.isPending) && (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                )}
                <span>保存定妆卡</span>
              </button>
            </div>
          </div>
        </div>
      )}

      <MediaPickerModal
        open={pickerOpen}
        sessionId={null}
        sessionTitle={name.trim() || '定妆风格卡'}
        assets={assets}
        attachedAssetIds={anchorIds}
        isUploading={isUploading}
        onClose={() => setPickerOpen(false)}
        onUploadFiles={handleUploadFiles}
        onToggleAttach={(asset) =>
          setAnchorIds((prev) =>
            prev.includes(asset.id)
              ? prev.filter((id) => id !== asset.id)
              : [...prev, asset.id].slice(0, 6)
          )
        }
      />
    </div>
  );
}
