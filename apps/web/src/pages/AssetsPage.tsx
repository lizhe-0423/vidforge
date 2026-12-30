import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Film, Image, Loader2, Trash2, Upload } from 'lucide-react';
import { useRef, useState } from 'react';

import { api } from '../api/client';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { AssetItem, AssetKind } from '../types/vidforge';

interface AssetsPageProps {
  assets: AssetItem[];
  categories: string[];
}

export function AssetsPage({ assets, categories }: AssetsPageProps) {
  const queryClient = useQueryClient();
  const { toggleAssetId, selectedAssetIds, setActivePage, showToast } = useWorkspaceStore();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [groupName, setGroupName] = useState('');
  const [tagHandle, setTagHandle] = useState('');
  const [title, setTitle] = useState('');
  const [kind, setKind] = useState<AssetKind>('product_image');
  const [category, setCategory] = useState('');
  const [file, setFile] = useState<File | null>(null);

  const uploadMutation = useMutation({
    mutationFn: api.uploadAsset,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      setTitle('');
      setFile(null);
      showToast('素材已入库');
    },
    onError: (err: Error) => showToast(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteAsset,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      showToast('素材已移除');
    },
  });

  const handleUpload = () => {
    if (!file) {
      showToast('请先选择本地文件');
      return;
    }
    const cleanGroup = groupName.trim() || '未分组';
    const cleanTag = tagHandle.trim() || cleanGroup;
    uploadMutation.mutate({
      file,
      groupName: cleanGroup,
      tagHandle: cleanTag,
      title: title.trim() || file.name,
      kind,
      category: category.trim(),
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[18px] font-semibold text-[#1D1D1F]">素材库</h1>
          <p className="text-[12px] text-[#6E6E73] mt-0.5">
            上传主体参考图与实拍视频片段，在视频工坊中随时点选引用
          </p>
        </div>
        <button
          type="button"
          onClick={() => setActivePage('studio')}
          className="h-9 px-4 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium cursor-pointer"
        >
          返回视频工坊
        </button>
      </div>

      {/* 通用上传卡片（零业务硬编码） */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] p-5 space-y-4 shadow-xs">
        <div className="text-[13px] font-semibold text-[#1D1D1F]">上传新素材</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <input
            type="text"
            value={groupName}
            onChange={(e) => setGroupName(e.target.value)}
            placeholder="素材分组名称"
            className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          />
          <input
            type="text"
            value={tagHandle}
            onChange={(e) => setTagHandle(e.target.value)}
            placeholder="引用标识"
            className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          />
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="素材名称"
            className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          />
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value as AssetKind)}
            className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          >
            <option value="product_image">参考图</option>
            <option value="real_clip">实拍片段</option>
          </select>

          {categories.length > 0 ? (
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
            >
              <option value="">分类标签选填</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="自定义分类标签"
              className="h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
            />
          )}
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept={kind === 'product_image' ? 'image/*' : 'video/*'}
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          className="hidden"
        />

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="h-9 px-4 rounded-xl bg-[#F8F8FB] hover:bg-[#F3F4F6] border border-dashed border-black/15 text-[12px] font-medium text-[#374151] inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Upload className="w-3.5 h-3.5 text-[#F97316]" />
            <span>{file ? file.name : '选择本地文件'}</span>
          </button>

          <button
            type="button"
            disabled={uploadMutation.isPending}
            onClick={handleUpload}
            className="h-9 px-5 rounded-xl bg-[#F97316] hover:bg-[#EA580C] text-white text-[12px] font-medium inline-flex items-center gap-1.5 disabled:opacity-50 cursor-pointer"
          >
            {uploadMutation.isPending && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            <span>{uploadMutation.isPending ? '上传中' : '入库保存'}</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {assets.map((asset) => {
          const picked = selectedAssetIds.includes(asset.id);
          const catLabel = typeof asset.metadata.category === 'string' ? asset.metadata.category : '';
          return (
            <div
              key={asset.id}
              className="rounded-[20px] bg-white border border-black/[0.06] overflow-hidden flex flex-col justify-between"
            >
              <div className="aspect-[16/10] bg-[#18181B] relative overflow-hidden">
                {asset.kind === 'product_image' ? (
                  <img
                    src={asset.file_url}
                    alt={asset.title}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <video
                    src={asset.file_url}
                    controls
                    muted
                    playsInline
                    className="w-full h-full object-cover"
                  />
                )}
                <span className="absolute top-2.5 left-2.5 inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-md bg-black/55 backdrop-blur-sm text-white">
                  {asset.kind === 'product_image' ? (
                    <Image className="w-3 h-3" />
                  ) : (
                    <Film className="w-3 h-3" />
                  )}
                  {asset.kind === 'product_image' ? '参考图' : '实拍片段'}
                </span>
                {catLabel && (
                  <span className="absolute top-2.5 right-2.5 text-[10px] px-2 py-0.5 rounded-md bg-white/85 text-[#1D1D1F] font-medium">
                    {catLabel}
                  </span>
                )}
              </div>

              <div className="p-3.5 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[13px] font-semibold text-[#1D1D1F] truncate">
                      {asset.title}
                    </div>
                    <div className="text-[11px] text-[#6E6E73]">
                      {asset.group_name} · {asset.tag_handle}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => deleteMutation.mutate(asset.id)}
                    className="w-7 h-7 rounded-lg hover:bg-red-50 text-[#9CA3AF] hover:text-red-600 flex items-center justify-center cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    toggleAssetId(asset.id);
                    showToast(picked ? '已取消引用该素材' : '已加入视频工坊引用');
                  }}
                  className={`w-full h-8 rounded-xl text-[12px] font-medium transition-colors cursor-pointer ${
                    picked
                      ? 'bg-[#FFF4ED] text-[#EA580C] border border-[#FED7AA]'
                      : 'bg-[#F8F8FB] hover:bg-[#F3F4F6] text-[#374151] border border-black/[0.06]'
                  }`}
                >
                  {picked ? '已加入工坊引用' : '加入工坊引用'}
                </button>
              </div>
            </div>
          );
        })}

        {assets.length === 0 && (
          <div className="sm:col-span-2 lg:col-span-3 rounded-[20px] bg-white border border-black/[0.06] p-12 text-center text-[13px] text-[#8E8E93]">
            素材库为空，上传参考图或实拍片段后即可在工坊中直接引用
          </div>
        )}
      </div>
    </div>
  );
}
